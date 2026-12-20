'use strict';
// NODE_PATH="$PWD/build/node_modules" node tests/families-browser.cjs
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { chromium } = require('playwright-core');
const FamilyRefine = require('../src/family-refine.js');
const Report = require('../src/report.js');
const { parts } = require('../samples/eighty/demo.json');
const { groups, groupSource } = FamilyRefine.demoGroups(parts);
const plan = FamilyRefine.plan(parts, {}, groups);
const n = 80, size = n/5;
const ids = order => order.map(part => part.id);

async function main() {
  assert.equal(parts.length, n);
  const browser = await chromium.launch({channel:'chrome', headless:true});
  try {
    const page = await browser.newPage({
      viewport:{width:1440, height:900}, acceptDownloads:true, reducedMotion:'no-preference'
    });
    const errors = [];
    page.setDefaultTimeout(15000);
    page.on('pageerror', error => errors.push(error.message));
    page.on('request', request => {if (/^https?:/.test(request.url())) errors.push(request.url())});
    const $$ = selector => page.locator(selector);
    const route = selector => $$(selector + ' .part').evaluateAll(nodes => nodes.map(n => n.dataset.id));
    const settled = i => $$('#board[data-stage="' + i + '"][aria-busy=false]').waitFor();
    const labels = ['Drawer pulls','Cup lids','Phone stands','Desk trays','Bottles'];
    // A common silver shader has a slight blue bias. Family tints cause a
    // much stronger RGB channel spread on at least one pixel in every model.
    const colored = () => $$('#board canvas').evaluateAll(canvases => canvases.filter(c => {
      const pixels = c.getContext('2d').getImageData(0,0,c.width,c.height).data;
      for (let i=0; i<pixels.length; i+=4) {
        if (Math.abs(pixels[i]-pixels[i+2]) > 28) return true;
      }
      return false;
    }).length);
    const url = pathToFileURL(path.resolve(__dirname,'../demo.html')).href;
    await page.goto(url);
    await settled(0);
    assert.equal(await $$('#board .lane').count(), 5);
    assert.equal(await $$('#board canvas').count(), n);
    assert.deepEqual(await route('#board'), ids(parts));
    assert.equal(await colored(), 0);
    assert.deepEqual(await $$('.stage strong').evaluateAll(nodes => nodes.map(n => parseFloat(n.textContent))),
      [parts,plan.grouped,plan.order].map(order => +Report.summarize(order,{}).minutes.toFixed(2)));
    assert.match(await $$('#source').innerText(), groupSource === 'geometry' ? /geometry/ : /labels/);
    await $$('#guide').click();
    assert.match(await $$('#worked').innerText(), new RegExp((n - 1) + ' transitions'));
    await page.keyboard.press('Escape');
    await $$('#board .part').first().click();
    assert.match(await $$('#partStats').innerText(), /First job/);
    assert.equal(await $$('#comparisons .lane').count(), 1);
    await $$('#detail [data-close]').click();

    await $$('#next').click();
    assert.equal(await $$('#board').getAttribute('aria-busy'), 'true');
    assert.equal(await colored(), 0, 'No tint while clustering');
    await settled(1);
    assert.equal(await colored(), n);
    assert.deepEqual(await route('#board'), ids(plan.grouped));
    assert.deepEqual(await $$('#board .badge span').allTextContents(), labels);
    assert.deepEqual(await $$('#board .badge small').allTextContents(),
      plan.rows.map(row => row.before.toFixed(2)+' min'));
    assert.equal(await $$('#changes').innerText(), '4 family changes');
    const lanes = $$('#board .lane');
    for (const [i, row] of plan.rows.entries()) {
      assert.equal(await lanes.nth(i).locator('.part').count(), size);
      assert.deepEqual(ids(row.input), ids(parts.filter(part => part.label === row.input[0].label)));
    }
    await $$('#next').click();
    const moves = await $$('#board .part').evaluateAll(nodes =>
      nodes.flatMap(node => node.getAnimations().map(animation =>
        new DOMMatrix(animation.effect.getKeyframes()[0].transform).m42)));
    assert.ok(moves.length > 0);
    assert.ok(moves.every(y => y === 0), 'Every move stays in the same family row');
    await settled(2);
    assert.deepEqual(await route('#board'), ids(plan.order));
    assert.equal(await colored(), n);
    assert.deepEqual(await $$('#board .badge small').allTextContents(),
      plan.rows.map(row => row.before.toFixed(2) + ' → ' + row.after.toFixed(2) + ' min'));
    assert.ok((await $$('#saving').innerText()).includes(
      (Report.summarize(parts,{}).minutes - plan.after).toFixed(2) + ' min saved'));
    for (const [i, row] of plan.rows.entries()) {
      await lanes.nth(i).locator('.badge').click();
      assert.equal(await $$('#detailTitle').innerText(), labels[i]);
      assert.deepEqual(await route('#comparisons'), ids([...row.input,...row.order]));
      assert.ok((await $$('#modelName').innerText()).includes(row.order[0].id));
      assert.ok((await $$('#partStats').innerText()).includes(
        i ? plan.order[i*size-1].id : 'First job'));
      await $$('#comparisons .part').nth(1).click();
      assert.ok((await $$('#modelName').innerText()).includes(row.input[1].id));
      await page.keyboard.press('Escape');
    }
    const [download] = await Promise.all([page.waitForEvent('download'), $$('#export').click()]);
    assert.equal(download.suggestedFilename(), 'refined-sequence.csv');
    assert.equal(fs.readFileSync(await download.path(),'utf8'), Report.toCSV(Report.create(parts,plan.order,{})));

    await page.emulateMedia({reducedMotion:'reduce'});
    await $$('#next').click();
    await settled(2);
    assert.deepEqual(await route('#board'), ids(plan.order));
    await $$('#reset').click();
    await settled(0);
    assert.deepEqual(await route('#board'), ids(parts));
    assert.equal(await colored(), 0);
    await page.setViewportSize({width:375,height:812});
    await $$('.stage').nth(2).click();
    await settled(2);
    assert.deepEqual(await route('#board'), ids(plan.order));
    assert.ok(await page.evaluate(() => document.body.scrollWidth <= innerWidth));
    assert.deepEqual(errors, []);
    console.log('Verified both rounds, five family comparisons, row-only animation and ' + n + ' CSV jobs.');
  } finally {
    await browser.close();
  }
}

main().catch(error => {console.error(error); process.exitCode=1});
