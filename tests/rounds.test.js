"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const Planner = require("../src/optimizer.js");
const { parts } = require("../samples/demo.json");

function verify(input, settings, trace) {
  const paths = new Set();
  for (const [round, step] of trace.entries()) {
    assert.equal(step.round, round);
    assert.ok(step.method.length);
    assert.notEqual(step.order, input);
    assert.ok(!paths.has(step.order));
    paths.add(step.order);
    assert.equal(step.order.length, input.length);
    assert.deepEqual(new Set(step.order), new Set(input));
    assert.ok(step.order.every(p => input.includes(p)));
    const actual = Planner.summarize(step.order, settings).minutes;
    assert.ok(Math.abs(step.minutes - actual) < 1e-9);
    if (round) assert.ok(step.minutes <= trace[round - 1].minutes);
  }
}

test("the demo shows the first greedy order, new starts, two reversals and the complete 2-opt search", () => {
  const trace = Planner.refine(parts);
  verify(parts, {}, trace);
  assert.deepEqual(trace.map(t => t.minutes.toFixed(2)),
    ["56.96", "23.92", "23.13", "22.73", "22.45", "21.81", "21.81"]);
  assert.deepEqual(trace[0].order, parts);
  assert.deepEqual(trace[1].order, Planner.nearestFirst(parts));
  assert.deepEqual(trace[5].order, Planner.optimize(parts));
  assert.deepEqual(trace[6].order, trace[5].order);
  for (const rounds of [1, 2, 3, 4, 5]) {
    assert.deepEqual(Planner.refine(parts, undefined, rounds), trace.slice(0, rounds + 1));
  }
});

test("a two-job relocation can improve a completed multi-start 2-opt search", () => {
  const jobs = Object.freeze([[100, 34, 41], [80, 73, 41], [16, 91, 51], [97, 12, 99], [84, 20, 21]]
    .map((dimensions, id) => Object.freeze({ id, dimensions: Object.freeze(dimensions) })));
  const trace = Planner.refine(jobs, {}, 12);
  verify(jobs, {}, trace);
  assert.equal(trace[5].minutes.toFixed(4), "7.2519");
  assert.equal(trace[7].minutes.toFixed(4), "7.0777");
  assert.deepEqual(trace[5].order, Planner.optimize(jobs));
  assert.deepEqual(trace[7].order.map(job => job.id), [1, 0, 4, 2, 3]);
  assert.deepEqual(Planner.refine(jobs, {}, 7), trace.slice(0, 8));
});

test("rounds are bounded and inert inputs stay intact", () => {
  for (const count of [0, -1, 13, 3.5, Infinity, NaN, null, "6"]) {
    assert.throws(() => Planner.refine(parts, {}, count), RangeError);
  }
  assert.throws(() => Planner.refine([], { geometry: -1 }, 1), RangeError);
  for (const jobs of [[], parts.slice(0, 1), parts.slice(0, 2), parts]) {
    const settings = jobs.length > 2 ? { geometry: 0 } : {};
    const trace = Planner.refine(jobs, settings, 12);
    assert.equal(trace.length, 13);
    verify(jobs, settings, trace);
    for (const step of trace) assert.deepEqual(step.order, jobs);
  }
});

test("large process-aware batches preserve every job and honor custom weights", t => {
  const jobs = Array.from({ length: 300 }, (_, i) => ({
    id: String(i), dimensions: [91 + i % 19, 55 + (i * 7) % 37, 6 + (i * 13) % 11],
    fixture: String(i % 6), material: String(i % 7), tools: ["T1", "T" + (i % 13)]
  }));
  const settings = { material: 4, fixture: 13, tools: 2, geometry: 1, rate: 135 };
  const start = performance.now();
  const trace = Planner.refine(jobs, settings, 12);
  t.diagnostic(`300 jobs over 12 rounds in ${(performance.now() - start).toFixed(1)} ms`);
  verify(jobs, settings, trace);
  assert.deepEqual(trace[5].order, Planner.optimize(jobs, settings));
  assert.ok(trace.at(-1).minutes < trace[0].minutes);
  assert.deepEqual(Planner.refine(jobs, settings, 12), trace);
});
