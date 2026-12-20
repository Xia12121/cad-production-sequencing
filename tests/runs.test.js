'use strict';

const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const test = require('node:test');
const vm = require('node:vm');
const Planner = require('../src/optimizer.js');
const Runs = require('../src/runs.js');
const { parts } = require('../samples/demo.json');

const near = (actual, expected) => assert.ok(Math.abs(actual - expected) < 1e-8,
  `expected ${expected}, received ${actual}`);
const cube = n => ({ id: String(n), dimensions: [n, n, n] });

test('three batches keep all 105 jobs and include the two real joins exactly once', () => {
  const { baseline, repeat, best, trace, report, csv } = Runs.plan(parts);
  assert.equal(trace.length, 7);
  assert.equal(report.rounds, 6);
  assert.equal(report.batches, 3);
  for (const s of [baseline, repeat, best]) {
    assert.equal(s.order.length, 105);
    near(s.minutes, Planner.summarize(s.order).minutes);
    near(s.cost, s.minutes * 1.5);
    near(s.minutes, s.withinMinutes + s.boundaryMinutes);
    assert.equal(s.blocks[0].boundaryMinutes, 0);
    for (const b of s.blocks) {
      assert.deepEqual(new Set(b.order), new Set(parts));
      near(b.minutes, Planner.summarize(b.order).minutes);
      near(b.cumulativeMinutes, Planner.summarize(s.order.slice(0, b.index * 35)).minutes);
    }
  }
  assert.deepEqual([baseline, repeat, best].map(s => s.minutes.toFixed(2)), ['173.05','69.14','65.44']);
  assert.deepEqual([baseline, repeat, best].map(s => s.familyChanges), [75,14,12]);
  assert.deepEqual(best.blocks.map(b => b.direction), ['Forward','Reverse','Forward']);
  near(best.minutes, 3 * trace.at(-1).minutes);
  near(best.boundaryMinutes, 0);
  near(repeat.boundaryMinutes, 2 * Planner.transition(repeat.order[34], repeat.order[35]).minutes);
  near(repeat.minutes - best.minutes, repeat.boundaryMinutes);
  assert.equal(report.parts.length, 105);
  assert.equal(new Set(report.parts.map(p => p.occurrence)).size, 105);
  assert.deepEqual(report.parts.filter(p => p.boundary).map(p => p.sequence), [36,71]);
  for (const [i, p] of report.parts.entries()) {
    assert.equal(p.sequence, i + 1);
    assert.equal(p.batch, 1 + Math.floor(i / 35));
    assert.equal(p.position, i % 35 + 1);
    assert.equal(p.previousOccurrence, report.parts[i - 1]?.occurrence ?? null);
    assert.equal(p.previousId, best.order[i - 1]?.id ?? null);
    assert.equal(p.id, best.order[i].id);
    near(p.setupMinutes, Planner.transition(best.order[i - 1], best.order[i]).minutes);
  }
  near(report.parts.at(-1).cumulativeSetupMinutes, best.minutes);
  near(report.parts.at(-1).cumulativeCostUSD, best.cost);
  assert.equal(csv, Runs.toCSV(report));
  assert.equal(csv.trim().split('\r\n').length, 106);
});

test('mixed batches may keep a slower internal path to avoid two costly changes', () => {
  // The 1,2,3 route costs 5 minutes but would need 2 more to return to 2.
  // Keeping 1,3,2 costs 6 minutes internally, with no incoming or outgoing cost.
  const input = [[cube(1)], [cube(1), cube(3), cube(2)], [cube(2)]];
  const { repeat, best, report } = Runs.planBatches(input);
  near(repeat.minutes, 7);
  near(best.minutes, 6);
  assert.equal(best.blocks[1].round, 0);
  assert.equal(best.familyChanges, null);
  assert.deepEqual(best.order, input.flat());
  assert.deepEqual(report.batchTraceIndices, [0,1,2]);
  assert.equal(report.traces.length, 3);
});

test('mixed-batch dynamic programming equals enumeration over both orientations of every candidate', () => {
  const batches = [[6,4,8,7], [3,1,9,5], [8,2,7,5]].map((sizes, b) =>
    sizes.map(n => ({...cube(n), material: 'M' + (n % 3), tools: ['T' + (n + b) % 2]})));
  const settings = { material: 3, geometry: 1, rate: 120 };
  const options = batches.map(batch => Planner.refine(batch, settings, 3)
    .flatMap(({order}) => [order, order.slice().reverse()]));
  let min = Infinity;
  for (const a of options[0]) for (const b of options[1]) for (const c of options[2]) {
    min = Math.min(min, Planner.summarize([...a,...b,...c], settings).minutes);
  }
  let previous = Infinity;
  for (let rounds = 1; rounds <= 12; rounds++) {
    const {baseline, repeat, best} = Runs.planBatches(batches, settings, rounds);
    if (rounds === 3) near(best.minutes, min);
    assert.ok(best.minutes <= Math.min(previous, baseline.minutes, repeat.minutes) + 1e-8);
    previous = best.minutes;
    near(best.cost, 2 * best.minutes);
    best.blocks.forEach((b,i) => assert.deepEqual(new Set(b.order), new Set(batches[i])));
  }
});

test('zero-minute joins and nonzero joins both preserve batch and process information', () => {
  const a = { ...cube(1), material: 'Al', label: 'A' };
  const b = { ...cube(1), material: 'Steel', label: 'B' };
  const { best, report } = Runs.planBatches([[a],[b],[b],[a]], { material: 11, rate: 0 }, 1);
  near(best.withinMinutes, 0);
  near(best.boundaryMinutes, 22);
  near(best.cost, 0);
  assert.equal(best.familyChanges, 2);
  assert.deepEqual(report.parts.map(p => p.boundary), [false,true,true,true]);
  assert.deepEqual(report.parts.map(p => p.setupMinutes), [0,11,0,11]);
  assert.deepEqual(report.parts.map(p => p.cumulativeSetupMinutes), [0,11,11,22]);
  const single = Runs.plan([a], {}, 12, 1);
  assert.equal(single.best.minutes, 0);
  assert.equal(single.best.order.length, 1);
  assert.equal(single.trace.length, 13);
});

test('one refinement per distinct batch input, as an offline browser module', () => {
  let calls = 0;
  const page = { Planner: { ...Planner, refine(...args) { calls++; return Planner.refine(...args); } } };
  vm.runInNewContext(readFileSync(require.resolve('../src/runs.js'),'utf8'), page);
  const batch = Object.freeze([cube(3),cube(1),cube(2)].map(Object.freeze));
  const result = page.Runs.plan(batch, {}, 2, 12);
  assert.equal(calls, 1);
  assert.equal(result.report.traces.length, 1);
  assert.equal(result.best.order.length, 36);
  for (const p of result.best.order) assert.ok(batch.includes(p));
  assert.equal(result.csv, Runs.plan(batch, {}, 2, 12).csv);
});

test('serialized reports exclude source payloads and safely quote untrusted CSV values', () => {
  const x = { ...cube(1), source: 'local/private.step', id: '  =a,"b"', positions: new Float64Array(2000) };
  x.circular = x;
  const {report,csv} = Runs.plan([x], {privateKey:'ignored'}, 1, 2);
  assert.doesNotMatch(JSON.stringify(report), /positions|private|circular|ignored/);
  assert.equal(report.parts[0].id, x.id);
  assert.ok(csv.includes('"\'  =a,""b"""'));
  report.parts[1].outputFile = 'ordered/02,model.step';
  assert.ok(Runs.toCSV(report).includes(',"ordered/02,model.step"'));
});

test('invalid counts, empty batches and invalid costs are rejected before export', () => {
  for (const n of [0, -1, 13, 1.5, '2', null, NaN]) {
    assert.throws(() => Runs.plan([cube(1)], {}, n, 1), RangeError);
    assert.throws(() => Runs.plan([cube(1)], {}, 1, n), RangeError);
  }
  assert.throws(() => Runs.planBatches([]), RangeError);
  assert.throws(() => Runs.planBatches([[cube(1)], []]), RangeError);
  assert.throws(() => Runs.plan([{}]), TypeError);
  assert.throws(() => Runs.plan([cube(1)], {rate:-1}), RangeError);
});
