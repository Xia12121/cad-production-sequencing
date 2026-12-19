'use strict';

const assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const test = require('node:test');

const cli = path.resolve(__dirname, '../sequence.js');
const samples = path.resolve(__dirname, '../samples');
const read = file => fs.readFileSync(file, 'utf8');

function fixture(t) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'sequence cli-'));
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  const input = path.join(dir, 'CAD input');
  const out = path.join(dir, 'output');
  fs.mkdirSync(input);

  function add(name, id) {
    const file = path.join(input, name);
    fs.mkdirSync(path.dirname(file), { recursive: true });
    fs.copyFileSync(path.join(samples, 'step', id + '.step'), file);
  }

  function run(...args) {
    return spawnSync(process.execPath, [cli, ...args, '--out', out], { cwd: dir, encoding: 'utf8' });
  }

  function plan(...args) {
    const result = run(...args);
    assert.equal(result.status, 0, result.stderr);
    const json = JSON.parse(read(path.join(out, 'plan.json')));
    const csv = read(path.join(out, 'sequence.csv')).trim().split(/\r?\n/);
    assert.match(csv[0], /^sequence,id,source,/);
    assert.equal(csv.length, json.parts.length + 1);
    assert.ok(json.selected.minutes <= json.original.minutes + 1e-8);
    json.parts.forEach((p, i) => {
      assert.equal(p.sequence, i + 1);
      assert.equal(p.previousId, i ? json.parts[i - 1].id : null);
      assert.ok(!('positions' in p));
      assert.ok(csv[i + 1].startsWith([p.sequence, p.id, p.source, ''].join(',')));
    });
    return json;
  }
  return { dir, input, out, add, run, plan };
}

test('CLI sequences unlabeled STEP files and copies the selected order without changing the originals', t => {
  const { add, input, out, plan } = fixture(t);
  add('part1.step', 'P-001'); // Square bridge drawer pull
  add('part2.STP', 'P-002');  // Desk tray
  add('part10.step', 'P-003'); // Ribbon drawer pull
  if (process.platform !== 'win32') {
    fs.symlinkSync(input, path.join(input, 'loop'));
    fs.symlinkSync(path.join(input, 'part2.STP'), path.join(input, 'duplicate.step'));
  }
  const before = fs.readdirSync(input);
  const result = plan(input, '--copy-step');
  assert.deepEqual(fs.readdirSync(input), before);
  const ids = result.parts.slice().sort((a, b) => a.originalPosition - b.originalPosition).map(p => p.id);
  assert.deepEqual(ids, ['part1', 'part2', 'part10']);
  assert.ok(result.savedMinutes > 0);
  assert.notEqual(result.parts[1].id, 'part2', 'The two drawer pulls should be adjacent.');
  for (const p of result.parts) {
    assert.ok(p.signature.length && p.area > 0 && p.volume > 0);
    assert.equal(p.material, '');
    assert.equal(p.family, '');
    assert.equal(p.outputFile, 'ordered/00' + p.sequence + '_' + p.source);
    const copy = path.join(out, p.outputFile);
    assert.deepEqual(fs.readFileSync(copy), fs.readFileSync(path.join(input, p.source)));
  }
});

test('CLI resolves EvolveCAD final STEP paths from a relocated run, excluding earlier attempts', t => {
  const { input, add, plan } = fixture(t);
  const tasks = [['test_001_tray', 'P-002'], ['test_002_stand', 'P-025'], ['test_003_failed', 'P-004']];
  for (const [task, model] of tasks) {
    const base = 'stage/tasks/' + task;
    add(base + '/attempt_01/model.step', 'P-003');
    const final = base + '/attempt_02/model.step';
    add(final, model);
    fs.writeFileSync(path.join(input, base, 'result.json'), JSON.stringify({
      task_id: task, status: 'ok', final: { step_file: '/previous/host/' + final }
    }));
    fs.writeFileSync(path.join(input, base, 'check.json'), JSON.stringify({
      strict_success: !task.endsWith('failed')
    }));
  }
  const { parts, warnings } = plan(input);
  assert.ok(warnings.some(text => text.includes('test_003_failed')));
  assert.equal(parts.length, 2);
  for (const p of parts) {
    assert.ok(['test_001_tray', 'test_002_stand'].includes(p.id));
    assert.equal(p.source, 'stage/tasks/' + p.id + '/attempt_02/model.step');
    assert.ok(Math.abs(p.dimensions[0] - (p.id.endsWith('tray') ? 204 : 86)) < .1);
  }
});

test('CLI joins matching table order and process metadata with measured geometry', t => {
  const { dir, add, input, plan } = fixture(t);
  add('trays/DT-02.step', 'P-013');
  add('DP-01.step', 'P-001');
  fs.writeFileSync(path.join(dir, 'jobs.csv'),
    'id,x,y,z,material,fixture\nDT-02,1,1,1,Steel,Vise\nDP-01,2,2,2,Al,Chuck\n');
  fs.writeFileSync(path.join(dir, 'weights.json'), '{"material":20,"rate":60}');
  const result = plan(input, '--table', 'jobs.csv', '--settings', 'weights.json');
  const p = result.parts[0];
  assert.equal(p.id, 'DT-02');
  assert.equal(p.source, 'trays/DT-02.step');
  assert.equal(p.material, 'Steel');
  assert.equal(p.dimensions[0], 200);
  assert.ok(p.signature);
  assert.equal(result.selected.material, 20);
  // $60/hour is $1/minute, up to rounding in the multiply and divide.
  assert.ok(Math.abs(result.selected.cost - result.selected.minutes) < 1e-9);
});

test('CLI handles the 35-design sample table alone and refuses an existing output folder', t => {
  const { out, run, plan } = fixture(t);
  const input = path.join(samples, 'batch.json');
  const result = plan(input);
  const ids = Array.from({ length: 35 }, (_, i) => 'P-' + String(i + 1).padStart(3, '0'));
  assert.deepEqual(result.parts.map(p => p.id).sort(), ids);
  assert.ok(result.savedMinutes > 0);
  const csv = path.join(out, 'sequence.csv');
  fs.writeFileSync(csv, 'keep this file');
  const again = run(input);
  assert.notEqual(again.status, 0);
  assert.match(again.stderr, /already exists/);
  assert.equal(read(csv), 'keep this file');
});

test('CLI rejects bad settings, incompatible flags and malformed models before writing output', t => {
  const { out, input, dir, run } = fixture(t);
  fs.writeFileSync(path.join(dir, 'bad.json'), '{"rate":-1}');
  const sample = path.join(samples, 'batch.json');
  assert.match(run(sample, '--settings', 'bad.json').stderr, /non-negative/);
  assert.match(run(sample, '--copy-step').stderr, /requires a folder/);
  fs.writeFileSync(path.join(input, 'bad.stl'), 'invalid');
  fs.writeFileSync(path.join(input, 'other.stl'), 'invalid');
  assert.match(run(input).stderr, /bad\.stl/);
  assert.equal(fs.existsSync(out), false);
});
