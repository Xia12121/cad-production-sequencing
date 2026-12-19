'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const zip = require('../src/zip.js');

const sample = [
  { name: '001_支架.step', data: Buffer.from('123456789') },
  { name: '002_model.stl', data: new Uint8Array([7, 0, 1, 255, 2, 3]).subarray(1, 5) },
  { name: 'sequence.csv', data: new Uint8Array(0) }
];

test('ordered filenames are portable, flat and bounded in UTF-8 bytes', () => {
  assert.equal(zip.filename(0, 'FL-01', 'attempt_01/model.step'), '001_FL-01.step');
  assert.equal(zip.filename(27, 'A:B/C\\D', 'subdir/PART.STP'), '028_A_B_C_D.STP');
  assert.equal(zip.filename(109, ' ..', 'unknown.stl'), '110_part.stl');
  const name = zip.filename(79, '支架'.repeat(300), 'a.step');
  assert.ok(Buffer.byteLength(name) <= 255);
  assert.match(name, /^080_[支架]+\.step$/);
  assert.throws(() => zip.filename(-1, 'part', 'part.stp'));
  assert.throws(() => zip.filename(0, 'part', 'part.step.exe'));
});

test('ZIP local headers and central directory have matching offsets, UTF-8 names and CRCs', async () => {
  const archive = await zip.build(sample);
  assert.equal(archive.type, 'application/zip');
  const bytes = Buffer.from(await archive.arrayBuffer());
  const end = bytes.length - 22;
  assert.equal(bytes.readUInt32LE(end), 0x06054b50);
  assert.equal(bytes.readUInt16LE(end + 10), sample.length);
  const first = bytes.readUInt32LE(end + 16);
  assert.equal(first + bytes.readUInt32LE(end + 12), end);
  let cursor = first;
  let local = 0;
  for (const { name, data } of sample) {
    assert.equal(bytes.readUInt32LE(cursor), 0x02014b50);
    assert.equal(bytes.readUInt32LE(cursor + 42), local);
    assert.equal(bytes.readUInt32LE(local), 0x04034b50);
    assert.equal(bytes.readUInt16LE(local + 6), 0x800);
    assert.equal(bytes.readUInt16LE(local + 8), 0);
    assert.equal(bytes.readUInt32LE(cursor + 16), bytes.readUInt32LE(local + 14));
    assert.equal(bytes.readUInt32LE(local + 18), data.byteLength);
    const length = bytes.readUInt16LE(local + 26);
    assert.equal(bytes.toString('utf8', local + 30, local + 30 + length), name);
    assert.equal(bytes.toString('utf8', cursor + 46, cursor + 46 + length), name);
    local += 30 + length;
    assert.deepEqual(bytes.subarray(local, local + data.byteLength), Buffer.from(data));
    local += data.byteLength;
    cursor += 46 + length;
  }
  assert.equal(bytes.readUInt32LE(14), 0xcbf43926); // Standard CRC-32 of 123456789
  assert.equal(local, first);
  assert.equal(cursor, end);
});

test('archive rejects traversal, ambiguous or duplicate names and nonbinary data', async () => {
  for (const name of ['', '../part', 'a/b', '..\\part', 'a:bad', 'a\u0000b', 'CLOCK.', 'CON.step', 'X'.repeat(256)]) {
    await assert.rejects(zip.build([{ name, data: sample[0].data }]), /filename/);
  }
  await assert.rejects(zip.build([{ name: 'report.csv', data: 'text' }]), /Uint8Array/);
  await assert.rejects(zip.build([...sample, { ...sample[2], name: 'SEQUENCE.CSV' }]), /Duplicate/);
});

test('system unzip validates every entry and returns the original bytes', async t => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'sequence-zip-'));
  t.after(() => fs.rmSync(tmp, { recursive: true, force: true }));
  const target = path.join(tmp, 'parts.zip');
  fs.writeFileSync(target, Buffer.from(await (await zip.build(sample)).arrayBuffer()));
  const check = spawnSync('unzip', ['-t', target]);
  if (check.error?.code === 'ENOENT') return t.skip('System unzip is unavailable.');
  assert.equal(check.status, 0, String(check.stdout) + String(check.stderr));
  const contents = spawnSync('unzip', ['-p', target]);
  assert.equal(contents.status, 0, String(contents.stderr));
  assert.deepEqual(contents.stdout, Buffer.concat(sample.map(p => p.data)));
});
