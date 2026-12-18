'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { createHash } = require('node:crypto');
const root = path.resolve(__dirname, '..');
const read = name => fs.readFileSync(path.join(root, name));
const sha = data => createHash('sha256').update(data).digest('hex');
const context = vm.createContext({window:{}});
const run = name => vm.runInContext(read(name).toString(), context, {filename:name});
run('data/songs.js');
run('js/story.js');
run('js/pixel-scenes.js');
const {MV_SONGS: songs, MV_STORY: story, MV_PIXEL_SCENES: pixelScenes} = context.window;
const sources = JSON.parse(read('data/song_sources.json'));
const imported = JSON.parse(read('data/import-neweffects.json'));
const translations = JSON.parse(read('data/lyric_translations.json'));
assert.equal(songs.length, 36);
assert.equal(new Set(songs.map(s => s.id)).size, 36);
assert.equal(new Set(songs.map(s => s.baseId)).size, 9);
assert.deepEqual(Array.from(songs, s => s.id), sources.map(s => s.id));
const seenFiles = new Set();
for (let pv = 1; pv <= 9; pv++) {
  assert.deepEqual(Array.from(songs.filter(s => s.pv === pv), s => s.lang), ['zh','en','ja','yue']);
}
for (const meta of songs) {
  run(meta.src);
  const data = context.window.MV_SONG_DATA[meta.id];
  const provenance = imported.songs.find(s => s.id === meta.id);
  assert.equal(sha(read(meta.audio)), provenance.sources[0].sha256, meta.id + ' audio changed');
  assert.equal(sha(read(`data/lyrics/${meta.id}.srt`)), provenance.subtitleSha256);
  const sourceSrt = provenance.sources.find(file => file.path.endsWith('.srt'));
  if (sourceSrt) assert.equal(provenance.importedSubtitleSha256 ?? provenance.subtitleSha256, sourceSrt.sha256);
  assert.equal(data.analysis.duration, meta.dur);
  assert.equal(data.lines.length, meta.lines);
  assert.equal(data.tagline, meta.tagline);
  assert.equal(data.tagline, sources.find(source => source.id === meta.id).tagline);
  assert(data.lines.length > 0);
  assert.equal(Buffer.from(data.analysis.bands, 'base64').length, data.analysis.frames * data.analysis.bandCount);
  for (const [i, line] of data.lines.entries()) {
    assert(line.text && line.t >= 0 && line.d > 0 && line.t + line.d <= meta.dur + .1, meta.id + ' cue bounds');
    const section = data.sections[line.sec];
    assert(section.start <= line.t && line.t + line.d <= section.end + 1e-6,
      `${meta.id} cue ${i + 1} extends outside its visual section`);
    if (i) assert(line.t >= data.lines[i-1].t + data.lines[i-1].d - .002, meta.id + ' overlapping cues');
    if (meta.lang === 'en' || meta.lang === 'ja') {
      assert(/\p{Script=Han}/u.test(line.translation || ''), meta.id + ' missing Chinese at cue ' + i);
      const entry = translations[meta.id]?.[i];
      if (entry !== undefined) {
        const expected = typeof entry === 'number'
          ? context.window.MV_SONG_DATA[meta.baseId].lines[entry].text : entry;
        assert.equal(line.translation, expected, meta.id + ' translation differs at cue ' + i);
      }
    } else assert(!line.translation, meta.id + ' should have one subtitle language');
  }
  story.__setLanguage(data);
  const pixel = pixelScenes.cues(data, meta);
  assert.equal(pixel[0].t, 0, meta.id + ' has no opening scene');
  for (const [index, scene] of pixel.entries()) {
    assert(scene.t >= 0 && scene.t < meta.dur, meta.id + ' pixel scene out of range');
    if (index) assert(scene.t > pixel[index - 1].t, meta.id + ' out-of-order pixel scene');
    if (scene.index >= 0) assert.equal(scene.t, data.lines[scene.index].t);
    for (const who of scene.cast) assert(story.__who(who), meta.id + ' unknown pixel cast member');
  }
  const adapted = story.__forSong(data);
  assert.equal(adapted.front, story[meta.baseId].front, meta.id + ' lost its story');
  assert(adapted.shots.every(s => s.t >= 0 && s.t < meta.dur));
  assert.equal(story.__lead(meta.id).length, story.__lead(meta.baseId).length);
  assert.equal(story.__who('feng').name, {zh:'鋒兄',en:'Feng',ja:'フェン',yue:'鋒兄'}[meta.lang]);
  assert.equal(story.__isJackpot(meta.id), meta.baseId === 's102');
  assert.equal(story.__who('ya').id, meta.baseId === 's102' ? 'claude' : 'ya');
  const file = `PV${String(meta.pv).padStart(2,'0')}${meta.lang === 'zh' ? '' : '_' + meta.lang.toUpperCase()}`;
  assert(!seenFiles.has(file)); seenFiles.add(file);
}
const chineseJackpot = context.window.MV_SONG_DATA.s102;
const chineseAt = t => story.__lyricCue(chineseJackpot.lines, t, chineseJackpot.analysis.duration, 'zh').line;
assert.equal(chineseAt(11), null);
assert.match(chineseAt(17.5).text, /^生日禮物/);
assert.equal(chineseAt(61), null);
assert.equal(chineseAt(110.8).text, '招財喵布布把幸福播撒');
assert.equal(chineseAt(111.5), null);
const japaneseJackpot = context.window.MV_SONG_DATA.s104;
assert.deepEqual(Array.from(japaneseJackpot.sections, section => section.kind), ['verse', 'chorus', 'verse', 'chorus']);
const lyricAt = time => story.__lyricCue(japaneseJackpot.lines, time, japaneseJackpot.analysis.duration, 'ja');
// The PV clock includes the 3.4-second title. The vocal is sung three times.
for (const pvTime of [57, 59, 70, 111]) {
  const {line} = lyricAt(pvTime - 3.4);
  assert.equal(line?.text, 'りょうけのおやもあつまる', 'Missing Japanese vocal at PV ' + pvTime);
  assert.equal(line.translation, '兩家的父母也齊聚一堂');
}
for (const pvTime of [60, 69, 116]) {
  const cue = lyricAt(pvTime - 3.4);
  assert.equal(cue.line, null);
  assert.equal(cue.gap, '');
}
const jackpotScenes = pixelScenes.cues(japaneseJackpot, songs.find(meta => meta.id === 's104'));
for (const [audioTime, prop] of [[53, 'photo'], [67, 'photo'], [90, 'meal'], [108, 'photo']]) {
  assert.equal(jackpotScenes.filter(scene => scene.t <= audioTime).at(-1).prop, prop);
}
// A translated take must not change the original story's shot times.
const before = JSON.stringify(story.s028.shots);
story.__forSong(context.window.MV_SONG_DATA['s028-ja']).shots[1].t = 999;
assert.equal(JSON.stringify(story.s028.shots), before);
for (const id of ['s023','s024','s026','s027','s028','s029','s062','s101','s102','s103','s104','s105']) {
  assert(songs.some(s => s.id === id), 'Legacy link missing: ' + id);
}
console.log('36 editions passed: 9 four-language groups, source hashes, timed lyrics, spectra, stories, names and unique output names.');
