'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const Planner = require('../src/optimizer.js');
const { cluster } = require('../src/groups.js');
const { parts } = require('../samples/demo.json');

const read = name => JSON.parse(execFileSync(process.execPath, [require.resolve('../scripts/film/' + name)]));
const plan = read('trace.cjs'), tree = read('group_trace.cjs');
const models = parts.map(({ dimensions, area, volume, signature }) => ({ dimensions, area, volume, signature }));
const order = models.map((_, i) => i);
const close = (a, b) => assert.ok(Math.abs(a - b) < 1e-10, a + ' differs from ' + b);
const mean = xs => xs.reduce((a, b) => a + b, 0) / xs.length;

test('595 unlabeled pairs use geometry for setup and a separate stock blend for grouping', () => {
  assert.equal(models.length, 35);
  assert.deepEqual(plan.ids, parts.map(p => p.id));
  assert.deepEqual(tree.ids, plan.ids);
  const dims = models.map(p => p.dimensions.slice().sort((x, y) => x - y));
  let pairs = 0;
  for (const i of order) {
    assert.equal(plan.minutes[i][i], 0);
    for (let j = 0; j < i; j++) {
      const g = Planner.transition(models[i], models[j], { geometry: 1 }).minutes;
      const s = mean(dims[i].map((x, k) => Math.abs(x - dims[j][k]) / Math.max(x, dims[j][k])));
      close(plan.minutes[i][j], 6 * g);
      close(plan.minutes[j][i], 6 * g);
      close(tree.geometry[i][j], g);
      close(tree.stock[i][j], s);
      close(tree.blended[i][j], (2 * g + s) / 3);
      pairs++;
    }
  }
  assert.equal(pairs, 595);
});

test('P-004 is closest to P-007, then P-010, with P-019 farther away', () => {
  const ranked = order.filter(i => i !== 3).sort((a, b) => plan.minutes[3][a] - plan.minutes[3][b]);
  assert.deepEqual(plan.nearest, ranked);
  assert.deepEqual(ranked.slice(0, 2), [6, 9]);
  close(plan.minutes[3][6], .23730238197433817);
  close(plan.minutes[3][9], .33811888327885564);
  close(plan.minutes[3][18], 2.219072257319632);
  for (const [pair, other] of [[plan.pairs.near, 6], [plan.pairs.far, 18]]) {
    assert.deepEqual([pair.a, pair.b], [3, other]);
    close(pair.distance, .60 * pair.shape + .25 * pair.scale + .15 * pair.compactness);
    close(pair.similarity, 1 - pair.distance);
    close(pair.minutes, plan.minutes[3][other]);
  }
});

test('all 34 merges minimize the direct mean distance across two active groups', () => {
  const active = order.map(i => [i]);
  assert.equal(tree.merges.length, 34);
  for (const move of tree.merges) {
    const distance = (a, b) => mean(a.flatMap(i => b.map(j => tree.blended[i][j])));
    const groups = active.filter(Boolean);
    const best = Math.min(...groups.flatMap((a, i) => groups.slice(i + 1).map(b => distance(a, b))));
    assert.equal(move.kBefore, groups.length);
    close(move.height, best);
    close(distance(move.left, move.right), best);
    assert.deepEqual(active[move.left[0]], move.left);
    assert.deepEqual(active[move.right[0]], move.right);
    assert.deepEqual(move.leaves, move.left.concat(move.right));
    if (groups.length <= 8 && best > .10) {
      assert.deepEqual(tree.cuts.find(c => c.k === groups.length).groups, groups);
    }
    active[move.left[0]] = move.leaves;
    active[move.right[0]] = null;
  }
  assert.deepEqual(tree.merges[0].leaves, [3, 6]);
  assert.deepEqual(tree.merges[3].leaves, [3, 6, 9]);
});

test('all candidate silhouette scores agree and five groups win', () => {
  assert.deepEqual(tree.cuts.map(c => c.k), [2, 3, 4, 5, 6, 7, 8]);
  assert.deepEqual(tree.cuts.map(c => +c.score.toFixed(6)),
    [.356482, .460201, .566732, .577776, .551247, .499591, .452138]);
  for (const cut of tree.cuts) {
    close(cut.score, mean(cut.points.map(({ a, b, s, group }, i) => {
      const own = cut.groups[group].filter(j => j !== i);
      const avg = members => mean(members.map(j => tree.blended[i][j]));
      close(a, own.length ? avg(own) : 0);
      close(b, Math.min(...cut.groups.filter((_, k) => k !== group).map(avg)));
      close(s, own.length ? (b - a) / Math.max(b, a) : 0);
      return s;
    })));
  }
  assert.equal(tree.selected.k, 5);
  close(tree.selected.score, Math.max(...tree.cuts.map(c => c.score)));
  assert.deepEqual(tree.selected.groups, cluster(models).map(g => g.map(p => models.indexOf(p))));
});

test('file order, P-001 greedy and winning route reproduce setup estimates and group switches', () => {
  const greedy = plan.runs[0].greedy;
  assert.deepEqual(plan.original.greedy, order);
  assert.equal(greedy[0], 0);
  greedy.slice(1).forEach((next, i) => {
    const row = plan.minutes[greedy[i]];
    close(row[next], Math.min(...greedy.slice(i + 1).map(j => row[j])));
  });
  assert.equal(plan.winner.start, 18);
  assert.deepEqual(plan.winner.refined, Planner.optimize(models).map(p => models.indexOf(p)));
  for (const [path, recorded, minutes, switches] of [
    [order, plan.original.greedyMinutes, 56.96210783042798, 25],
    [greedy, plan.runs[0].greedyMinutes, 23.915607490206092, 5],
    [plan.winner.refined, plan.winner.refinedMinutes, 21.812726085071215, 4]
  ]) {
    assert.deepEqual(path.slice().sort((a, b) => a - b), order);
    close(recorded, minutes);
    close(Planner.summarize(path.map(i => models[i])).minutes, minutes);
    const groups = path.map(i => tree.selected.points[i].group);
    assert.equal(groups.slice(1).filter((g, i) => g !== groups[i]).length, switches);
  }
});
