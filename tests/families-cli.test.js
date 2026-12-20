'use strict';

const assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const test = require('node:test');
const Planner = require('../src/optimizer.js');

const root = path.resolve(__dirname, '..');
const step = path.join(root, 'samples', 'eighty', 'step');

function fixture(t) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'family sequence-'));
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  const out = path.join(dir, 'result');
  const run = (...args) => spawnSync(process.execPath, [path.join(root, 'sequence.js'), ...args, '--out', out],
    { cwd: dir, encoding: 'utf8' });
  const write = (name, text) => fs.writeFileSync(path.join(dir, name), text);
  function plan(...args) {
    const result = run(...args);
    assert.equal(result.status, 0, result.stderr);
    const report = JSON.parse(fs.readFileSync(path.join(out, 'plan.json'), 'utf8'));
    const { parts, families: f } = report;
    assert.match(result.stdout, /Families: .*Source:/);
    assert.deepEqual(parts.map(p => p.id), f.order);
    assert.deepEqual(f.grouped, f.rows.flatMap(row => row.input));
    assert.deepEqual(f.order, f.rows.flatMap(row => row.order));
    assert.equal(new Set(f.order).size, parts.length);
    const lookup = new Map(parts.map(part => [part.id, part]));
    const minutes = ids => Planner.summarize(ids.map(id => lookup.get(id)), report.settings).minutes;
    for (const row of f.rows) {
      assert.deepEqual([...row.input].sort(), [...row.order].sort());
      assert.equal(row.before, minutes(row.input));
      assert.equal(row.after, minutes(row.order));
      for (const id of row.order) assert.equal(lookup.get(id).displayGroup, row.label);
    }
    assert.equal(f.before, minutes(f.grouped));
    assert.equal(f.after, report.selected.minutes);
    assert.ok(f.after <= f.before);
    assert.ok(Math.abs(f.withinBefore + f.boundaryBefore - f.before) < 1e-9);
    assert.ok(Math.abs(f.withinAfter + f.boundaryAfter - f.after) < 1e-9);
    return report;
  }
  return { dir, out, run, plan, write };
}

test('80 measured STEP files reproduce both family orders shown in the animation', t => {
  const { out, plan } = fixture(t);
  const report = plan(step, '--families', '--family-order', 'P-001,P-004,P-009,P-002,P-012', '--copy-step');
  const f = report.families;
  assert.equal(f.groupSource, 'geometry');
  assert.deepEqual(f.rows.map(row => row.order.length), [16, 16, 16, 16, 16]);
  assert.ok(f.rows.every(row => row.after < row.before));
  const trace = spawnSync(process.execPath, [path.join(root, 'scripts/film/family_trace.cjs')], { encoding: 'utf8' });
  assert.equal(trace.status, 0, trace.stderr);
  const movie = JSON.parse(trace.stdout);
  assert.deepEqual(f.grouped, movie.grouped.map(i => movie.ids[i]));
  assert.deepEqual(f.order, movie.order.map(i => movie.ids[i]));
  assert.equal(f.before.toFixed(2), '55.02');
  assert.equal(f.after.toFixed(2), '35.56');
  const [header, ...rows] = fs.readFileSync(path.join(out, 'sequence.csv'), 'utf8').trimEnd().split(/\r?\n/);
  const display = header.split(',').indexOf('display_group');
  assert.equal(rows.length, report.parts.length);
  report.parts.forEach((part, i) => {
    assert.equal(part.family, '');
    assert.equal(rows[i].split(',')[display], part.displayGroup);
    assert.deepEqual(fs.readFileSync(path.join(out, part.outputFile)), fs.readFileSync(path.join(step, part.source)));
  });
});

test('an unlabeled input defaults to families in first-appearance order', t => {
  const { plan, write } = fixture(t);
  write('input.csv', 'id,x,y,z\nC,100,90,100\nA,5,5,5\nD,101,90,100\nB,6,5,5');
  const { families } = plan('input.csv', '--families');
  assert.equal(families.groupSource, 'geometry');
  assert.deepEqual(families.grouped, ['C', 'D', 'A', 'B']);
});

test('a complete process table controls family assignments, input order and setup weights', t => {
  const { dir, plan, write } = fixture(t);
  const folder = path.join(dir, 'models');
  fs.mkdirSync(folder);
  for (const id of ['A1', 'A2', 'A3', 'B1', 'B2']) {
    fs.copyFileSync(path.join(step, 'P-001.step'), path.join(folder, id + '.step'));
  }
  write('input.csv', 'id,x,y,z,family,fixture\nA1,1,1,1,Top,X\nB1,1,1,1,Base,Y\n' +
    'A2,1,1,1,Top,Y\nA3,1,1,1,Top,X\nB2,1,1,1,Base,X');
  write('settings.json', '{"geometry":0,"fixture":9,"rate":60}');
  const report = plan(folder, '--families', '--table', 'input.csv', '--settings', 'settings.json');
  const f = report.families;
  assert.equal(f.groupSource, 'table');
  assert.deepEqual(f.rows.map(row => row.label), ['Top', 'Base']);
  assert.deepEqual(f.grouped, ['A1', 'A2', 'A3', 'B1', 'B2']);
  assert.deepEqual([f.before, f.after, f.boundaryAfter], [36, 18, 0]);
  assert.equal(report.selected.cost, 18);
  assert.ok(report.parts.every(part => part.dimensions[0] === 132));
});

test('a fixed family order that adds cost is respected and reported', t => {
  const { plan, write } = fixture(t);
  write('jobs.csv', 'id,x,y,z,family,fixture\na,1,1,1,U,X\nb,1,1,1,V,X\nc,1,1,1,W,Y');
  const result = plan('jobs.csv', '--families', '--family-order', 'a, c, b');
  assert.deepEqual(result.families.order, ['a', 'c', 'b']);
  assert.ok(result.savedMinutes < 0);
  assert.match(result.warnings.join(' '), /fixed family order/);
});

test('family mode rejects incompatible flags and ambiguous group inputs before writing output', t => {
  const { out, run, write } = fixture(t);
  const input = 'jobs.csv';
  write(input, 'id,x,y,z,family\na,1,1,1,U\nb,1,1,1,U\nc,1,1,1,V');
  for (const args of [['--next', input], ['--batches', '1'], ['--rounds', '2']]) {
    assert.match(run(input, '--families', ...args).stderr, /cannot be combined/);
  }
  assert.match(run(input, '--family-order', 'a,c').stderr, /requires --families/);
  const error = value => run(input, '--families', '--family-order', value).stderr;
  assert.match(error('a'), /one part ID/);
  assert.match(error('a,'), /one part ID/);
  assert.match(error('a,b'), /repeats a family/);
  assert.match(error('a,missing'), /Unknown part ID/);
  write(input, 'id,x,y,z,family\na,1,1,1,U\nb,1,1,1,');
  assert.match(run(input, '--families').stderr, /family for every part/);
  assert.equal(fs.existsSync(out), false);
});
