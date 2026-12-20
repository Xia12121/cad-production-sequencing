// The animation uses zero-based indices into the STEP sample, including the
// within-family examples. Run with --sample35 to inspect the smaller sample.
"use strict";
const assert = require("node:assert/strict");
const Planner = require("../../src/optimizer.js");
const FamilyRefine = require("../../src/family-refine.js");
const small = process.argv.includes("--sample35");
const { parts } = small ? require("../../samples/demo.json") : require("../../samples/eighty/demo.json");
const { groups, groupSource } = FamilyRefine.demoGroups(parts);
assert.ok(groups.every(group => group.length === (small ? 7 : 16)));
const result = FamilyRefine.plan(parts, {}, groups);
const index = new Map(parts.map((part, i) => [part, i]));
const indices = order => order.map(part => index.get(part));
const cost = order => Planner.summarize(order).minutes;
const edge = (a, b) => Planner.transition(a, b).minutes;
const rows = result.rows.map(({ input, order, before, after }) => ({
  label: input[0].label, input: indices(input), order: indices(order), before, after
}));
const withinBefore = rows.reduce((sum, row) => sum + row.before, 0);
const withinAfter = rows.reduce((sum, row) => sum + row.after, 0);

// Three seeds from the same family. Each remaining list retains file order
// to reproduce the optimizer's tie breaking for equal distances.
const lids = result.rows.find(row => row.input[0].label === "Cup lid").input;
const starts = [lids[0], lids[Math.floor(lids.length / 2)], lids.at(-1)].map(first => {
  const greedy = Planner.nearestFirst([first, ...lids.filter(part => part !== first)]);
  return { start: index.get(first), greedy: indices(greedy), greedyMinutes: cost(greedy) };
});

// Find the best length-three reversal with both neighbors still visible.
// The two edges inside the reversed segment have unchanged symmetric costs.
let swap;
const beforeMinutes = cost(lids);
for (let i = 0; i + 4 < lids.length; i++) {
  const [a, b, c, d, e] = lids.slice(i, i + 5);
  const before = indices([a, b, c, d, e]), after = indices([a, d, c, b, e]);
  const oldEdges = [edge(a, b), edge(d, e)], newEdges = [edge(a, d), edge(b, e)];
  const afterMinutes = cost([...lids.slice(0, i + 1), d, c, b, ...lids.slice(i + 4)]);
  const gain = beforeMinutes - afterMinutes;
  assert.ok(Math.abs(gain - (oldEdges[0] + oldEdges[1] - newEdges[0] - newEdges[1])) < 1e-9);
  if (!swap || gain > swap.gain) {
    swap = { before, after, oldEdges, newEdges, beforeMinutes, afterMinutes, gain };
  }
}

const { before, after } = result;
process.stdout.write(JSON.stringify({
  ids: parts.map(p => p.id), groupSource, original: cost(parts),
  grouped: indices(result.grouped), order: indices(result.order),
  before, after, withinBefore, withinAfter,
  boundaryBefore: before - withinBefore, boundaryAfter: after - withinAfter,
  rows, starts, swap
}) + "\n");
