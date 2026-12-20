'use strict';
// Run with playwright-core on the Node module path and Chrome installed.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { chromium } = require('playwright-core');
const Runs = require('../src/runs.js');
const { parts } = require('../samples/demo.json');
const root = path.resolve(__dirname, '..');

// The offline app writes uncompressed ZIP32 files with known local entry sizes.
// Read in memory without extracting downloaded paths to the filesystem.
function verifyArchive(bytes, report) {
  const files = new Map();
  let pos = 0;
  while (bytes.readUInt32LE(pos) === 0x04034b50) {
    assert.equal(bytes.readUInt16LE(pos + 8), 0);
    const size = bytes.readUInt32LE(pos + 18);
    const namesize = bytes.readUInt16LE(pos + 26);
    const start = pos + 30 + namesize + bytes.readUInt16LE(pos + 28);
    const name = bytes.toString('utf8', pos + 30, pos + 30 + namesize);
    assert.ok(!files.has(name), 'Duplicate archive entry ' + name);
    files.set(name, bytes.subarray(start, start + size));
    pos = start + size;
  }
  assert.equal(bytes.readUInt32LE(pos), 0x02014b50);
  assert.equal(bytes.readUInt16LE(bytes.length - 12), 107);
  assert.equal(files.size, 107);
  const plan = JSON.parse(files.get('plan.json'));
  assert.equal(files.get('sequence.csv').toString(), Runs.toCSV(plan));
  for (const job of plan.parts) {
    assert.equal(job.outputFile, String(job.sequence).padStart(3, '0') + '_' + job.id + '.step');
    const source = fs.readFileSync(path.join(root, 'samples/step', job.id + '.step'));
    assert.ok(source.equals(files.get(job.outputFile)), job.outputFile);
    delete job.outputFile;
  }
  assert.deepEqual(plan, report);
}

async function main() {
  const browser = await chromium.launch({ channel: 'chrome', headless: true });
  try {
    const page = await browser.newPage({
      viewport: { width: 1440, height: 910 }, acceptDownloads: true, reducedMotion: 'no-preference'
    });
    page.setDefaultTimeout(8000);
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    page.on('request', req => { if (/^https?:/.test(req.url())) errors.push('Unexpected network request'); });
    const el = id => page.locator('#' + id);
    const click = id => el(id).click();
    const text = id => el(id).innerText();
    const totals = () => page.locator('#runSummary strong').allTextContents();
    const enabled = async id => assert.equal(await el(id).getAttribute('aria-pressed'), 'true');
    const download = async (id, name) => {
      const pending = page.waitForEvent('download', { timeout: 20000 });
      await click(id);
      const file = await pending;
      assert.equal(file.suggestedFilename(), name);
      return fs.readFileSync(await file.path());
    };
    const mainState = () => page.evaluate(() => ({
      phase: document.querySelector('#grid').dataset.phase,
      order: [...document.querySelectorAll('#grid .tile')].map(tile => tile.title),
      position: document.querySelector('#position').innerText,
      details: document.querySelector('#partInfo').innerText
    }));
    const waitRound = round =>
      page.locator('#runRows button[data-round="' + round + '"][aria-pressed=true]').waitFor();
    const roundIds = () => page.locator('#runGrid canvas').evaluateAll(list => list.map(c => c.title.split(' · ')[0]));
    const boundary = async (index, ids, minutes) => {
      assert.ok((await text('runBoundary')).includes('Batch ' + index + ' → ' + (index + 1)));
      assert.deepEqual(await page.locator('#runBoundary .partEdge small').allTextContents(), ids);
      assert.ok((await page.locator('#runBoundary .edgeTotal').innerText()).startsWith(minutes + ' min'));
    };
    await page.goto(pathToFileURL(path.join(root, 'planner.html')).href);
    await page.locator('#grid .tile:nth-child(8)').click();
    const original = await mainState();
    assert.equal(original.phase, 'original');
    assert.equal(original.order.length, 35);
    const expected = Runs.plan(parts, {}, 6, 3);
    await click('planRuns');
    await enabled('runFirst');
    assert.equal(await el('roundCount').inputValue(), '6');
    assert.equal(await el('batchCount').inputValue(), '3');
    assert.match(await text('runScope'), /35 parts × 3 batches = 105 jobs/);
    assert.deepEqual(await totals(), ['173.05 min', '69.14 min', '65.44 min']);
    assert.deepEqual(await page.locator('#runSummary .metricCost').allTextContents(), ['$259.58', '$103.70', '$98.16']);
    const times = ['56.96', '23.92', '23.13', '22.73', '22.45', '21.81', '21.81'];
    assert.deepEqual(await page.locator('#runRows button span:nth-child(3)').allTextContents(), times);
    for (const snapshot of expected.trace) {
      await waitRound(snapshot.round);
      if (snapshot.round === 1) {
        await click('replayRuns');
        assert.match(await text('replayRuns'), /Resume/);
      }
      assert.deepEqual(await roundIds(), snapshot.order.map(p => p.id));
      assert.ok((await text('runReadout')).includes(times[snapshot.round] + ' min'));
      if (snapshot.round === 1) await click('replayRuns');
    }
    assert.match(await text('replayRuns'), /Replay/);
    assert.match(await text('runReadout'), /No further gain/);
    await click('replayRuns');
    await waitRound(0);
    await page.locator('#runRows [data-round="3"]').click();
    await waitRound(3);
    assert.match(await text('runReadout'), /22\.73/);
    await page.locator('#runRows [data-round="6"]').click();
    await click('goRuns');
    await enabled('runSecond');
    const blocks = page.locator('#runStrips button');
    const cumulative = () => blocks.locator('span:last-child').evaluateAll(
      spans => spans.map(span => span.firstChild.textContent)
    );
    assert.equal(await blocks.count(), 3);
    assert.deepEqual(await blocks.locator('span:first-child small').allTextContents(), ['Forward','Reverse','Forward']);
    assert.deepEqual(await cumulative(), ['21.81 min', '43.63 min', '65.44 min']);
    await boundary(1, ['P-019','P-019'], '0.00');
    await blocks.nth(2).click();
    await boundary(2, ['P-005','P-005'], '0.00');
    await click('repeatBatches');
    await enabled('repeatBatches');
    assert.deepEqual(await blocks.locator('span:first-child small').allTextContents(), ['Forward','Forward','Forward']);
    assert.deepEqual(await cumulative(), ['21.81 min', '45.47 min', '69.14 min']);
    await boundary(2, ['P-019','P-005'], '1.85');
    assert.match(await text('runConclusion'), /69\.14 min/);
    assert.equal(await el('runExports').isVisible(), false);
    await blocks.nth(1).click();
    await boundary(1, ['P-019','P-005'], '1.85');
    await click('connectBatches');
    await enabled('connectBatches');
    assert.match(await text('runConclusion'), /65\.44 min[\s\S]*3\.70 min/);
    assert.equal(await el('runExports').isVisible(), true);

    const report = JSON.parse(await download('runsJson', 'connected-plan.json'));
    assert.equal(report.parts.length, 105);
    assert.equal(new Set(report.parts.map(p => p.occurrence)).size, 105);
    assert.deepEqual(report.parts.filter(p => p.boundary).map(p => p.sequence), [36,71]);
    assert.deepEqual(report.best, expected.report.best);
    assert.deepEqual(report.parts, expected.report.parts);
    const csv = await download('runsCsv', 'connected-sequence.csv');
    assert.equal(csv.toString(), expected.csv);
    verifyArchive(await download('runsZip', 'connected-models.zip'), report);

    await el('batchCount').selectOption('1');
    assert.equal(await blocks.count(), 1);
    assert.deepEqual(await totals(), ['56.96 min', '21.81 min', '21.81 min']);
    assert.match(await text('runBoundary'), /no joins/);
    await el('roundCount').selectOption('1');
    assert.deepEqual(await totals(), ['56.96 min', '23.92 min', '23.92 min']);
    const single = JSON.parse(await download('runsJson', 'connected-plan.json'));
    assert.equal(single.parts.length, 35);
    assert.equal(single.best.boundaryMinutes, 0);
    assert.equal(single.trace.length, 2);
    await page.keyboard.press('Escape');
    await page.locator('#runGrid canvas').first().waitFor({ state: 'detached' });
    assert.deepEqual(await mainState(), original);

    // Reopen with different machine costs. A reduced-motion session should
    // immediately show its final round, with no leftover playback timer.
    await page.emulateMedia({ reducedMotion: 'reduce' });
    await click('settings');
    await page.locator('[name="rate"]').fill('60');
    await page.locator('[name="geometry"]').fill('3');
    await page.locator('#costForm button[type=submit]').click();
    await click('optimized');
    const optimized = await mainState();
    assert.equal(optimized.phase, 'optimized');
    await click('planRuns');
    await enabled('runFirst');
    await waitRound(1);
    await el('batchCount').selectOption('3');
    await el('roundCount').selectOption('6');
    await waitRound(6);
    assert.deepEqual(await totals(), ['86.53 min', '34.57 min', '32.72 min']);
    assert.deepEqual(await page.locator('#runSummary .metricCost').allTextContents(), ['$86.53','$34.57','$32.72']);
    await click('runSecond');
    await click('repeatBatches');
    await boundary(1, ['P-019','P-005'], '0.92');
    await page.locator('#runDialog button.close').click();
    assert.deepEqual(await mainState(), optimized);
    await click('exportButton');
    const one = JSON.parse(await download('exportJson', 'optimized-plan.json'));
    assert.equal(one.parts.length, 35);
    assert.deepEqual(one.parts.map(p => p.id), expected.trace[5].order.map(p => p.id));
    assert.deepEqual(errors, []);
    console.log('Browser verified search playback, batch joins, rate changes and 105 numbered STEP copies.');
  } finally {
    // Closing the browser context removes all Playwright-managed downloads.
    await browser.close();
  }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
