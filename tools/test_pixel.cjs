// Run with Playwright Chromium, or set PLAYWRIGHT_CHANNEL=chrome for local Chrome.
'use strict';
const assert = require('node:assert/strict');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { chromium } = require('playwright');

async function test(page) {
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('requestfailed', request => {
    if (request.failure()?.errorText !== 'net::ERR_ABORTED') errors.push(request.url());
  });
  await page.goto(pathToFileURL(path.resolve(__dirname, '..', 'pixel.html')).href);
  await page.waitForFunction(() => window.__px?.state().song);
  const ids = await page.evaluate(() => MV_SONGS.map(s => s.id));
  assert.equal(await page.locator('.record').count(), 9);
  assert.deepEqual(await page.locator('.card').evaluateAll(cards => cards.map(c => c.dataset.song)), ids);

  // Read the cue actually used by the renderer, after the player has changed
  // the audio source, advanced its own clock and applied the language filter.
  await page.evaluate(() => {
    const draw = MV_PIXEL_SCENES.draw;
    MV_PIXEL_SCENES.draw = (g, ...args) => {
      window.currentCue = [g.lyric, g.translation, g.shot.prop, g.t];
      return draw(g, ...args);
    };
  });
  for (const id of ids) {
    await page.locator(`[data-song="${id}"]`).click();
    await page.waitForFunction(key => __px.state().song === key && __px.state().playing &&
      document.querySelector('#audio').currentTime > 0, id);
    assert.equal(await page.locator('.card[aria-current=true]').getAttribute('data-song'), id);
    const expected = await page.evaluate(key => {
      __px.pause();
      const song = MV_STORY.__displaySong(MV_SONG_DATA[key]);
      const cue = song.lines.reduce((a, b) => a.text.length > b.text.length ? a : b);
      __px.seek(cue.t + cue.d / 2);
      return [cue.text, cue.translation || ''];
    }, id);
    await page.waitForFunction(([text, below]) => currentCue[0] === text && currentCue[1] === below, expected);
    assert.equal(await page.evaluate(() => __px.state().err), null, id);
    await page.keyboard.press('s');
  }

  // Repeated chorus, silence, and backwards seek in the Japanese jackpot take.
  await page.locator('[data-song=s104]').click();
  await page.waitForFunction(() => __px.state().song === 's104' && __px.state().playing);
  await page.evaluate(() => __px.pause());
  for (const [time, singing] of [[53.6, true], [57, false], [66.6, true], [107.6, true], [57, false]]) {
    await page.evaluate(t => __px.seek(t), time);
    await page.waitForFunction(t => Math.abs(currentCue[3] - t) < .01, time);
    const [lyric, translation, prop] = await page.evaluate(() => currentCue);
    assert.equal(prop, 'photo');
    assert.equal(Boolean(lyric), singing);
    assert.equal(Boolean(translation), singing);
  }
  await page.locator('#bList').click();
  assert.equal(await page.evaluate(() => document.activeElement.dataset.song), 's104');
  await page.keyboard.press('Escape');
  await page.waitForFunction(() => !document.querySelector('#bottom').inert);

  for (const [width, height] of [[320, 568], [390, 844], [568, 320], [844, 390], [1024, 768], [1280, 720]]) {
    await page.setViewportSize({width, height});
    await page.waitForFunction(() => document.querySelector('#screen').clientWidth === innerWidth &&
      document.querySelector('#screen').clientHeight === innerHeight);
    const problems = await page.evaluate(() => {
      const found = [];
      const controls = [...document.querySelectorAll('#row .b, #row input, #time')];
      if (document.querySelector('#start').scrollWidth > innerWidth) found.push('library overflow');
      for (const [i, el] of controls.entries()) {
        const a = el.getBoundingClientRect();
        if (!a.width) continue;
        if (a.left < 0 || a.right > innerWidth || a.bottom > innerHeight) found.push(el.id || el.className);
        for (const other of controls.slice(i + 1)) {
          const b = other.getBoundingClientRect();
          if (b.width && b.right > a.left && b.left < a.right && b.bottom > a.top && b.top < a.bottom)
            found.push([el.id || el.className, other.id || other.className]);
        }
      }
      return found;
    });
    assert.deepEqual(problems, [], `${width}×${height} ${JSON.stringify(problems)}`);
  }
  assert.deepEqual(errors, []);
  console.log(`Pixel player passed: ${ids.length} versions, bilingual seeking, gaps and six viewport sizes.`);
}

(async () => {
  const browser = await chromium.launch({ channel: process.env.PLAYWRIGHT_CHANNEL, args: ['--mute-audio'] });
  try {
    const page = await browser.newPage({ viewport: {width: 1024, height: 768}, hasTouch: true });
    await test(page);
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
