"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const FamilyRefine = require("../src/family-refine.js");
const Planner = require("../src/optimizer.js");
const { parts } = require("../samples/demo.json");

function check(result, input, groups, settings) {
  const minutes = order => Planner.summarize(order, settings).minutes;
  assert.equal(result.rows.length, groups.length);
  assert.deepEqual(result.grouped, result.rows.flatMap(row => row.input));
  assert.deepEqual(result.order, result.rows.flatMap(row => row.order));
  assert.equal(result.before, minutes(result.grouped));
  assert.equal(result.after, minutes(result.order));
  assert.ok(result.after <= result.before);
  for (const [i, row] of result.rows.entries()) {
    assert.deepEqual(row.input, input.filter(part => groups[i].includes(part)));
    assert.equal(row.order.length, groups[i].length);
    assert.equal(new Set(row.order).size, row.order.length);
    assert.ok(row.order.every(part => groups[i].includes(part)));
    assert.equal(row.before, minutes(row.input));
    assert.equal(row.after, minutes(row.order));
  }
}

test("the original five geometric families reproduce the 35-job production sequence", () => {
  const { groups, groupSource } = FamilyRefine.demoGroups(parts);
  assert.equal(groupSource, "geometry");
  const result = FamilyRefine.plan(parts, {}, groups);
  check(result, parts, groups, {});
  assert.deepEqual(result.order, Planner.optimize(parts));
  assert.equal(result.before.toFixed(2), "27.41");
  assert.equal(result.after.toFixed(2), "21.81");
  // For small groups the exact solver can accept a costlier internal route
  // when a better entry or exit reduces total setup across families.
  assert.ok(result.rows[1].after > result.rows[1].before);
  assert.deepEqual(result.rows.map(r => r.order[0].label),
    ["Drawer pull", "Cup lid", "Phone stand", "Desk tray", "Bottle"]);
});

function* permutations(items) {
  if (!items.length) yield [];
  for (const item of items) {
    for (const tail of permutations(items.filter(other => other !== item))) yield [item, ...tail];
  }
}

test("small families match full enumeration including joins and singleton neighbors", () => {
  const jobs = Object.freeze(parts.slice(0, 10).map((part, i) => Object.freeze({
    dimensions: part.dimensions, material: String(i % 3), tools: ["T" + (i % 2)]
  })));
  const groups = [[8], [1, 4, 2, 6], [7, 5, 3], [9, 0]].map(indices => Object.freeze(indices.map(i => jobs[i])));
  const settings = { material: 3, geometry: 4, tools: 2 };
  const result = FamilyRefine.plan(jobs, settings, Object.freeze(groups));
  check(result, jobs, groups, settings);
  let minimum = Infinity;
  function visit(prefix, i) {
    if (i === groups.length) {
      minimum = Math.min(minimum, Planner.summarize(prefix, settings).minutes);
    } else {
      for (const route of permutations(groups[i])) visit([...prefix, ...route], i + 1);
    }
  }
  visit([], 0);
  assert.ok(Math.abs(result.after - minimum) < 1e-9);
});

test("a 16-job family can reverse to eliminate both joins without changing internal setup", () => {
  const middle = Array.from({ length: 16 }, (_, i) => ({ fixture: i % 2 ? "B" : "A" }));
  const jobs = [{ fixture: "B" }, ...middle, { fixture: "A" }];
  const groups = [[jobs[0]], middle.slice().reverse(), [jobs.at(-1)]];
  const settings = { fixture: 5 };
  const result = FamilyRefine.plan(jobs, settings, groups);
  check(result, jobs, groups, settings);
  assert.equal(result.before, 85);
  assert.equal(result.after, 5);
  assert.equal(result.rows[1].after, 5);
  assert.deepEqual(result.rows[1].order, Planner.optimize(middle, settings).reverse());
  assert.deepEqual(FamilyRefine.plan(jobs, settings, groups), result);
});

test("a mismatched geometry cut reports the labeled sample fallback", () => {
  const jobs = parts.map(({ label }) => ({ label, dimensions: [1, 1, 1] }));
  const { groups, groupSource } = FamilyRefine.demoGroups(jobs);
  assert.equal(groupSource, "labels");
  assert.equal(groups.length, 5);
  assert.ok(groups.every(group => group.every(part => part.label === group[0].label)));
  assert.throws(() => FamilyRefine.demoGroups(jobs.slice(0, 2)), RangeError);
});

test("file order breaks ties and invalid partitions cannot silently lose or duplicate jobs", () => {
  const input = parts.slice(0, 24);
  const groups = [input.slice(0, 8).reverse(), input.slice(8).reverse()];
  const result = FamilyRefine.plan(input, { geometry: 0 }, groups);
  check(result, input, groups, { geometry: 0 });
  assert.deepEqual(result.order, input);
  assert.deepEqual(FamilyRefine.plan([], {}, []), { grouped: [], order: [], before: 0, after: 0, rows: [] });
  const [a, b] = input;
  for (const invalid of [[], [[a]], [[a, b], []], [[a, a, b]], [[a], [{ ...b }]], [[a, b, {}]]]) {
    assert.throws(() => FamilyRefine.plan([a, b], {}, invalid), RangeError);
  }
  assert.throws(() => FamilyRefine.plan([a, a], {}, [[a]]), RangeError);
  assert.throws(() => FamilyRefine.plan(input, { tools: -1 }, groups), RangeError);
});
