"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const Planner = require("../src/optimizer.js");
const { optimize, summarize, transition } = Planner;

const a = {
  id: "A", family: "Flange", dimensions: [10, 10, 10], volume: 500, area: 300,
  material: "Al", fixture: "Chuck", tools: ["T1", "T2"], holes: 2
};
const b = {
  id: "B", family: "Plate", dimensions: [20, 20, 20], volume: 4000, area: 1200,
  material: "Steel", fixture: "Vise", tools: ["T2", "T3"], holes: 4
};
const near = (actual, expected) => assert.ok(Math.abs(actual - expected) < 1e-8,
  `expected ${expected}, received ${actual}`);

test("works as an offline browser script and a Node module", () => {
  const page = {};
  vm.runInNewContext(fs.readFileSync(require.resolve("../src/optimizer.js"), "utf8"), page);
  assert.deepEqual(JSON.parse(JSON.stringify(page.Planner.defaults)), {
    material: 10, fixture: 8, tools: 5, geometry: 6, rate: 90
  });
  assert.equal(page.Planner.summarize([a, b]).cost, Planner.summarize([a, b]).cost);
});

test("known costs include each setup component exactly once, no first or return setup", () => {
  const e = transition(a, b);
  assert.deepEqual(e, transition(b, a));
  assert.equal(e.material, 10);
  assert.equal(e.fixture, 8);
  near(e.tools, 5 * 2 / 3);
  // Size doubled, same volume fraction and normalized surface, twice as many holes.
  near(e.geometry, 6 * (0.30 + 0.35 / 2 + 0.10 / 2));
  near(e.minutes, 18 + 5 * 2 / 3 + 3.15);
  const total = summarize([a, b, { ...b, id: "C" }]);
  near(total.minutes, e.minutes);
  near(total.cost, e.minutes * 1.5);
  for (const key of ["materialChanges", "fixtureChanges", "toolChanges", "familyChanges"]) {
    assert.equal(total[key], 1);
  }
  for (const key of ["material", "fixture", "tools", "geometry"]) near(total[key], e[key]);
  assert.equal(transition(null, a).minutes, 0);
  assert.equal(summarize([]).cost, 0);
  assert.equal(summarize([a]).minutes, 0);
});

test("unknown metadata contributes nothing, zero holes is a known value", () => {
  const unknown = { id: "U", family: "", material: " ", fixture: null, tools: [], holes: null };
  assert.equal(transition(a, unknown).minutes, 0);
  assert.equal(summarize([a, unknown]).toolChanges, 0);
  assert.equal(transition(a, { holes: 0 }).geometry, 6);
  assert.equal(transition({ holes: 0 }, { holes: 0 }).minutes, 0);
  assert.equal(transition(a, { tools: ["T2", "T1", "T1"] }).tools, 0);
});

test("geometry-only imports compare invariant dimensions and normalized mesh descriptors", () => {
  const p = { dimensions: [8, 2, 4], area: 80, volume: 30 };
  const q = { dimensions: [2, 4, 8], area: 80, volume: 30 };
  assert.equal(transition(p, q).minutes, 0);
  near(transition(p, { ...q, area: 40, volume: 15 }).geometry, 6 * (10 + 15) / 2 / 60);
  near(transition(p, { dimensions: [4, 8, 16] }).geometry, 3);
  const sizes = [3, 9, 5, 1, 7].map(n => ({ id: String(n), dimensions: [n, n, n] }));
  // Both orientations cost the same. The 9 mm endpoint came first in the input.
  assert.deepEqual(optimize(sizes).map(job => job.id), ["9", "7", "5", "3", "1"]);
});

test("settings merge with defaults, accept zero and reject invalid numbers", () => {
  const zero = { tools: 0, fixture: 0, material: 0, geometry: 0 };
  const summary = summarize([a, b], zero);
  assert.equal(summary.minutes, 0);
  assert.equal(summary.toolChanges, 1);
  assert.equal(summary.materialChanges, 1);
  assert.equal(summary.fixtureChanges, 1);
  near(summarize([a, b], { rate: 0 }).minutes, transition(a, b).minutes);
  assert.equal(summarize([a, b], { rate: 0 }).cost, 0);
  near(transition(a, b, { tools: 0 }).minutes, 18 + 3.15);
  for (const rate of [-1, Infinity, NaN]) assert.throws(() => summarize([a, b], { rate }), RangeError);
});

test("ties are stable, input is retained by reference, and there is no cycle charge", () => {
  const parts = Object.freeze([a, b, { ...a, id: "C" }, { ...b, id: "D" }].map(Object.freeze));
  const seq = optimize(parts);
  assert.deepEqual(seq.map(p => p.id), ["A", "C", "B", "D"]);
  near(summarize(seq).minutes, transition(a, b).minutes);
  for (const job of parts) assert.ok(seq.includes(job));
  assert.deepEqual(optimize(seq), seq);
  assert.deepEqual(optimize(parts, { fixture: 0, tools: 0, material: 0, geometry: 0 }), parts);
  for (const input of [[], [a], [b, a]]) {
    const output = optimize(input);
    assert.deepEqual(output, input);
    assert.notEqual(output, input);
  }
});

for (const n of [80, 300]) {
  test(`reproducible improvement for a ${n}-job batch, with no lost or repeated jobs`, t => {
    const parts = Array.from({ length: n }, (_, i) => ({
      id: String(i), dimensions: [90 + i % 27, 65 + (11 * i) % 43, 25 + (19 * i) % 37],
      material: "M" + i % 5, fixture: "F" + i % 7, family: "Family" + i % 8,
      tools: ["T" + i % 3, "T4"], holes: i % 10, volume: 1000 + i % 101, area: 200 + i % 77
    }));
    const start = performance.now();
    const seq = optimize(parts);
    t.diagnostic(`${n} jobs in ${(performance.now() - start).toFixed(1)} ms`);
    assert.equal(seq.length, parts.length);
    assert.deepEqual(new Set(seq), new Set(parts));
    assert.deepEqual(optimize(parts), seq);
    assert.ok(summarize(seq).minutes < summarize(parts).minutes);
    assert.ok(summarize(optimize(seq)).minutes <= summarize(seq).minutes + 1e-8);
  });
}
