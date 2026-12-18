// Run with Playwright Chromium, or set PLAYWRIGHT_CHANNEL=chrome for local Chrome.
'use strict';
const assert = require('node:assert/strict');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { chromium } = require('playwright');

// Sample the end of each cue, when even long animated lines should be complete
// and a transition to the next section must not have replaced the lyric.
function checkFrames(id) {
  const song = MV_STORY.__displaySong(MV_SONG_DATA[id]);
  const { head } = __pv.info();
  const ctx = document.getElementById('pv').getContext('2d');
  const draw = ctx.fillText;
  const norm = text => MV_STORY.__text(text).replace(/\s/g, '');
  let text, candy;
  ctx.fillText = function (value, ...args) {
    text += value;
    // Candy letters have a second, solid-colour shadow. Read each glyph once.
    if (this.fillStyle instanceof CanvasGradient) candy += value;
    return draw.call(this, value, ...args);
  };
  try {
    for (const [i, line] of song.lines.entries()) {
      text = candy = '';
      __pv.frame(head + line.t + line.d - .025, 1 / 30);
      const section = 'SEC.' + String(line.sec + 1).padStart(2, '0');
      if (!text.includes(section)) throw Error(id + ' early scene cut at cue ' + (i + 1));
      for (const part of [line.text, line.translation].filter(Boolean)) {
        if (!norm(text).includes(norm(part)) && !norm(candy).includes(norm(part)))
          throw Error(id + ' incomplete cue ' + (i + 1) + ' ' + part);
      }
    }
  } finally {
    ctx.fillText = draw;
  }
  return song.lines.length;
}

function checkControls() {
  const bad = [];
  const controls = [...document.querySelectorAll('#row .b, #row input, #row output, #time, #ttl, #cast')];
  const bar = document.querySelector('#bar').getBoundingClientRect();
  const name = el => el.id || el.tagName;
  for (const [i, el] of controls.entries()) {
    const a = el.getBoundingClientRect();
    if (!a.width) continue;
    if (a.left < bar.left || a.right > bar.right || a.bottom > innerHeight) bad.push(name(el));
    for (const other of controls.slice(i + 1)) {
      const b = other.getBoundingClientRect();
      if (b.width && b.right > a.left && b.left < a.right && b.bottom > a.top && b.top < a.bottom)
        bad.push([name(el), name(other)]);
    }
  }
  const list = document.querySelector('#start');
  if (list.scrollWidth > list.clientWidth) bad.push('library overflow');
  return bad;
}

async function test(page) {
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.goto(pathToFileURL(path.resolve(__dirname, '..', 'index.html')).href + '?song=s102#library');
  await page.waitForFunction(() => window.__pv?.ready());
  const ids = await page.evaluate(() => MV_SONGS.map(s => s.id));
  assert.equal(await page.locator('.track-cover').count(), 9);
  assert(await page.locator('.feature-art').evaluate(img => img.naturalWidth > 0));

  let count = 0;
  const versions = page.locator('.track-versions button');
  for (const [index, id] of ids.entries()) {
    await versions.nth(index).click();
    await page.waitForFunction(key => __pv.info().id === key && document.documentElement.classList.contains('playing'), id);
    await page.keyboard.press('s');
    assert(await versions.nth(index).evaluate(button => button === document.activeElement));
    count += await page.evaluate(checkFrames, id);
  }

  await page.locator('[data-lang="ja"]').click();
  assert.equal(await page.locator('.track-versions button:visible').count(), 9);
  await page.locator('#featurePlay').click();
  await page.waitForFunction(() => __pv.info().id === 's104');
  await page.locator('#play').click();
  assert.equal(await page.locator('#play').getAttribute('aria-label'), '播放');
  for (const [width, height] of [[320,568],[390,844],[480,270],[568,320],[667,375],[844,390],[1024,768],[1280,720]]) {
    await page.setViewportSize({width, height});
    await page.waitForFunction(() => document.querySelector('#pv').clientWidth === innerWidth &&
      document.querySelector('#pv').clientHeight === innerHeight);
    assert.deepEqual(await page.evaluate(checkControls), [], width + '×' + height);
    if (width === 320) {
      // The PV clock includes a title before the audio starts.
      const { head, length } = await page.evaluate(() => __pv.info());
      const bar = await page.locator('#scrub').boundingBox();
      for (const t of [54, 57, 67, 108, 57]) {
        await page.mouse.click(bar.x + bar.width * (head + t) / length, bar.y + 6);
        const expected = t === 57 ? '' : '兩家的父母也齊聚一堂';
        await page.waitForFunction(zh => document.querySelector('#translation').textContent === zh, expected);
        assert.equal(await page.locator('#lyric').textContent(), expected ? 'りょうけのおやもあつまる' : '');
      }
    }
  }
  await page.locator('#bList').click();
  assert.equal(await page.evaluate(() => document.activeElement.id), 'featurePlay');
  assert.deepEqual(errors, []);
  console.log('PV passed: ' + ids.length + ' versions, ' + count + ' cues, featured track, gaps, focus and controls.');
}

(async () => {
  const browser = await chromium.launch({channel: process.env.PLAYWRIGHT_CHANNEL, args: ['--mute-audio']});
  try {
    const page = await browser.newPage({viewport:{width:1280, height:720}, hasTouch:true, reducedMotion:'reduce'});
    await test(page);
  } finally {
    await browser.close();
  }
})().catch(e => { console.error(e); process.exitCode = 1; });
