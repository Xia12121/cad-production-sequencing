const test = require('node:test');
const assert = require('node:assert/strict');
const { select } = require('../src/batch.js');

function model(path) {
  return {path, text: async () => { throw Error('Must not read model payloads during selection.'); }};
}
function json(path, data) { return {path, text: async () => JSON.stringify(data)}; }
function task(id, options = {}) {
  const dir = (options.prefix ?? 'run/tasks/') + id;
  const record = {
    task_id: id, status: 'ok', attempts: [{success: true}, {success: true}],
    final: {step_file: '/stale/machine/tasks/' + id + '/attempt_01/model.step'},
    ...options.record
  };
  const entries = [
    model(dir + '/attempt_02/model.step'),
    json(dir + '/result.json', record),
    model(dir + '/attempt_01/model.step'),
    json(dir + '/first_check.json', {strict_success: false})
  ];
  if (options.check !== undefined) entries.push(json(dir + '/check.json', {strict_success: options.check}));
  return entries;
}

test('stale absolute paths select the exact attempt per task, ordered naturally', async () => {
  const first = task('part_2', {record: {final: {step_file: 'attempt_02/model.step'}}});
  const last = task('part_10');
  const out = await select([...last, ...first, model('run/preview.stl'), model('run/task.py')]);
  assert.equal(out.evolve, true);
  assert.deepEqual(out.warnings, []);
  assert.deepEqual(out.models, [
    {id: 'part_2', path: first[0].path, entry: first[0]},
    {id: 'part_10', path: last[2].path, entry: last[2]}
  ]);
});

test('final strict check is authoritative even when the agent ran out of budget', async () => {
  const out = await select([
    ...task('accepted', {prefix: '', check: true, record: {status: 'budget_exhausted'}}),
    ...task('rejected', {prefix: '', check: false}),
    ...task('tampered', {prefix: '', check: true, record: {version_tampered: ['agent.py']}}),
    ...task('crashed', {prefix: '', record: {status: 'worker_crash'}})
  ]);
  assert.deepEqual(out.models.map(m => m.id), ['accepted']);
  assert.equal(out.warnings.length, 3);
  assert.ok(out.warnings.every(s => s.startsWith('Skipped ')));
});

test('do not replace a missing final file with another attempt or a different task', async () => {
  const dead = name => ({record: {final: {step_file: name}}});
  const out = await select([
    ...task('a', dead(null)),
    ...task('b', dead('attempt_99/model.step')),
    ...task('c', dead('../a/attempt_01/model.step')),
    ...task('d', dead('/elsewhere/tasks/c/attempt_01/model.step')),
    ...task('e', dead('model.step')),
    ...task('f', {record: {task_id: 'g'}})
  ]);
  assert.deepEqual(out.models, []);
  assert.equal(out.warnings.length, 6);
});

test('missing reports allow only unambiguous tasks and invalid JSON never triggers fallback', async () => {
  const out = await select([
    model('tasks/U/attempt_01/model.step'),
    model('tasks/V/attempt_01/model.step'),
    model('tasks/V/attempt_02/model.step'),
    model('tasks/W/attempt_01/model.step'),
    {path: 'tasks/W/result.json', text: async () => '{'},
    model('tasks/X/attempt_01/model.step'),
    json('tasks/X/check.json', {strict_success: false})
  ]);
  assert.deepEqual(out.models.map(m => m.id), ['U']);
  assert.equal(out.warnings.length, 4);
  assert.match(out.warnings[0], /Included U/);
  assert.match(out.warnings[1], /Skipped V/);
  assert.match(out.warnings[2], /Skipped W/);
  assert.match(out.warnings[3], /Skipped X/);
});

test('repeated task IDs in separate stages require a single-stage selection', async () => {
  await assert.rejects(select([
    ...task('A', {prefix: 'v1/tasks/'}), ...task('A', {prefix: 'v2/tasks/'})
  ]), /one EvolveCAD stage/);
});

test('direct tasks folder retains failure diagnostics even without any attempt files', async () => {
  const batch = await select([json('part_A/result.json', {status: 'worker_crash', final: {step_file: null}})]);
  assert.equal(batch.evolve, true);
  assert.deepEqual(batch.models, []);
  assert.match(batch.warnings[0], /Skipped part_A/);
});

test('individual models keep input order, folders use natural order and ignore unrelated content', async () => {
  const names = ['part10.STEP', 'part1.stp', 'notes.md', 'part2.stl', 'table.csv', '.DS_Store'];
  const individual = await select(names.map(model));
  assert.equal(individual.evolve, false);
  assert.deepEqual(individual.models.map(m => m.id), ['part10', 'part1', 'part2']);
  const folder = await select(names.map(name => model('models/' + name)));
  assert.deepEqual(folder.models.map(m => m.id), ['part1', 'part2', 'part10']);
  assert.deepEqual(folder.warnings, []);
  await assert.rejects(select([model('part.step'), model('part.stl')]), /unique/);
  await assert.rejects(select([model('folder/../part.step')]), /relative paths/);
});
