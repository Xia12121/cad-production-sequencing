"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const path = require("node:path");
const { gunzipSync } = require("node:zlib");
const { load } = require("../sequence");
const { signature, transition, optimize, summarize } = require("../src/optimizer");

const origin = [0, 0, 0], x = [4, 0, 0], y = [0, 2, 0], z = [0, 0, 1];
const faces = [[origin, y, x], [origin, x, z], [origin, z, y], [x, y, z]];
const soup = triangles => new Float32Array(triangles.flat(2));

function close(a, b, tolerance = 1e-6) {
  assert.ok(a.length > 0);
  assert.equal(a.length, b.length);
  a.forEach((v, i) => assert.ok(Math.abs(v - b[i]) < tolerance, `feature ${i}: ${v} vs ${b[i]}`));
}

test("surface signature survives rotation, translation, scaling and winding reversal", () => {
  const transform = ([x, y, z]) => {
    const u = 0.6*x - 0.8*y, v = 0.8*x + 0.6*y;
    return [10 + 5*u, 7 + 5*(0.8*v - 0.6*z), 12 + 5*(0.6*v + 0.8*z)];
  };
  const moved = faces.map(face => face.map(transform).reverse()).reverse();
  close(signature(soup(faces)), signature(soup(moved)));
});

test("splitting planar faces and adding collapsed triangles leaves the descriptor unchanged", () => {
  const mid = [2, 0, 0];
  const split = [[origin, y, mid], [mid, y, x], ...faces.slice(1), [x, x, x]];
  close(signature(soup(faces)), signature(soup(split)), 1e-12);
  assert.deepEqual(signature(soup([[x, x, x]])), []);
});

test("surface shape separates parts with the same bounding box, shape and real scale are distinct", () => {
  const base = {signature: signature(soup(faces)), area: 12, volume: 4, dimensions: [4, 2, 1]};
  const alternate = { ...base, signature: signature(soup(faces.slice(0, 3))) };
  assert.ok(transition(base, alternate).geometry > 0.1);
  // Doubling all lengths changes just the 25% scale term. Compactness is unchanged.
  const large = { ...base, area: 48, volume: 32, dimensions: [8, 4, 2] };
  assert.ok(Math.abs(transition(base, large).geometry - 6 * 0.25 * 0.5) < 1e-10);
  assert.equal(transition(base, { ...base, dimensions: [2.1, 2.8, 2.2] }).geometry, 0);
});

test("35 anonymous STEP designs form five contiguous families using only measured geometry", async t => {
  const { parts: measured } = await load(path.resolve(__dirname, "../samples/step"));
  assert.equal(measured.length, 35);
  const demo = new Map(require("../samples/demo.json").parts.map(p => [p.id, p]));
  const meshes = require("../samples/meshes.json");
  const references = new Map();
  const parts = measured.map(({ id, area, volume, signature: descriptor }) => {
    // The offline preview and live STEP loader should describe the same geometry.
    const bytes = gunzipSync(Buffer.from(meshes[id], "base64"));
    const positions = new Float32Array(bytes.buffer, bytes.byteOffset, bytes.byteLength / 4);
    close(signature(positions), descriptor);
    close(demo.get(id).signature, descriptor);
    const part = { area, volume, signature: descriptor };
    references.set(part, demo.get(id).label); // Only used after optimization.
    return part;
  });
  const changes = rows => rows.slice(1).filter((p, i) => references.get(p) !== references.get(rows[i])).length;
  const ordered = optimize(parts);
  assert.equal(ordered.length, 35);
  assert.deepEqual(new Set(ordered), new Set(parts));
  assert.equal(changes(ordered), 4);
  const labels = ordered.map(p => references.get(p));
  assert.equal(new Set(labels).size, 5);
  for (const family of new Set(labels)) {
    assert.equal(labels.filter(label => label === family).length, 7);
  }
  const first = labels.indexOf("Cup lid");
  assert.ok(first >= 0);
  assert.deepEqual(labels.slice(first, first + 7), Array(7).fill("Cup lid"));
  const lids = ordered.slice(first, first + 7);
  assert.equal(new Set(lids.map(p => p.signature.map(v => v.toFixed(6)).join(","))).size, 7);
  assert.ok(summarize(ordered).minutes < summarize(parts).minutes);
  t.diagnostic(`Family transitions: ${changes(parts)} to ${changes(ordered)}`);
  t.diagnostic(`Seven distinct cup lids in positions ${first + 1}–${first + 7}`);
});
