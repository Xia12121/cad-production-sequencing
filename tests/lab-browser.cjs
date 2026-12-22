// Install playwright and run npx playwright install chromium, or install playwright-core
// and set CHROME_PATH to the full path of your Chrome or Chromium executable.
// Run from the repository root with node --test tests/lab-browser.cjs.
'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium} = require('playwright-core');
const root = path.join(__dirname, '..');
const filmTitle = 'Agent-Based Production Planning for Customized CAD Assemblies';

test('Interactive factory works offline on desktop, tablet and phone', async () => {
  const browser = await chromium.launch({
    executablePath: process.env.CHROME_PATH || undefined,
    args: ['--enable-unsafe-swiftshader']
  });
  try {
    const page = await browser.newPage({
      viewport: {width: 1390, height: 960}, offline: true, acceptDownloads: true
    });
    page.setDefaultTimeout(5000);
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
    page.on('request', r => { if (/^https?:/.test(r.url())) errors.push(r.url()); });
    const action = key => page.locator('[data-action="' + key + '"]');
    const click = key => action(key).first().click();
    const text = selector => page.locator(selector).innerText();
    const slide = (id, value) => page.locator('#' + id).fill(String(value));
    async function checkWidth(width) {
      await page.setViewportSize({width, height: 850});
      // The Gantt chart has its own scroll container. The page itself must fit.
      const overflow = await page.evaluate(() => {
        const items = ['html', '.cad', '.detail', '#strategy', '#modal[open]'];
        return [...document.querySelectorAll(items.join(','))]
          .filter(e => e.scrollWidth > e.clientWidth + 2)
          .map(e => [e.id || e.className || e.tagName, e.scrollWidth, e.clientWidth]);
      });
      assert.deepEqual(overflow, [], 'Horizontal overflow at ' + width + 'px: ' + JSON.stringify(overflow));
    }
    async function checkExport(mode) {
      const [download] = await Promise.all([page.waitForEvent('download'), click('csv')]);
      assert.ok(download.suggestedFilename().endsWith(mode + '.csv'));
      const actual = await fs.readFile(await download.path(), 'utf8');
      const expected = await fs.readFile(path.join(root, 'demo-data/cad100', mode + '.csv'), 'utf8');
      assert.equal(actual, expected);
      await download.delete();
    }

    await page.goto(pathToFileURL(path.join(root, 'index.html')).href);
    await page.locator('#order').waitFor();
    assert.equal(await page.locator('#order option').count(), 100);
    assert.equal(await page.locator('.job').count(), 289);
    assert.equal(await text('.bigtime'), '13:47');
    assert.equal(await page.locator('#order').inputValue(), 'O001');
    assert.match(await text('#detail'), /B002/);
    await click('whole');
    assert.equal(await action('whole').getAttribute('aria-pressed'), 'true');
    await click('exploded');
    await click('pick-Lid');
    assert.match(await text('#detail .insight'), /B004/);
    await click('order-O003');
    assert.equal(await page.locator('#order').inputValue(), 'O003');
    assert.equal(await action('pick-Sleeve').count(), 1);
    await checkExport('batched');
    await click('individual');
    assert.equal(await text('.bigtime'), '17:43');
    assert.equal(await page.locator('.job').count(), 632);
    assert.ok(await page.locator('#cap').isDisabled());
    await checkExport('individual');
    await click('batched');
    await slide('cap', 2);
    assert.equal(await text('.bigtime'), '15:51');
    assert.match(await text('.stats'), /08:11/);
    await click('settings');
    await slide('bodyTime', 3);
    await click('apply');
    assert.notEqual(await text('.bigtime'), '15:51');
    await click('reset');
    assert.equal(await text('.bigtime'), '13:47');

    // Repeat the setup-time sensitivity check from the case study.
    await click('settings');
    await slide('setupScale', 0.5);
    await click('apply');
    assert.equal(await text('.bigtime'), '12:35');
    await click('individual');
    assert.equal(await text('.bigtime'), '14:33');
    await click('reset');
    assert.equal(await text('.bigtime'), '13:47');

    await click('guide');
    assert.match(await text('#modal'), /agent inferred five component families/);
    await click('example');
    assert.match(await text('#modal'), /0\.5 mm/);
    await click('seal-O015');
    assert.equal(await page.locator('#order').inputValue(), 'O015');
    assert.match(await text('#detail .insight'), /B042/);
    await page.selectOption('#order', 'O018');
    await click('trace');
    await slide('scrub', 81);
    assert.equal(await text('#liveStatus'), 'Waiting for assembly');
    await slide('scrub', 85);
    assert.equal(await text('#liveStatus'), 'Complete');
    await click('all');
    await click('play');
    await page.waitForFunction(() => Number(document.querySelector('#scrub').value) > 0);
    await click('play');
    await slide('scrub', 347);
    assert.equal(await text('#done'), '100 / 100 done');
    await click('film');
    assert.equal(await text('#modal h2'), filmTitle);
    assert.match(await text('#modal'), /3:14 · English narration and captions/);
    assert.equal(await page.locator('#saveFilm').getAttribute('href'), 'media/100-bottles-en.mp4');
    await page.waitForFunction(() => document.querySelector('video')?.readyState >= 2);
    await checkWidth(360);
    await click('close');

    for (const width of [1024, 820, 390, 360]) await checkWidth(width);
    await click('language');
    assert.equal(await page.locator('html').getAttribute('lang'), 'zh-CN');
    assert.match(await text('#detail'), /订单/);
    await click('film');
    assert.equal(await text('#modal h2'), '基于智能体的定制 CAD 装配体生产规划');
    assert.match(await text('#modal'), /3 分 14 秒 · 英文旁白与字幕/);
    await checkWidth(390);
    await click('close');
    await click('guide');
    await checkWidth(390);
    await click('lesson');
    assert.equal(await page.locator('#order').inputValue(), 'O001');
    await slide('scrub', 11);
    assert.match(await text('#liveStatus'), /3\/4/);
    await click('language');
    assert.equal(await page.locator('html').getAttribute('lang'), 'en');
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
  }
});

test('Compact package missing the optional movie keeps the schedule available', async () => {
  const dir=await fs.mkdtemp(path.join(os.tmpdir(),'bottles-offline-'));
  const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||undefined,
    args:['--enable-unsafe-swiftshader']});
  try {
    const page=await browser.newPage({offline:true});
    page.setDefaultTimeout(5000);
    const errors=[];
    page.on('pageerror',e=>errors.push(e.message));
    const file=path.join(dir,'index.html');
    await fs.copyFile(path.join(root,'index.html'),file);
    await page.goto(pathToFileURL(file).href+'?order=009');
    assert.equal(await page.locator('#order').inputValue(),'O009');
    await page.locator('[data-action=film]').click();
    assert.match(await page.locator('#filmUnavailable').innerText(), /Open index.html in the full offline package/);
    assert.equal(await page.locator('#modal a').count(),0);
    await page.keyboard.press('Escape');
    assert.equal(await page.locator('.bigtime').innerText(),'13:47');
    assert.deepEqual(errors,[]);
  } finally {
    await browser.close();
    await fs.rm(dir,{recursive:true,force:true});
  }
});

test('Film starts with sound, supports muting and seeking, and preserves machine times', async () => {
  const browser = await chromium.launch({
    executablePath: process.env.CHROME_PATH || undefined,
    args: ['--enable-unsafe-swiftshader']
  });
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(8000);
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    const film = await fs.readFile(path.join(root, 'media/100-bottles-en.mp4'));
    await page.route('**/*', route => {
      const pathname = new URL(route.request().url()).pathname;
      if (pathname === '/') return route.fulfill({path: path.join(root, 'index.html')});
      // Seeking requires the byte ranges supported by GitHub Pages.
      if (pathname === '/media/100-bottles-en.mp4') {
        const [a,b] = (route.request().headers().range || 'bytes=0-').slice(6).split('-');
        const start=Number(a), end=Math.min(start + 1024*1024 - 1, b ? Number(b) : film.length - 1);
        return route.fulfill({status:206, contentType:'video/mp4',
          headers:{'Accept-Ranges':'bytes', 'Content-Range':'bytes '+start+'-'+end+'/'+film.length},
          body:film.subarray(start, end+1)});
      }
      if (pathname === '/media/bottles-cover.jpg') {
        return route.fulfill({path: path.join(root, pathname)});
      }
      return route.abort();
    });
    const video = page.locator('video');
    const sound = page.locator('#sound');
    const start = page.locator('#startFilm');
    const watch = page.locator('[data-action=film]');
    const playingWithSound = () => page.waitForFunction(() => {
      const v = document.querySelector('video');
      return v?.readyState >= 2 && !v.paused && !v.muted && v.volume > 0 && v.currentTime > 0;
    });
    await page.goto('https://simulator.test/?film=1');
    assert.equal(await start.innerText(), 'Play with sound');
    assert.ok(await video.evaluate(v => v.paused && v.playsInline));
    await start.click();
    await playingWithSound();
    assert.equal(await sound.getAttribute('aria-label'), 'Mute');
    await sound.click();
    await page.getByRole('button', {name:'Unmute', exact:true}).waitFor();
    assert.ok(await video.evaluate(v => v.muted && !v.paused));
    assert.equal(await page.locator('#modal h2').innerText(), filmTitle);
    for (const selector of ['#modal h2', '#runtime', '#chapter']) {
      assert.match(await page.locator(selector).evaluate(el => getComputedStyle(el).fontFamily), /^Arial/);
    }
    const duration = await page.locator('video').evaluate(v => v.duration);
    assert.equal(Number(await page.locator('#seek').getAttribute('max')), duration);
    assert.ok(Math.abs(duration - 194) < 0.2);
    assert.equal(await page.locator('#chapter option').count(), 11);
    await page.locator('#videoToggle').click();
    assert.ok(await video.evaluate(v => v.paused));
    for (const [index, seconds] of [[3, 42], [8, 131], [10, 173]]) {
      await page.selectOption('#chapter', String(index));
      await page.waitForFunction(t => Math.abs(document.querySelector('video').currentTime - t) < .01, seconds);
    }
    await page.locator('#seek').fill('106.3');
    await page.waitForFunction(() => document.querySelector('#chapter').value === '6');
    assert.match(await page.locator('#chapter option:checked').textContent(), /Forming production batches/);
    assert.ok(await video.evaluate(v => v.muted));
    await sound.click();
    await page.locator('#videoToggle').click();
    await playingWithSound();
    const firstFilm = await video.elementHandle();
    await page.keyboard.press('Escape');
    await video.waitFor({state:'detached'});
    assert.ok(await firstFilm.evaluate(v => v.paused));

    // Simulate a browser that declines the first play request.
    await page.evaluate(() => {
      const play = HTMLMediaElement.prototype.play;
      HTMLMediaElement.prototype.play = function () {
        HTMLMediaElement.prototype.play = play;
        return Promise.reject(new DOMException('Blocked', 'NotAllowedError'));
      };
    });
    await watch.click();
    await start.waitFor();
    assert.ok(await video.evaluate(v => v.paused && !v.muted));
    await start.click();
    await playingWithSound();
    await page.keyboard.press('Escape');
    await video.waitFor({state:'detached'});

    await page.setViewportSize({width:360,height:820});
    await page.locator('[data-action=language]').click();
    await watch.click();
    await playingWithSound();
    assert.ok(await start.isHidden());
    assert.equal(await sound.getAttribute('aria-label'), '静音');
    await sound.click();
    await page.getByRole('button', {name:'取消静音', exact:true}).waitFor();
    assert.ok(await video.evaluate(v => v.muted));
    await sound.click();
    await playingWithSound();
    assert.ok(await page.locator('.filmbar').evaluate(el => el.scrollWidth <= el.clientWidth));
    assert.ok(await page.locator('#seek').evaluate(el => el.clientWidth > 50));
    await page.keyboard.press('Escape');
    await video.waitFor({state:'detached'});
    assert.equal(await page.locator('.bigtime').innerText(), '13:47');
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
  }
});
