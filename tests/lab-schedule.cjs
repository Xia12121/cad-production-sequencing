// Run with: node --test tests/lab-schedule.cjs
'use strict';
const assert = require('node:assert/strict');
const {test} = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
require('../web/lab/engine.js');

const {plan, csv, roles, clock, defaults} = globalThis.Factory;
const load = name => fs.readFileSync(path.join(__dirname, '../demo-data/cad100', name + '.csv'), 'utf8');
const [header, ...rows] = load('parts').trim().split(/\r?\n/);
const fields = header.split(',');
const parts = Object.freeze(rows.map(line => {
  const values = line.split(',');
  return Object.freeze(Object.fromEntries(fields.map((k, i) => [k, values[i]])));
}));

test('The browser reproduces every job and timestamp in both Python schedules', () => {
  for (const [mode, batches, setups, first, last] of [
    ['batched', 89, 89, 17, 347], ['individual', 432, 402, 9, 583]
  ]) {
    const result = plan([...parts].reverse(), {mode});
    assert.deepEqual(result.stats, {first, last, setups, batches});
    assert.equal(csv(result), load(mode));
  }
  const {orders} = plan(parts);
  assert.equal(orders.O001.ready, 14);
  assert.deepEqual(orders.O001.parts.P2.orders, ['O001', 'O026', 'O038', 'O042', 'O098']);
  assert.equal(orders.O001.parts.P3, orders.O002.parts.P8);
  assert.notEqual(orders.O001.parts.P3, orders.O015.parts.P65);
  assert.equal(clock(orders.O018.engrave.finish), '09:21');
  assert.equal(clock(orders.O018.assembly.start), '09:23');
  assert.equal(clock(orders.O090.finish), '13:47');
  assert.equal(clock(27.5), '08:27:30');
});

test('Split lots are reordered by their first member. A cap of one reproduces individual timing.', () => {
  assert.deepEqual(plan(parts, {limit: 1}).stats, plan(parts, {mode: 'individual'}).stats);
  assert.equal(csv(plan(parts, {limit: 18})), load('batched'));
  const capped = plan(parts, {limit: 2});
  assert.deepEqual(capped.stats, {first: 11, last: 471, batches: 251, setups: 246});
  assert.deepEqual(capped.orders.O001.parts.P2.orders, ['O001', 'O026']);
  assert.deepEqual(capped.orders.O038.parts.P161.orders, ['O038', 'O042']);
  assert.ok(capped.orders.O038.parts.P161.start > capped.orders.O002.parts.P6.start);
});

test('Each part is made once. No machine overlaps or premature kit releases.', () => {
  const input = new Map(parts.map(p => [p.part, p]));
  for (const options of [
    ...Array.from({length: 19}, (_, limit) => ({limit})),
    {setupScale: 0}, {mode: 'individual', assemblyTime: 6}, {limit: 3, setupScale: 1.5, bodyTime: 1.3, assemblyTime: 2.5}
  ]) {
    const {jobs, orders, stats} = plan(parts, options);
    const settings = {...defaults, ...options};
    const seen = new Set();
    const previous = new Map();
    const sequence = [];
    for (const job of jobs) {
      const last = previous.get(job.station);
      assert.ok(job.start >= (last?.finish ?? 0));
      previous.set(job.station, job);
      assert.ok(Math.abs(job.finish - job.start - job.setup - job.quantity * job.unit) < 1e-7);
      if (!job.parts.length) {
        if (job.station === 'Engraving') sequence.push(job.task);
        continue;
      }
      assert.equal(job.quantity, job.parts.length);
      assert.ok(!settings.limit || job.quantity <= settings.limit);
      assert.ok(!last || job.orders[0] >= last.orders[0]);
      assert.equal(job.start, last?.finish ?? 0);
      if (last?.shape === job.shape || !settings.setupScale) assert.equal(job.setup, 0);
      if (job.station === 'Body') assert.equal(job.unit, settings.bodyTime);
      for (const [i, id] of job.parts.entries()) {
        const src = input.get(id);
        assert.ok(!seen.has(id));
        seen.add(id);
        assert.equal(src.role, job.station);
        assert.equal(src.order, job.orders[i]);
        assert.equal(src.shape, job.shape);
        assert.equal(orders[src.order].parts[id], job);
      }
    }
    assert.equal(seen.size, 432);
    assert.deepEqual([...previous.keys()], roles);
    assert.equal(Object.keys(orders).length, 100);
    assert.equal(jobs.length, stats.batches + 200);
    assert.equal(stats.setups, jobs.filter(j => j.setup > 0).length);
    assert.deepEqual(sequence, Object.keys(orders).sort((a, b) =>
      orders[a].ready - orders[b].ready || a.localeCompare(b)));
    for (const kit of Object.values(orders)) {
      assert.equal(kit.ready, Math.max(...Object.values(kit.parts).map(j => j.finish)));
      assert.ok(kit.engrave.start >= kit.ready);
      assert.ok(kit.assembly.start >= kit.engrave.finish);
      assert.equal(kit.assembly.unit, settings.assemblyTime);
      assert.equal(kit.finish, kit.assembly.finish);
    }
  }
});

test('Reject duplicate IDs, incompatible groups and invalid scheduling parameters', () => {
  const p = parts[1];
  assert.throws(() => plan([p, p]), /duplicate/);
  for (const change of [{role: 'Lid'}, {shape: 'G999'}]) {
    assert.throws(() => plan([p, {...p, order: 'O002', part: 'P999', ...change}]), /Incompatible/);
  }
  for (const options of [{limit: -1}, {limit: 1.1}, {bodyTime: NaN}, {setupScale: -1},
    {assemblyTime: 0}, {mode: 'invalid'}]) {
    assert.throws(() => plan(parts, options), RangeError);
  }
});

test('The same dispatch policy isolates the effect of changing the eight body geometries', () => {
  const source = path.join(__dirname, '../demo-data/refinement100');
  const results = {};
  for (const state of ['before', 'after']) {
    const text = fs.readFileSync(path.join(source, 'cad', state + '.csv'), 'utf8');
    const [columns, ...records] = text.trim().split(/\r?\n/);
    assert.equal(columns, header);
    const members = records.map(line => {
      const values = line.split(',');
      return Object.fromEntries(fields.map((key, i) => [key, values[i]]));
    });
    for (const mode of ['individual', 'batched']) {
      const actual = plan(members, {mode});
      assert.equal(csv(actual), fs.readFileSync(path.join(source, state, mode + '.csv'), 'utf8'));
    }
    results[state] = plan(members);
  }
  const {before, after} = results;
  assert.equal(before.stats.last - after.stats.last, 32);
  assert.equal(before.orders.O026.finish - after.orders.O026.finish, 76);
  assert.equal(before.orders.O001.finish - after.orders.O001.finish, -2);
  assert.equal(before.orders.O026.parts.P108.task, 'P108');
  assert.equal(after.orders.O026.parts.P108.task, 'B002');
});
