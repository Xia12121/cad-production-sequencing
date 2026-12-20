// Replay the display clustering of the 35 synthetic STEP models.
// node scripts/film/group_trace.cjs emits one JSON object with zero-based indices.
'use strict';
const assert = require('node:assert/strict');
const Report = require('../../src/report.js');
const ShapeGroups = require('../../src/groups.js');
const { parts } = process.argv.includes('--eighty') ? require('../../samples/eighty/demo.json') : require('../../samples/demo.json');

// Do not pass annotations, names or production attributes into either score.
const models = parts.map(({ area, volume, signature, dimensions }) =>
  ({ area, volume, signature, dimensions }));
const n = models.length;
const ids = parts.map(p => p.id);
const dimensions = models.map(p => [...p.dimensions].sort((a, b) => a - b));
const zeros = () => models.map(() => Array(n).fill(0));
const geometry = zeros(), stock = zeros(), blended = zeros();
for (let i = 0; i < n; i++) {
  for (let j = 0; j < i; j++) {
    const g = 1 - Report.similarity(models[i], models[j]);
    const s = dimensions[i].reduce((sum, a, k) => {
      const b = dimensions[j][k];
      return sum + Math.abs(a - b) / Math.max(a, b) / 3;
    }, 0);
    geometry[i][j] = geometry[j][i] = g;
    stock[i][j] = stock[j][i] = s;
    blended[i][j] = blended[j][i] = (2 * g + s) / 3;
  }
}

// At a candidate cut, a is the mean distance to the other members of the
// same group. b is the smallest mean distance to any other group.
function evaluate(groups, nextHeight) {
  const k = groups.length;
  const points = Array(n);
  let total = 0;
  groups.forEach((members, group) => {
    for (const i of members) {
      let a = 0, b = Infinity, neighbor;
      groups.forEach((others, index) => {
        const sum = others.reduce((acc, j) => acc + blended[i][j], 0);
        if (index === group) a = members.length === 1 ? 0 : sum / (members.length - 1);
        else if (sum / others.length < b) {
          b = sum / others.length;
          neighbor = index;
        }
      });
      const s = members.length === 1 ? 0 : (b - a) / (Math.max(a, b) || 1);
      points[i] = { group, neighbor, a, b, s };
      total += s;
    }
  });
  return { k, score: total / n, groups, nextHeight, mergeCount: n - k, points };
}

// One active slot per cluster, retaining the smallest original leaf index.
// Internal node IDs start at n. Immutable leaf arrays preserve cut snapshots.
const active = models.map((_, i) => [i]);
const nodes = models.map((_, i) => i);
const link = blended.map(row => row.slice());
const merges = [], cuts = [];
let selected;
for (let k = n; k > 1; k--) {
  let a, b, height = Infinity;
  for (let i = 0; i < n; i++) if (active[i]) {
    for (let j = i + 1; j < n; j++) if (active[j] && link[i][j] < height) {
      a = i;
      b = j;
      height = link[i][j];
    }
  }

  // Evaluate before taking the next merge. A tie favors the smaller cut.
  if (k <= 8 && height > .10) {
    const cut = evaluate(active.filter(Boolean), height);
    cuts.push(cut);
    if (cut.score >= (selected?.score ?? 0)) selected = cut;
  }

  const left = active[a], right = active[b], leaves = left.concat(right);
  const index = merges.length, node = n + index;
  merges.push({ index, kBefore: k, kAfter: k - 1, node, leftNode: nodes[a],
    rightNode: nodes[b], left, right, leaves, height });

  // Check each linkage against the direct mean of every cross-group pair.
  let sum = 0;
  for (const i of left) for (const j of right) sum += blended[i][j];
  assert.ok(Math.abs(height - sum / (left.length * right.length)) < 1e-12);
  for (let i = 0; i < n; i++) if (active[i] && i !== a && i !== b) {
    link[a][i] = link[i][a] =
      (left.length * link[i][a] + right.length * link[i][b]) / leaves.length;
  }
  active[a] = leaves;
  active[b] = null;
  nodes[a] = node;
}

assert.ok(selected, 'Expected a qualifying cut for the synthetic STEP batch.');
const actual = ShapeGroups.cluster(models).map(group => group.map(model => models.indexOf(model)));
assert.deepEqual(selected.groups, actual);
assert.equal(merges.length, n - 1);
process.stdout.write(JSON.stringify({
  ids, dimensions, geometry, stock, blended, merges, cuts: cuts.reverse(), selected
}) + '\n');
