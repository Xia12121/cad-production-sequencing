#!/usr/bin/env node
"use strict";

// Re-evaluate only the bundled synthetic STEP tessellations, entirely offline.
const assert = require("node:assert/strict");
const { gunzipSync } = require("node:zlib");
const { fromTriangles } = require("../src/importer");
const Planner = require("../src/optimizer");
const Report = require("../src/report");
const { cluster } = require("../src/groups");
const meshes = require("../samples/meshes.json");
const reference = new Map();

// Keep the original labels outside the optimizer and reconstruct all features
// from triangles. The numeric identifier conveys only the demo input position.
const jobs = require("../samples/batch.json").map(({ id, family }, i) => {
  const raw = gunzipSync(Buffer.from(meshes[id], "base64"));
  const xyz = new Float32Array(raw.buffer, raw.byteOffset, raw.byteLength / 4);
  const { area, volume, dimensions } = fromTriangles(xyz, String(i));
  const job = { id: String(i), area, volume, dimensions, signature: Planner.signature(xyz) };
  assert.ok(job.signature.length && area > 0 && volume > 0);
  reference.set(job, family);
  return job;
});
assert.equal(jobs.length, 35);
assert.equal(new Set(reference.values()).size, 5);

// Single greedy pass from the first input job. Resolve ties in input order.
function nearest(input) {
  const result = [input[0]], todo = input.slice(1);
  while (todo.length) {
    const prev = result.at(-1);
    let best = Infinity, index = 0;
    for (let i = 0; i < todo.length; i++) {
      const cost = Planner.transition(prev, todo[i]).minutes;
      if (cost < best - 1e-9) {
        best = cost;
        index = i;
      }
    }
    result.push(todo.splice(index, 1)[0]);
  }
  return result;
}

function shuffle(seed) {
  // Fisher-Yates with a separate deterministic xorshift32 stream per seed.
  let state = Math.imul(seed, 0x9e3779b9);
  const order = jobs.slice();
  for (let i = order.length - 1; i > 0; i--) {
    state ^= state << 13;
    state ^= state >>> 17;
    state ^= state << 5;
    const j = Math.floor((state >>> 0) / 2 ** 32 * (i + 1));
    [order[i], order[j]] = [order[j], order[i]];
  }
  return order;
}

function metrics(order) {
  assert.ok(order.length === jobs.length && jobs.every(job => order.includes(job)));
  const { minutes, similarity } = Report.summarize(order);
  const changes = order.slice(1).filter((job, i) => reference.get(job) !== reference.get(order[i])).length;
  return { minutes, similarity: 100 * similarity, changes };
}

function compare(input) {
  // Preserve input order within each inferred group, and order groups by
  // first appearance. No reference family is used to construct this route.
  const positions = new Map(input.map((job, i) => [job, i]));
  const groups = cluster(input).map(group => group.sort((a, b) => positions.get(a) - positions.get(b)));
  groups.sort((a, b) => positions.get(a[0]) - positions.get(b[0]));
  const result = {
    Input: metrics(input),
    "Groups only": metrics(groups.flat()),
    Nearest: metrics(nearest(input)),
    Optimized: metrics(Planner.optimize(input))
  };
  assert.ok(result.Optimized.minutes <= result.Input.minutes + 1e-9);
  return result;
}

function print(title, runs) {
  console.log(title);
  console.log("Order | Setup proxy (min) | Adjacent similarity (%) | Family changes");
  for (const method of Object.keys(runs[0])) {
    const fields = ["minutes", "similarity", "changes"].map(key => {
      const values = runs.map(run => run[method][key]);
      const format = x => x.toFixed(key === "changes" ? 0 : 2);
      if (runs.length === 1) return format(values[0]);
      const mean = values.reduce((a, b) => a + b, 0) / runs.length;
      return mean.toFixed(2) + " [" + format(Math.min(...values)) + ", " + format(Math.max(...values)) + "]";
    });
    console.log([method, ...fields].join(" | "));
  }
}

print("Bundled 35-part order", [compare(jobs)]);
const trials = Array.from({ length: 30 }, (_, i) => compare(shuffle(i + 1)));
print("\n30 permutations, seeds 1 through 30, mean [min, max]", trials);
const wins = trials.filter(r => r.Optimized.minutes < r.Nearest.minutes - 1e-9).length;
console.log("Optimized scored below nearest on " + wins + " of 30 permutations.");
console.log("All times are synthetic geometry scores expressed in illustrative minutes.");
