// Run with node scripts/film/trace.cjs. All model and route indices are zero-based.
// Only the numeric STEP descriptors from scripts/cache-step.js enter scoring.
'use strict';
const assert = require('node:assert/strict');
const Planner = require('../../src/optimizer.js');
const { parts } = process.argv.includes('--eighty') ? require('../../samples/eighty/demo.json') : require('../../samples/demo.json');
const geometry = parts.map(({ area, volume, signature }) => ({ area, volume, signature }));
const features = geometry.map(p => ({
  ...p, scale: Math.sqrt(p.area), compactness: p.volume / p.area ** 1.5
}));
const weights = { shape: .60, scale: .25, compactness: .15, minutes: Planner.defaults.geometry };
const minutes = geometry.map(a => geometry.map(b => Planner.transition(a, b).minutes));
const order = geometry.map((_, i) => i);
const n = order.length;
const eps = 1e-9;
const edge = (i, j) => i == null || j == null ? 0 : minutes[i][j];
const score = path => path.reduce((sum, j, i) => sum + edge(path[i - 1], j), 0);
const relative = (a, b) => Math.abs(a - b) / Math.max(a, b);

function pair(a, b) {
  const x = features[a], y = features[b];
  const shape = Planner.transition({ signature: x.signature }, { signature: y.signature },
    { geometry: 1 }).minutes;
  const scale = relative(x.scale, y.scale);
  const compactness = relative(x.compactness, y.compactness);
  const distance = edge(a, b) / weights.minutes;
  assert.ok(Math.abs(weights.shape * shape + weights.scale * scale +
    weights.compactness * compactness - distance) < eps);
  return { a, b, shape, scale, compactness, distance, similarity: 1 - distance, minutes: edge(a, b) };
}

function greedy(start) {
  const path = [start];
  const remaining = new Set(order);
  remaining.delete(start);
  while (remaining.size) {
    const last = path.at(-1);
    let next;
    for (const i of remaining) {
      if (next == null || edge(last, i) < edge(last, next) - eps) next = i;
    }
    path.push(next);
    remaining.delete(next);
  }
  return path;
}

// Replay the same best-improvement scan as optimizer.js, retaining intermediate
// frames for the film. Missing exterior neighbors cost zero on an open route.
function trace(seed) {
  let path = seed;
  const moves = [];
  for (let pass = 0; pass < 2 * n; pass++) {
    let gain = 0, lo, hi, oldEdges, newEdges;
    for (let i = n - 2; i >= 0; i--) {
      for (let j = i + 1; j < n; j++) {
        const a = path[i - 1], b = path[i], c = path[j], d = path[j + 1];
        const saved = edge(a, b) + edge(c, d) - edge(a, c) - edge(b, d);
        if (saved > gain + eps) {
          gain = saved;
          lo = i;
          hi = j;
          oldEdges = [edge(a, b), edge(c, d)];
          newEdges = [edge(a, c), edge(b, d)];
        }
      }
    }
    if (!gain) break;
    const before = path;
    path = [...before.slice(0, lo), ...before.slice(lo, hi + 1).reverse(), ...before.slice(hi + 1)];
    const beforeMinutes = score(before), afterMinutes = score(path);
    assert.ok(Math.abs(beforeMinutes - afterMinutes - gain) < eps);
    moves.push({ lo, hi, before, after: path, oldEdges, newEdges, beforeMinutes, afterMinutes, gain });
  }
  const flipped = path[0] > path[n - 1];
  const refined = flipped ? path.slice().reverse() : path;
  return { start: seed[0], greedy: seed, greedyMinutes: score(seed), moves, flipped,
    refined, refinedMinutes: score(refined) };
}

const original = trace(order);
const runs = order.map(i => trace(greedy(i)));
const selected = Planner.optimize(geometry).map(p => geometry.indexOf(p));
const winner = [original, ...runs].find(r => r.refined.every((v, i) => v === selected[i]));
assert.ok(winner, 'No replay matched the production optimizer.');
assert.ok([original, ...runs].every(r => r.refinedMinutes >= winner.refinedMinutes - eps));
assert.deepEqual(Planner.optimize(parts).map(p => parts.indexOf(p)), selected);

// Select the explanatory examples only after the search has finished.
const ids = parts.map(p => p.id);
const base = ids.indexOf('P-004');
const nearest = order.filter(i => i !== base).sort((a, b) => minutes[base][a] - minutes[base][b]);
const pairs = { near: pair(base, nearest[0]), far: pair(base, ids.indexOf('P-019')) };
process.stdout.write(JSON.stringify({
  ids, features, weights, minutes, nearest, pairs, original, from4: runs[base], winner, runs,
  example: original.moves[0]
}) + '\n');
