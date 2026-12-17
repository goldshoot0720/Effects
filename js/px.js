/* =====================================================================
   鋒兄宇宙 · PIXEL MV
   90 年代 PC-98 / 賽璐璐風格的音樂錄影帶引擎。

   角色、場景和字幕都畫進低解析度緩衝區，再以整數倍、不平滑地放大。
   js/pixel-scenes.js 用各語言版的實際歌詞時間切換分鏡。
   ===================================================================== */
(function () {
'use strict';

/* ------------------------------ utils ------------------------------ */
const CAT = window.MV_SONGS || [];
const VERSION = '2.9.0';
const clamp = (v, a, b) => v < a ? a : v > b ? b : v;
const $ = s => document.querySelector(s);
const fmt = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
const store = {
  get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
  set(k, v) { try { localStorage.setItem(k, v); } catch (e) { } }
};
function b64u8(s) {
  const bin = atob(s), u = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i);
  return u;
}

/* ============================== buffer ============================= */
const cvs = $('#screen'), ctx = cvs.getContext('2d', { alpha: false });
const buf = document.createElement('canvas');
const b = buf.getContext('2d', { alpha: false });
const castBuf = document.createElement('canvas');
const castCtx = window.MV_STORY.__cleanCanvas(castBuf.getContext('2d'));
let W = 0, H = 0, BW = 0, BH = 0, SC = 1, port = false;
let castStep = 1, castScale = 1;
let QUAL = clamp(Math.round(parseFloat(store.get('px.qual')) || 1), 0, 2);
const QNAME = ['粗', '中', '細'];
const BASE = [160, 224, 292];
let INSET = { t: 0, r: 0, b: 0, l: 0 };
let coverDirty = true, coverTarget = 0, coverNow = 0;

function readInsets() {
  const probe = $('#safe');
  const cs = probe ? getComputedStyle(probe) : null;
  const cssW = parseFloat(cvs.style.width) || innerWidth || 1;
  const cssH = parseFloat(cvs.style.height) || innerHeight || 1;
  const n = v => { const x = parseFloat(v); return Number.isFinite(x) ? x : 0; };
  if (!cs || BH < 2) { INSET = { t: 0, r: 0, b: 0, l: 0 }; return; }
  INSET = {
    t: Math.round(n(cs.borderTopWidth) * BH / cssH),
    r: Math.round(n(cs.borderRightWidth) * BW / cssW),
    b: Math.round(n(cs.borderBottomWidth) * BH / cssH),
    l: Math.round(n(cs.borderLeftWidth) * BW / cssW)
  };
}

/* How many buffer pixels the HTML chrome (or the home indicator, once
   the chrome has faded) occupies. Subtitles sit above that. */
function chromeCoverTarget() {
  if (document.body.classList.contains('chrome-off')) return INSET.b;
  const bar = $('#bottom');
  const cssH = bar ? bar.getBoundingClientRect().height : 0;
  const cssView = parseFloat(cvs.style.height) || innerHeight || 1;
  return Math.max(INSET.b, Math.round(cssH * BH / Math.max(1, cssView)));
}
function chromeCover() {
  if (coverDirty) { coverDirty = false; coverTarget = chromeCoverTarget(); }
  // When controls reappear or the device rotates, clear them immediately.
  if (coverNow < coverTarget) coverNow = coverTarget;
  else coverNow += (coverTarget - coverNow) * .22;
  if (Math.abs(coverTarget - coverNow) < .6) coverNow = coverTarget;
  return coverNow;
}

function pinBox(el, x, y, w, h) {
  el.style.left = x + 'px';
  el.style.top = y + 'px';
  el.style.width = w + 'px';
  el.style.height = h + 'px';
  el.style.right = 'auto';
  el.style.bottom = 'auto';
}
function resize() {
  const vv = window.visualViewport;
  const vw = Math.max(2, vv ? vv.width : innerWidth);
  const vh = Math.max(2, vv ? vv.height : innerHeight);
  const ox = vv ? vv.offsetLeft : 0;
  const oy = vv ? vv.offsetTop : 0;
  const gap = Math.max(0, innerHeight - vh - oy);
  pinBox(cvs, ox, oy, vw, vh);
  const bottom = $('#bottom');
  if (bottom) {
    bottom.style.left = ox + 'px';
    bottom.style.width = vw + 'px';
    bottom.style.right = 'auto';
    bottom.style.bottom = gap + 'px';
  }
  const start = $('#start');
  if (start) pinBox(start, ox, oy, vw, vh);

  const dpr = Math.min(devicePixelRatio || 1, 2);
  W = Math.max(2, Math.floor(vw * dpr));
  H = Math.max(2, Math.floor(vh * dpr));
  cvs.width = W; cvs.height = H;
  const sc = Math.max(2, Math.round(Math.min(W, H) / BASE[QUAL]));
  const bw = Math.ceil(W / sc), bh = Math.ceil(H / sc);
  if (bw !== BW || bh !== BH || sc !== SC) {
    BW = bw; BH = bh; SC = sc; port = BW < BH * 1.15;
    buf.width = BW; buf.height = BH;
  }
  // Keep at least twice the backdrop's resolution for faces and clothing.
  castStep = Math.max(1, Math.min(Math.floor(SC / 2), Math.round(dpr)));
  castScale = SC / castStep;
  const cw = Math.ceil(W / castStep), ch = Math.ceil(H / castStep);
  if (castBuf.width !== cw || castBuf.height !== ch) {
    castBuf.width = cw;
    castBuf.height = ch;
    castCtx.imageSmoothingEnabled = false;
  }
  readInsets();
  lastCaption = null;
  coverDirty = true;
}
addEventListener('resize', resize);
if (window.visualViewport) {
  visualViewport.addEventListener('resize', resize);
  visualViewport.addEventListener('scroll', resize);
}

/* ------------------------------ brushes ---------------------------- */
function fill(x, y, w, h, col) {
  b.fillStyle = col; b.fillRect(Math.round(x), Math.round(y), Math.max(1, Math.round(w)), Math.max(1, Math.round(h)));
}
// Rasterize polygon spans at pixel centres so diagonals keep hard edges.
function polygon(points, color) {
  const top = Math.max(0, Math.ceil(Math.min(...points.map(p => p[1])) - .5));
  const bottom = Math.min(BH, Math.ceil(Math.max(...points.map(p => p[1])) - .5));
  b.fillStyle = color;
  const crossings = [];
  for (let y = top; y < bottom; y++) {
    crossings.length = 0;
    for (let i = 0, j = points.length - 1; i < points.length; j = i++) {
      const [ax, ay] = points[j], [bx, by] = points[i];
      if ((ay > y + .5) !== (by > y + .5))
        crossings.push(ax + (bx - ax) * (y + .5 - ay) / (by - ay));
    }
    crossings.sort((a, b) => a - b);
    for (let i = 0; i < crossings.length; i += 2) {
      const left = Math.ceil(crossings[i] - .5), right = Math.ceil(crossings[i + 1] - .5);
      b.fillRect(left, y, right - left, 1);
    }
  }
}
const FAM = '"Microsoft JhengHei UI","PingFang TC","Noto Sans TC","Hiragino Sans",monospace';
function setFont(px, w) {
  castCtx.font = (w || 700) + ' ' + Math.round(Math.max(5, px) * castScale) + 'px ' + FAM;
}
function text(str, x, y, px, col, align, w) {
  setFont(px, w);
  castCtx.textAlign = align || 'left';
  castCtx.textBaseline = 'top';
  castCtx.fillStyle = col;
  castCtx.fillText(str, Math.round(x * castScale), Math.round(y * castScale));
}
function measure(str, px, w) { setFont(px, w); return castCtx.measureText(str).width / castScale; }
function fitText(str, px, max, w) {
  while (px > 5 && measure(str, px, w) > max) px--;
  return px;
}
function castLabel(name, x, y, size, maxWidth) {
  const width = Math.min(maxWidth, measure(name, size, 800) + 5) * castScale;
  castCtx.fillStyle = '#211e30';
  castCtx.fillRect(Math.round(x * castScale - width / 2), Math.round(y * castScale),
                   Math.round(width), Math.round((size + 4) * castScale));
  castCtx.fillStyle = '#fff6e4';
  castCtx.textAlign = 'center';
  castCtx.textBaseline = 'top';
  castCtx.fillText(name, Math.round(x * castScale), Math.round((y + 1) * castScale),
                   Math.max(1, width - 2 * castScale));
}
// Both styles use the cast sheets. The indexed sprites also work without WebGL.
const POSE_MOVE = { raise: 'raise', point: 'point2', walk: 'walk', lie: 'lie' };
let CEL = store.get('px.characterArt') === 'pixel';
const sheets = new Map(), portraits = new Map();

function imageFor(cache, id, src) {
  if (!cache.has(id)) {
    const image = new Image();
    image.src = src;
    cache.set(id, image);
  }
  const image = cache.get(id);
  return image.complete && image.naturalWidth ? image : null;
}

function drawSprite(id, move, beat, dancer, t, x, y, height, flip) {
  const art = window.MV_PIXEL_CAST;
  const sheet = imageFor(sheets, id, 'art/pixel/' + id + '.webp');
  if (!sheet) return;
  if (move === 'routine') {
    const bar = Math.floor(beat / 8), routine = window.MV_PUPPET.ROUTINE;
    const step = routine[(bar % routine.length + routine.length) % routine.length];
    move = step.move;
    beat = Math.max(0, beat - bar * 8 - (step.canon || 0) * dancer);
    if (step.mirror && dancer % 2) flip = !flip;
  }
  if (move === 'lie' && dancer) move = 'awake';
  const cycle = art.moves[move] || art.moves.idle;
  const time = cycle.seconds ? t : move === 'wave' ? beat - dancer * .35 : beat;
  const phase = ((time % cycle.period) + cycle.period) % cycle.period;
  const frame = cycle.start + Math.floor(phase * cycle.count / cycle.period);
  const [sx, sy, w, h, dx, dy] = art.frames[id][frame];
  const scale = height / art.height;
  castCtx.save();
  castCtx.translate(Math.round(x), Math.round(y));
  if (flip) castCtx.scale(-1, 1);
  castCtx.drawImage(sheet, sx, sy, w, h, Math.round(dx * scale), Math.round(dy * scale),
                    Math.round(w * scale), Math.round(h * scale));
  castCtx.restore();
}

function figure(o) {
  const move = o.dance || POSE_MOVE[o.pose] || 'idle';
  const beat = g.beatN + (o.beatOff || 0);
  const i = o.pose === 'lie' ? Number(!!o.awake) : o.di ?? 0;
  fill(o.x - .21 * o.h, o.y - 1, .42 * o.h, .03 * o.h, o.shadowBack || '#111420');
  const x = o.x * castScale, y = o.y * castScale, h = o.h * castScale;
  castCtx.save();
  const drawn = !CEL && window.MV_PUPPET.draw(castCtx, {
    id: o.id, x, y, h, t: o.t, flip: o.flip, move, beat, i, levels: 64, dither: false
  });
  if (!drawn) drawSprite(o.id, move, beat, i, o.t, x, y, h, o.flip);
  castCtx.restore();
}

// Frame each original portrait around its own face. The destination is on the
// character pixel grid so small photos retain glasses, ears and fur markings.
function portrait(id, x, y, w, h) {
  const art = window.MV_CAST_ART[id];
  const image = imageFor(portraits, id, art.portrait);
  if (!image) return;
  const [left, top, right, bottom] = art.portraitBox;
  const faceY = art.face[1] - top;
  const sh = Math.min(bottom - top, faceY * 2.65, (right - left) * h / w);
  const sw = sh * w / h;
  const sx = clamp(art.face[0] - left - sw / 2, 0, right - left - sw);
  const sy = clamp(faceY - sh * .43, 0, bottom - top - sh);
  const kx = image.naturalWidth / (right - left), ky = image.naturalHeight / (bottom - top);
  castCtx.save();
  castCtx.imageSmoothingEnabled = true;
  castCtx.imageSmoothingQuality = 'high';
  castCtx.drawImage(image, sx * kx, sy * ky, sw * kx, sh * ky,
                    Math.round(x * castScale), Math.round(y * castScale),
                    Math.round(w * castScale), Math.round(h * castScale));
  castCtx.restore();
}

/* ============================== engine ============================= */
let SONG = null, AA = null, LY = [], RMSA = null, SHOTS = [];
let DUR = 1, BEAT = .7;
let clock = 0, playing = false, songIdx = 0;
const F = { level: 0 };
const audio = $('#audio');
window.MV_VOLUME(audio);
window.MV_SPEED(audio);
new ResizeObserver(() => { coverDirty = true; }).observe($('#bottom'));

function rmsAt(t) {
  return RMSA[clamp(Math.round(t * AA.rmsFps), 0, RMSA.length - 1)] / 255;
}

function shotAt(t) {
  const S = SHOTS;
  let r = 0;
  for (let i = 0; i < S.length; i++) if (t >= S[i].t) r = i;
  return r;
}

/* ------------------------------ render ----------------------------- */
const g = { t: 0, prog: 0, F, shot: null, shotIdx: 0, shotP: 0, lyric: '', translation: '', lyricStart: 0,
            port: false, BW: 0, BH: 0, beatN: 0 };
let lastErr = null, SHEET = false;
const brushes = { fill, polygon, text, measure, fitText, figure, portrait, castLabel };

// The band stays the same height through line changes and rests. Only fit
// text when the cue or the pixel grid changes, never on every animation frame.
let lastCaption;
function wrapLyric(line, width, size) {
  const full = measure(line, size, 900);
  if (full <= width) return [line];

  // Keep words together and allow a long run of CJK to break between glyphs.
  const units = (line.match(/\S+\s*/gu) || []).flatMap(word =>
    measure(word.trimEnd(), size, 900) <= width ? [word] : [...word]);
  function wrap(limit) {
    const rows = [];
    let row = '';
    for (const unit of units) {
      if (row && measure((row + unit).trimEnd(), size, 900) > limit) {
        rows.push(row.trimEnd());
        row = '';
      }
      row += unit;
    }
    if (row) rows.push(row.trimEnd());
    return rows;
  }
  // Find the shortest measure that still fits the same number of rows.
  // The last word of a long English line shouldn't sit alone in the centre.
  let rows = wrap(width);
  let lo = full / rows.length, hi = width;
  while (hi - lo > 1) {
    const mid = (lo + hi) / 2;
    const next = wrap(mid);
    if (next.length > rows.length) lo = mid;
    else { rows = next; hi = mid; }
  }
  return rows;
}

function fitCaption(width, height) {
  const { lyric, translation } = g;
  if (lastCaption && lastCaption.lyric === lyric && lastCaption.translation === translation &&
      lastCaption.width === width && lastCaption.height === height) return lastCaption;
  const target = Math.round(clamp(Math.min(width * .064, BH * (translation ? .066 : .078)), 8, 22));
  for (let size = target; size >= 6; size--) {
    const small = Math.round(size * .87);
    const rows = wrapLyric(lyric, width, size);
    const below = translation ? wrapLyric(translation, width, small) : [];
    const content = rows.length * (size + 2) + below.length * (small + 2);
    if (content + 5 <= height || size === 6) {
      lastCaption = { lyric, translation, width, height, rows, below, size, small, content };
      return lastCaption;
    }
  }
}

function paint() {
  castCtx.clearRect(0, 0, castBuf.width, castBuf.height);
  const width = Math.max(24, BW - INSET.l - INSET.r - 16);
  const top = INSET.t + 7;
  const reserve = Math.max(BH * .05, chromeCover() + 4);
  const bandY = Math.round(BH - reserve);
  const bilingual = SONG.lang === 'en' || SONG.lang === 'ja';
  const bandHeight = SHEET ? 4 : Math.round(BH * (bilingual ? (port ? .17 : .205) : (port ? .1 : .13)));
  const sub = g.lyric && !SHEET ? fitCaption(width, bandHeight) : null;
  const subTop = bandY - Math.max(bandHeight, sub ? sub.content + 5 : 0);
  const area = { x: INSET.l + 8, y: top, w: width, h: Math.max(32, subTop - top) };
  castCtx.save();
  castCtx.beginPath();
  castCtx.rect(0, 0, castBuf.width, subTop * castScale);
  castCtx.clip();
  try {
    window.MV_PIXEL_SCENES.draw(g, brushes, area, SHEET ? window.MV_STORY.__cast() : null);
  } finally {
    castCtx.restore();
  }
  if (SHEET) return;
  fill(0, subTop, BW, BH - subTop, '#121120');
  fill(0, subTop, BW, 1, '#6e556b');
  if (!sub) return;

  // Both languages use the same audio cue, including after a seek.
  const cx = area.x + width / 2;
  let y = Math.round((subTop + bandY - sub.content) / 2) + 1;
  castCtx.save();
  castCtx.globalAlpha = .8 + .2 * clamp((g.t - g.lyricStart) / .1, 0, 1);
  for (const row of sub.rows) {
    text(row, cx, y, sub.size, '#fff8ee', 'center', 900);
    y += sub.size + 2;
  }
  for (const row of sub.below) {
    text(row, cx, y, sub.small, '#ffdb94', 'center', 900);
    y += sub.small + 2;
  }
  castCtx.restore();
}

function frameLoop() {
  requestAnimationFrame(frameLoop);
  if (!SONG || W < 2) return;
  const t = clock = clamp(audio.currentTime, 0, DUR);
  F.level = rmsAt(t);
  const si = shotAt(t), shot = SHOTS[si];
  const next = SHOTS[si + 1]?.t ?? DUR;
  g.t = t;
  g.prog = t / DUR;
  g.port = port;
  g.BW = BW;
  g.BH = BH;
  g.shot = shot;
  g.shotIdx = si;
  g.beatN = (t - AA.beat0) / BEAT;
  g.shotP = clamp((t - shot.t) / Math.max(.4, next - shot.t), 0, 1);
  const cue = window.MV_STORY.__lyricCue(LY, t, DUR, SONG.lang);
  g.lyric = cue.line?.text || '';
  g.translation = cue.line?.translation || '';
  g.lyricStart = cue.line?.t ?? t;
  try {
    paint();
    lastErr = null;
  } catch (error) {
    if (lastErr !== error.message) console.error(error);
    lastErr = error.message;
  }
  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(buf, 0, 0, BW * SC, BH * SC);
  ctx.drawImage(castBuf, 0, 0, castBuf.width * castStep, castBuf.height * castStep);
  updateHud(t);
}

/* ============================== player ============================= */
let lastTime = '', lastPct = -1;
function updateHud(t) {
  const pct = clamp(t / DUR, 0, 1) * 100;
  if (Math.abs(pct - lastPct) > .05) { lastPct = pct; $('#played').style.width = pct + '%'; }
  const tt = fmt(t) + ' / ' + fmt(DUR);
  if (tt !== lastTime) { lastTime = tt; $('#time').textContent = tt; }
}

function applySong(d, autoplay) {
  window.MV_STORY.__setLanguage(d);
  d = window.MV_STORY.__displaySong(d);
  SONG = d; AA = d.analysis;
  RMSA = b64u8(AA.rms);
  DUR = AA.duration; BEAT = 60 / AA.bpm;
  LY = d.lines;
  SHOTS = window.MV_PIXEL_SCENES.cues(d, CAT.find(song => song.id === d.id));
  const sameTake = autoplay && !audio.paused && audio.currentTime < 1.2 &&
    (audio.src.endsWith('/' + d.audio) || audio.src.endsWith(d.audio));
  if (!sameTake) { audio.src = d.audio; audio.load(); }
  clock = 0;
  document.title = d.title + ' 第二版本 像素 MV';
  $('#ttl').textContent = d.title;
  $('#cast').textContent = d.cast;
  store.set('px.song', d.id);
  if (autoplay) play(); else { playing = false; $('#play').textContent = '▶'; }
}
const songWaiters = {};
const songLoading = new Set();
function ensureData(id, cb) {
  const bag = window.MV_SONG_DATA;
  if (bag && bag[id]) return cb(bag[id]);
  (songWaiters[id] || (songWaiters[id] = [])).push(cb);
  if (songLoading.has(id)) return;
  songLoading.add(id);
  const s = document.createElement('script');
  s.src = 'data/song/' + id + '.js?v=' + VERSION;
  s.onload = () => {
    songLoading.delete(id);
    const d = window.MV_SONG_DATA && window.MV_SONG_DATA[id];
    const list = songWaiters[id] || [];
    songWaiters[id] = [];
    if (d) list.forEach(fn => fn(d));
  };
  document.head.appendChild(s);
}
function loadSong(i, autoplay) {
  if (!CAT.length) return;
  songIdx = ((i % CAT.length) + CAT.length) % CAT.length;
  const meta = CAT[songIdx];
  for (const card of document.querySelectorAll('.card')) {
    const current = card.dataset.song === meta.id;
    card.classList.toggle('cur', current);
    card.setAttribute('aria-current', String(current));
  }
  ensureData(meta.id, d => {
    if (CAT[songIdx] === meta) applySong(d, autoplay);
  });
}
function play() {
  const p = audio.play();
  if (p && p.then) p.then(() => { playing = true; $('#play').textContent = '❚❚'; $('#play').setAttribute('aria-label', '暫停'); armChrome(); }).catch(() => { });
  else { playing = true; $('#play').textContent = '❚❚'; armChrome(); }
}
function pause() {
  audio.pause(); playing = false; $('#play').textContent = '▶'; $('#play').setAttribute('aria-label', '播放'); armChrome();
}
function toggle() { playing ? pause() : play(); }
function seek(t) { t = clamp(t, 0, DUR - .05); audio.currentTime = t; clock = t; }
audio.addEventListener('ended', () => loadSong(songIdx + 1, true));

/* song picker */
function buildCards() {
  const groups = new Map();
  const languages = { zh: '中文', en: '英文', ja: '日文', yue: '粵語' };
  const grid = $('#grid');
  CAT.forEach((s, i) => {
    const key = s.baseId || s.id;
    if (!groups.has(key)) {
      const record = document.createElement('article');
      record.className = 'record';
      record.innerHTML = '<div class="sleeve" aria-hidden="true"></div>' +
        '<div class="record-info"><p><b></b><span></span></p><h2></h2><div class="versions"></div></div>';
      const tile = s.pv - 1;
      record.querySelector('.sleeve').style.backgroundPosition =
        (tile % 3) * 50 + '% ' + Math.floor(tile / 3) * 50 + '%';
      record.querySelector('b').textContent = 'PV ' + String(s.pv).padStart(2, '0');
      record.querySelector('p span').textContent = window.MV_STORY.__text(s.cast);
      record.querySelector('h2').textContent = window.MV_STORY.__text(s.title);
      grid.appendChild(record);
      groups.set(key, record.querySelector('.versions'));
    }
    const d = document.createElement('button');
    d.type = 'button';
    d.className = 'card';
    d.dataset.song = s.id;
    d.textContent = languages[s.lang];
    d.setAttribute('aria-label', '播放 ' + window.MV_STORY.__text(s.title) + ' ' + languages[s.lang] + '版 ' + fmt(s.dur));
    d.appendChild(document.createElement('small')).textContent = fmt(s.dur);
    d.onclick = () => {
      hideList();
      const ready = window.MV_SONG_DATA && window.MV_SONG_DATA[s.id];
      if (!ready && s.audio) {
        audio.src = s.audio;
        const p = audio.play();
        if (p && p.catch) p.catch(() => { });
      }
      loadSong(i, true);
    };
    groups.get(key).appendChild(d);
  });
  $('#trackCount').textContent = groups.size;
  $('#songCount').textContent = CAT.length;
}
function listOpen() { return !$('#start').classList.contains('gone'); }
function showList() {
  $('#bottom').inert = true;
  $('#start').inert = false;
  $('#start').classList.remove('gone');
  $('.card.cur')?.focus();
  armChrome();
}
function hideList() {
  $('#bottom').inert = false;
  $('#start').inert = true;
  $('#start').classList.add('gone');
  armChrome();
}

/* Phones hide the transport while a song is playing so the subtitles
   stay readable. A tap on the picture brings it back. */
function chromeMQ() { return matchMedia('(hover: none) and (pointer: coarse)').matches; }
let chromeTimer = 0, chromeHold = 0;
function armChrome() {
  document.body.classList.remove('chrome-off');
  clearTimeout(chromeTimer);
  coverDirty = true;
  if (!chromeMQ() || !playing || listOpen() || chromeHold > 0) return;
  chromeTimer = setTimeout(() => {
    if (chromeHold > 0) { armChrome(); return; }
    if (playing && !listOpen() && chromeMQ()) {
      document.body.classList.add('chrome-off');
      coverDirty = true;
    }
  }, 3200);
}
function toggleChrome() {
  if (!chromeMQ()) return;
  if (document.body.classList.contains('chrome-off')) armChrome();
  else {
    clearTimeout(chromeTimer);
    document.body.classList.add('chrome-off');
    coverDirty = true;
  }
}

/* transport */
$('#play').onclick = toggle;
$('#bPrev').onclick = () => loadSong(songIdx - 1, true);
$('#bNext').onclick = () => loadSong(songIdx + 1, true);
$('#bList').onclick = () => listOpen() ? hideList() : showList();
$('#bQual').onclick = () => {
  QUAL = (QUAL + 1) % 3;
  store.set('px.qual', QUAL);
  $('#qName').textContent = QNAME[QUAL];
  resize();
};
$('#bCel').onclick = () => {
  CEL = !CEL;
  store.set('px.characterArt', CEL ? 'pixel' : 'portrait');
  $('#celName').textContent = CEL ? '限色' : '細緻';
  if (!CEL) window.MV_PUPPET.preload();
};
$('#bFull').onclick = () => {
  const el = document.documentElement;
  const on = document.fullscreenElement || document.webkitFullscreenElement;
  if (on) {
    const exit = document.exitFullscreen || document.webkitExitFullscreen;
    if (exit) exit.call(document);
    return;
  }
  const req = el.requestFullscreen || el.webkitRequestFullscreen;
  if (!req) return;
  try {
    const p = req.call(el);
    if (p && p.catch) p.catch(() => { });
  } catch (e) { }
};
const scrub = $('#scrub');
function scrubTo(clientX) {
  const r = scrub.getBoundingClientRect();
  seek(DUR * clamp((clientX - r.left) / r.width, 0, 1));
}
scrub.addEventListener('pointerdown', e => { scrub.setPointerCapture(e.pointerId); scrubTo(e.clientX); });
scrub.addEventListener('pointermove', e => { if (e.buttons) scrubTo(e.clientX); });

const bottomBar = $('#bottom');
bottomBar.addEventListener('pointerdown', () => { chromeHold++; armChrome(); });
bottomBar.addEventListener('pointerup', () => { chromeHold = Math.max(0, chromeHold - 1); armChrome(); });
bottomBar.addEventListener('pointercancel', () => { chromeHold = Math.max(0, chromeHold - 1); armChrome(); });
let tap = null;
cvs.addEventListener('pointerdown', e => { tap = { x: e.clientX, y: e.clientY, t: performance.now() }; });
cvs.addEventListener('pointerup', e => {
  if (!tap || !chromeMQ() || listOpen()) { tap = null; return; }
  const dt = performance.now() - tap.t;
  const dist = Math.hypot(e.clientX - tap.x, e.clientY - tap.y);
  tap = null;
  if (dt < 350 && dist < 14) toggleChrome();
});

addEventListener('keydown', e => {
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  const tag = e.target && e.target.tagName;
  if (tag === 'INPUT' || tag === 'TEXTAREA') return;
  const k = e.code === 'Space' ? ' ' : (e.key || '').toLowerCase();
  if (k === ' ' && tag === 'BUTTON') return;
  if (k === ' ') { e.preventDefault(); if (listOpen()) { hideList(); play(); } else toggle(); }
  else if (k === 'arrowleft') { e.preventDefault(); seek(clock - 10); }
  else if (k === 'arrowright') { e.preventDefault(); seek(clock + 10); }
  else if (k === 's') listOpen() ? hideList() : showList();
  else if (k === 'n') loadSong(songIdx + 1, true);
  else if (k === 'p') loadSong(songIdx - 1, true);
  else if (k === 'q') $('#bQual').click();
  else if (k === 'f') $('#bFull').click();
  else if (k === 'c') $('#bCel').click();
  else if (k === 'l') SHEET = !SHEET;
  else if (k === 'escape' && listOpen() && SONG) hideList();
  else if (/^[0-9]$/.test(k)) seek(DUR * (+k) / 10);
});

/* ------------------------------ boot ------------------------------- */
window.__px = {
  state: () => ({ song: SONG && SONG.id, t: clock, playing, qual: QUAL, shot: g.shotIdx, err: lastErr,
                  bw: BW, bh: BH, sc: SC }),
  load: (i, t) => { loadSong(i, false); if (t !== undefined) setTimeout(() => seek(t), 400); },
  sheet: on => { SHEET = !!on; },
  cel: on => { CEL = !!on; },
  seek, play, pause, shots: () => SHOTS.map(s => s.t)
};

buildCards();
resize();
$('#qName').textContent = QNAME[QUAL];
$('#celName').textContent = CEL ? '限色' : '細緻';
if (!CEL) window.MV_PUPPET.preload();
const wanted = CAT.findIndex(s => s.id === store.get('px.song'));
loadSong(wanted >= 0 ? wanted : 0, false);
let prefetchI = 0;
function prefetchNext() {
  if (prefetchI >= CAT.length) return;
  ensureData(CAT[prefetchI++].id, prefetchNext);
}
setTimeout(prefetchNext, 500);
requestAnimationFrame(frameLoop);
})();
