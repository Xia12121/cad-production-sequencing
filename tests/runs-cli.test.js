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
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'sequence batches-'));
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  const out = path.join(dir, 'output');
  const run = (...args) => spawnSync(process.execPath, [cli, ...args, '--out', out], {
    cwd: dir, encoding: 'utf8'
  });
  function plan(...args) {
    const proc = run(...args);
    assert.equal(proc.status, 0, proc.stderr);
    const report = JSON.parse(read(path.join(out, 'plan.json')));
    const [header, ...rows] = read(path.join(out, 'sequence.csv')).trimEnd().split(/\r?\n/);
    assert.equal(rows.length, report.parts.length);
    assert.ok(report.best.minutes <= report.baseline.minutes + 1e-8);
    const outputColumn = header.split(',').indexOf('output_file');
    report.parts.forEach((job, i) => {
      assert.equal(job.sequence, i + 1);
      assert.equal(job.previousId, report.parts[i - 1]?.id ?? null);
      if (job.outputFile) assert.equal(rows[i].split(',')[outputColumn], job.outputFile);
    });
    return report;
  }
  return { dir, out, run, plan };
}

test('search rounds alone produce one batch with a trace of best setup times', t => {
  const { plan } = fixture(t);
  const report = plan(path.join(samples, 'batch.json'), '--rounds', '4');
  assert.equal(report.batches, 1);
  assert.equal(report.rounds, 4);
  assert.equal(report.parts.length, 35);
  assert.equal(report.best.boundaryMinutes, 0);
  assert.deepEqual(report.trace.map(row => row.round), [0,1,2,3,4]);
  for (let i = 1; i < report.trace.length; i++) {
    assert.ok(report.trace[i].minutes <= report.trace[i - 1].minutes + 1e-8);
  }
  assert.ok(report.best.minutes <= report.trace[1].minutes + 1e-8);
});

test('a repeated batch gets unique copies, including the matching jobs at its boundaries', t => {
  const { dir, out, plan } = fixture(t);
  const input = path.join(dir, 'first');
  fs.mkdirSync(input);
  for (const id of ['P-001','P-002','P-003']) {
    fs.copyFileSync(path.join(samples, 'step', id + '.step'), path.join(input, id + '.step'));
  }
  const report = plan(input, '--batches', '3', '--copy-step');
  assert.equal(report.rounds, 6);
  assert.equal(report.batches, 3);
  assert.equal(report.parts.length, 9);
  assert.equal(new Set(report.parts.map(job => job.occurrence)).size, 9);
  assert.equal(report.best.boundaryMinutes, 0);
  assert.ok(report.repeat.boundaryMinutes > 0);
  for (const job of report.parts) {
    assert.equal(job.outputFile, 'ordered/00' + job.sequence + '_' + job.id + '.step');
    assert.deepEqual(fs.readFileSync(path.join(out, job.outputFile)),
      fs.readFileSync(path.join(input, job.id + '.step')));
    if (job.sequence === 4 || job.sequence === 7) {
      assert.equal(job.previousId, job.id);
      assert.equal(job.setupMinutes, 0);
      assert.equal(job.previousOccurrence, report.parts[job.sequence - 2].occurrence);
    }
  }
});

test('distinct batch folders keep their own models and metadata even with the same IDs', t => {
  const { dir, out, plan } = fixture(t);
  const folders = ['first','second','third'].map(name => path.join(dir, name));
  const ids = ['part1','part2'];
  const args = [];
  folders.forEach((folder, i) => {
    fs.mkdirSync(folder);
    ids.forEach((id, j) => {
      const vertices = 'vertex 0 0 0 vertex 1 0 1 vertex 0 1 ' + (1 + i * 2 + j);
      fs.writeFileSync(path.join(folder, id + '.stl'),
        'solid part\nfacet outer loop ' + vertices + ' endloop endfacet\nendsolid part\n');
    });
    const table = folder + '.csv';
    fs.writeFileSync(table, 'id,x,y,z,material\n' + ids.map(id => id + ',1,1,1,M' + i).join('\n'));
    if (i) args.push('--next');
    args.push(folder, '--table', table);
  });
  fs.writeFileSync(path.join(dir, 'settings.json'), '{"material":7,"geometry":0,"rate":60}');
  const report = plan(...args, '--rounds', '2', '--settings', 'settings.json', '--copy-step');
  assert.equal(report.batches, 3);
  assert.equal(report.parts.length, 6);
  assert.equal(report.best.withinMinutes, 0);
  assert.equal(report.best.boundaryMinutes, 14);
  assert.equal(report.best.cost, 14);
  assert.deepEqual(report.parts.map(job => job.batch), [1,1,2,2,3,3]);
  assert.deepEqual(report.parts.map(job => job.setupMinutes), [0,0,7,0,7,0]);
  for (const job of report.parts) {
    const expected = path.join(folders[job.batch - 1], job.id + '.stl');
    assert.equal(read(path.join(out, job.outputFile)), read(expected));
  }
});

test('ordered copies spanning 1,000 jobs still sort in numeric order', t => {
  const { dir, out, plan } = fixture(t);
  const input = path.join(dir, 'small models');
  fs.mkdirSync(input);
  const stl = 'solid part\nfacet outer loop vertex 0 0 0 vertex 1 0 1 vertex 0 1 2 endloop endfacet\nendsolid part\n';
  for (let i = 0; i < 84; i++) fs.writeFileSync(path.join(input, 'part' + i + '.stl'), stl);
  const report = plan(input, '--rounds', '1', '--batches', '12', '--copy-step');
  const names = fs.readdirSync(path.join(out, 'ordered')).sort();
  assert.equal(names.length, 1008);
  assert.match(names[0], /^0001_/);
  assert.match(names[999], /^1000_/);
  assert.deepEqual(names.map(name => 'ordered/' + name), report.parts.map(p => p.outputFile));
});

test('reject invalid counts, conflicting flags and a failed later input before creating output', t => {
  const { dir, out, run } = fixture(t);
  const input = path.join(samples, 'batch.json');
  for (const [key, value] of [['rounds','0'],['rounds','3.5'],['batches','13'],['batches','1e1']]) {
    assert.match(run(input, '--' + key, value).stderr, /integer from 1 to 12/);
  }
  assert.match(run(input, '--next', input, '--batches', '2').stderr, /mutually exclusive/);
  assert.match(run(input, '--next', '').stderr, /requires a folder/);
  assert.match(run(input, ...Array(12).fill(['--next', input]).flat()).stderr, /12 batches/);
  assert.match(run(input, '--next', dir, '--copy-step').stderr, /requires a folder/);
  assert.match(run(dir, '--next', dir, '--table', input).stderr, /one --table/);
  fs.writeFileSync(path.join(dir, 'bad.json'), '[]');
  assert.match(run(input, '--next', 'bad.json').stderr, /2 to 300 parts/);
  assert.equal(fs.existsSync(out), false);
});
