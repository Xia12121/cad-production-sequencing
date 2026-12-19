const test = require('node:test');
const assert = require('node:assert/strict');
const { parseTable, parseSTL, fromTriangles, toCSV } = require('../src/importer.js');

const basic = { id: 'A', dimensions: [1, 2, 3] };
const detailed = {
  id: 'B', family: 'Plate', dimensions: [20, 50, 30], material: 'Al, 6061',
  fixture: '2" vise', holes: 0, tools: ['T1', 'T3'], volume: 24000, area: 6000
};

test('JSON arrays and wrappers preserve missing descriptors and known zeros', () => {
  const parts = [basic, detailed];
  const parsed = parseTable(JSON.stringify(parts));
  assert.deepEqual(parsed, parseTable(JSON.stringify({parts})));
  assert.deepEqual(parsed[0], { ...basic, family: '', material: '', fixture: '', tools: [],
    holes: null, volume: null, area: null });
  assert.deepEqual(parsed[1], detailed);
  assert.deepEqual(parseTable(toCSV(parts)), parsed);
});

test('CSV handles quoted values, escaped quotes, BOM, CRLF, and unique tool sets', () => {
  const text = '\uFEFFID, X,Y,Z, Material, Tools, Fixture\r\n' +
    '101, 1e-1, .5, 2, "Steel, hardened",T3| T1|T3, "2"" vise"\r\n' +
    'B,1,2,3,,,\r\n\r\n';
  const [a, b] = parseTable(text);
  assert.equal(a.id, '101');
  assert.equal(a.material, 'Steel, hardened');
  assert.equal(a.fixture, '2" vise');
  assert.deepEqual(a.dimensions, [.1, .5, 2]);
  assert.deepEqual(a.tools, ['T3', 'T1']);
  assert.deepEqual(b.tools, []);
});

test('CSV export guards formula-like labels', () => {
  const output = toCSV([{ ...basic, id: '=1+1', family: '@X', fixture: ' +X', tools: ['-X'] }]);
  for (const escaped of ["'=1+1", "'@X", "' +X", "'-X"]) assert.ok(output.includes(escaped));
});

test('invalid CSV and JSON cannot silently skip jobs', () => {
  assert.throws(() => parseTable('id,x,y\nA,1,2'), /columns/);
  assert.throws(() => parseTable('id,x,y,z,z\nA,1,2,3,4'), /unique/);
  assert.throws(() => parseTable('id,x,y,z\nA,1,2'), /row 2/);
  assert.throws(() => parseTable('id,x,y,z\n"A,1,2,3'), /quote/);
  assert.throws(() => parseTable('id,x,y,z\nA,1,2,3\n A ,4,5,6'), /Duplicate/);
  assert.throws(() => parseTable('{bad json'), /JSON/);
  assert.throws(() => parseTable(JSON.stringify([basic])), /2 to 300/);
  const batch = Array.from({length:301}, (_, id) => ({ ...basic, id }));
  assert.throws(() => parseTable(JSON.stringify(batch)), /2 to 300/);
  assert.equal(parseTable(JSON.stringify(batch.slice(1))).length, 300);
});

test('bad measurements or labels are rejected before optimization', () => {
  for (const bad of [
    {id: ''}, {id: '<img>'}, {family: 'A\u0000B'}, {tools: [true]}, {holes: -1}, {holes: 1.2},
    {volume: 'Infinity'}, {area: '1e999'}, {dimensions: [1, 2]}, {dimensions: [1, 2, 0]},
    {dimensions: [null, 2, 3]}, {dimensions: ['0xff', 2, 3]}, {dimensions: [1, true, 3]}
  ]) {
    assert.throws(() => parseTable(JSON.stringify([basic, { ...detailed, ...bad }])));
  }
});

// A right tetrahedron with legs 2, 3 and 6. The sloping face has area 3√14.
const a = [0, 0, 0], b = [2, 0, 0], c = [0, 3, 0], d = [0, 0, 6];
const faces = [[a, c, b], [a, b, d], [a, d, c], [b, c, d]];
const soup = new Float32Array(faces.flat(2));
function binarySTL() {
  const buffer = new ArrayBuffer(84 + faces.length * 50);
  new Uint8Array(buffer).set(new TextEncoder().encode('solid demo'));
  const view = new DataView(buffer);
  view.setUint32(80, faces.length, true);
  faces.forEach((face, i) => face.flat().forEach((v, j) => view.setFloat32(96 + i * 50 + j * 4, v, true)));
  return buffer;
}
const ascii = 'solid test\n' + faces.map(face => 'facet normal 0 0 0\nouter loop\n' +
  face.map(v => 'vertex ' + v.join(' ')).join('\n') + '\nendloop\nendfacet').join('\n') +
  '\nendsolid test\n';

test('ASCII and binary STLs provide matching dimensions, area and signed solid volume', () => {
  const raw = new TextEncoder().encode(ascii.replace('vertex 0', 'vertex 0e-1'));
  const part = parseSTL(raw.buffer, 'demo');
  assert.deepEqual(part, parseSTL(binarySTL(), 'demo'));
  assert.deepEqual(part.positions, soup);
  assert.deepEqual(part.dimensions, [2, 3, 6]);
  assert.equal(part.volume, 6);
  assert.ok(Math.abs(part.area - (18 + 3 * Math.sqrt(14))) < 1e-10);
  assert.equal(part.family, '');
  assert.equal(part.holes, null);
  assert.deepEqual(part.tools, []);
});

test('volume is invariant to translation and reversal but withheld for inconsistent meshes', () => {
  const flipped = faces.map(face => [...face].reverse());
  assert.equal(fromTriangles(flipped.flat(2).map(x => x + 15000), 'A').volume, 6);
  assert.equal(fromTriangles(soup.slice(9), 'A').volume, null);
  flipped[0] = faces[0];
  assert.equal(fromTriangles(flipped.flat(2), 'A').volume, null);
  assert.equal(fromTriangles([...soup, ...soup], 'A').volume, null);
});

test('corrupt meshes produce useful errors', () => {
  const buffer = binarySTL();
  assert.throws(() => parseSTL(buffer.slice(0, -1), 'A'), /STL/);
  const malformed = ascii.replace('vertex', 'line');
  assert.throws(() => parseSTL(new TextEncoder().encode(malformed), 'A'), /facet/);
  assert.throws(() => fromTriangles([1, 2, 3], 'A'), /triangles/);
  assert.throws(() => fromTriangles(new Float32Array(9), 'A'), /dimension/);
  new DataView(buffer).setFloat32(96, NaN, true);
  assert.throws(() => parseSTL(buffer, 'A'), /finite/);
});
