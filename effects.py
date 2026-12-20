"""Terminal lyrics player for the Effects catalog."""
import argparse
import hashlib
from http.client import HTTPException
import tempfile
import urllib.request
import random
from dataclasses import dataclass, field
import os
import shutil
from contextlib import contextmanager
import ctypes as c
import json
from pathlib import Path
import sys
import time
import unicodedata

ROOT = Path(__file__).resolve().parent


def assignment(path):
    # Generated JS ends with a JSON assignment. Never execute the script.
    statement = (ROOT / path).read_text(encoding="utf8").strip().splitlines()[-1]
    return json.loads(statement.split("=", 1)[1].removesuffix(";"))


def song_lines(song):
    lines = assignment(song["src"])["lines"]
    if song["lang"] == "yue":
        # Match the Cantonese wording, not the Mandarin recording's cue order.
        translations = json.loads((ROOT / "data/cli_yue_zh.json").read_text(encoding="utf8"))
        for line in lines:
            if line["text"] in translations:
                line["translation"] = translations[line["text"]]
    return lines


def checksum(path):
    with path.open("rb") as stream:
        digest = hashlib.sha256()
        for chunk in iter(lambda: stream.read(131072), b""):
            digest.update(chunk)
        return digest.hexdigest()


class AudioCache:
    def __init__(self):
        self.folder = Path.home() / ".effects" / "audio"
        manifest = ROOT / "audio.json"
        self.manifest = json.loads(manifest.read_text(encoding="utf8")) if manifest.exists() else {}

    def target(self, relative):
        if self.manifest:
            digest = self.manifest["hashes"][relative]
        else:
            digest = checksum(ROOT / relative)
        return self.folder / f"{digest}.mp3"

    def fetch(self, relative):
        target = self.target(relative)
        if target.is_file() and checksum(target) == target.stem:
            return target, False
        self.folder.mkdir(parents=True, exist_ok=True)
        local = ROOT / relative
        if local.is_file():
            source = local.open("rb")
            total = local.stat().st_size
        else:
            url = f'https://raw.githubusercontent.com/goldshoot0720/Effects/{self.manifest["revision"]}/{relative}'
            print(f"下載 {relative}", flush=True)
            source = urllib.request.urlopen(url, timeout=30)
            total = int(source.headers.get("Content-Length") or 0)
        temp = None
        try:
            with source, tempfile.NamedTemporaryFile(dir=self.folder, delete=False) as out:
                temp = Path(out.name)
                received = 0
                digest = hashlib.sha256()
                while chunk := source.read(131072):
                    received += len(chunk)
                    if received > 32 * 1024 * 1024:
                        raise OSError("音檔超過大小限制")
                    digest.update(chunk)
                    out.write(chunk)
                    if sys.stdout.isatty():
                        percent = f"{received * 100 // total:3}%" if total else ""
                        print(f"\r  {received / 1048576:.2f} MiB {percent}", end="", flush=True)
            if digest.hexdigest() != target.stem:
                raise OSError(f"{relative} 音檔驗證失敗")
            temp.replace(target)
            return target, True
        finally:
            if sys.stdout.isatty():
                print()
            if temp:
                temp.unlink(missing_ok=True)


def audio_path(relative):
    local = ROOT / relative
    return local if local.is_file() else AudioCache().fetch(relative)[0]


def download(songs, favorites, scope):
    cache = AudioCache()
    selected = [s for s in songs if scope == "all" or s["id"] in favorites]
    if not selected:
        print("尚未收藏歌曲，請先用 F 收藏")
        return 0
    failed = added = 0
    for i, song in enumerate(selected, 1):
        print(f'[{i}/{len(selected)}] {song["id"]} {song["title"]}', flush=True)
        try:
            _, created = cache.fetch(song["audio"])
            added += created
            print("已儲存" if created else "已快取")
        except (OSError, HTTPException) as exc:
            print(f"失敗：{exc}", file=sys.stderr)
            failed += 1
    print(f"共 {len(selected)} 首，新增 {added}，已快取 {len(selected)-added-failed}，失敗 {failed}")
    return failed


def manage_cache(songs, action):
    cache = AudioCache()
    files = {}
    for song in songs:
        if action not in ("list", "clear") and action != song["id"]:
            continue
        path = cache.target(song["audio"])
        if path.is_file():
            files[path] = path.stat().st_size
            if action == "list":
                status = "可播放" if checksum(path) == path.stem else "損壞，請重新下載"
                print(f'{song["id"]:10} {files[path]/1048576:.2f} MiB  {status}  {song["title"]}')
    print(f"{cache.folder} · {len(files)} 個快取檔 · {sum(files.values())/1048576:.2f} MiB")
    if action == "list" or not files:
        return
    try:
        answer = input(f"移除快取（{action}）？輸入 y 確認：")
    except EOFError:
        return
    if answer.strip().lower() == "y":
        for path in files:
            path.unlink(missing_ok=True)
        print(f"已移除 {len(files)} 個快取檔")


def current(lines, seconds):
    for line in reversed(lines):
        if line["t"] <= seconds:
            if seconds < round(line["t"] + line["d"], 3):
                return line
            break
    return None


class WindowsPlayer:
    def __init__(self, path):
        self.started = False
        self.api = c.WinDLL("winmm")
        self.command(f'open "{path}" type mpegvideo alias effects')

    def command(self, command):
        buf = c.create_unicode_buffer(512)
        error = self.api.mciSendStringW(command, buf, len(buf), None)
        if error:
            self.api.mciGetErrorStringW(error, buf, len(buf))
            raise OSError(error, buf.value)
        return buf.value

    def set_volume(self, percent):
        self.command(f"setaudio effects volume to {percent * 10}")

    def play(self, start):
        if self.started:
            self.command("stop effects")
        else:
            self.command("set effects time format milliseconds")
            self.started = True
        self.command(f"play effects from {int(start * 1000)}")

    def position(self):
        if self.command("status effects mode") == "playing":
            return self.elapsed_seconds()

    def pause(self):
        self.command("pause effects")

    def elapsed_seconds(self):
        return int(self.command("status effects position")) / 1000

    def close(self):
        self.command("close effects")


class MacPlayer:
    def __init__(self, path):
        self.framework = c.CDLL("/System/Library/Frameworks/AVFoundation.framework/AVFoundation")
        objc = c.CDLL("/usr/lib/libobjc.A.dylib")
        ptr = c.c_void_p
        for fn in (objc.objc_getClass, objc.sel_registerName):
            fn.restype = ptr
            fn.argtypes = [c.c_char_p]

        # Each Objective-C method needs its own ABI signature, including doubles.
        def method(name, result=ptr, *args):
            selector = objc.sel_registerName(name.encode())
            send = c.CFUNCTYPE(result, ptr, ptr, *args)(("objc_msgSend", objc))
            return lambda obj, *values: send(obj, selector, *values)

        cls = objc.objc_getClass
        self.release = method("release", None)
        self.pool = method("new")(cls(b"NSAutoreleasePool"))
        string = method("stringWithUTF8String:", ptr, c.c_char_p)(
            cls(b"NSString"), str(path).encode())
        url = method("fileURLWithPath:", ptr, ptr)(cls(b"NSURL"), string)
        allocated = method("alloc")(cls(b"AVAudioPlayer"))
        self.player = method("initWithContentsOfURL:error:", ptr, ptr, ptr)(allocated, url, None)
        if not self.player:
            self.close()
            raise OSError(f"無法開啟 {path}")
        self.seek = method("setCurrentTime:", None, c.c_double)
        self.start = method("play", c.c_bool)
        self.playing = method("isPlaying", c.c_bool)
        self.elapsed = method("currentTime", c.c_double)
        self.suspend = method("pause", None)
        self.stop = method("stop", None)

        self.volume = method("setVolume:", None, c.c_float)

    def set_volume(self, percent):
        self.volume(self.player, percent / 100)

    def play(self, start):
        self.seek(self.player, start)
        if not self.start(self.player):
            raise OSError("無法播放，請檢查音訊輸出裝置")

    def position(self):
        if self.playing(self.player):
            return self.elapsed_seconds()

    def pause(self):
        self.suspend(self.player)

    def elapsed_seconds(self):
        return self.elapsed(self.player)

    def close(self):
        if self.player:
            self.stop(self.player)
            self.release(self.player)
        self.release(self.pool)


@contextmanager
def keyboard():
    if not sys.stdin.isatty():
        yield lambda: None
        return
    arrows = dict(zip("ABCD", "pnda"))
    if sys.platform == "win32":
        import msvcrt

        def read():
            if msvcrt.kbhit():
                key = msvcrt.getwch()
                if key in ("\x00", "\xe0"):
                    return dict(zip("HPMK", "pnda")).get(msvcrt.getwch())
                return key.lower()

        yield read
    else:
        import select
        import termios
        import tty

        fd = sys.stdin.fileno()
        saved = termios.tcgetattr(fd)

        def byte(timeout=0):
            if select.select([fd], [], [], timeout)[0]:
                return os.read(fd, 1).decode("ascii", "ignore")

        def read():
            key = byte()
            if key == "\x1b" and byte(.03) in ("[", "O"):
                return arrows.get(byte(.03))
            return key.lower() if key else None

        try:
            tty.setcbreak(fd)
            yield read
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, saved)


LANGUAGES = {"all": "全部", "zh": "中文", "en": "英文", "ja": "日文", "yue": "粵語"}


@dataclass
class Library:
    favorites: set = field(default_factory=set)
    only: bool = False
    lang: str = "all"
    preferred: str = "zh"
    query: str = ""

    def matches(self, songs):
        return [i for i, song in enumerate(songs)
                if (not self.only or song["id"] in self.favorites)
                and self.lang in ("all", song["lang"])
                and self.query in (song["id"] + " " + song["title"]).casefold()]

    def toggle(self, song_id):
        self.favorites.symmetric_difference_update({song_id})
        return "已收藏" if song_id in self.favorites else "已取消收藏"


def choose_language(songs, versions, library, title):
    if len(versions) == 1:
        return versions[0]
    available = [songs[i]["lang"] for i in versions]
    default = library.preferred if library.preferred in available else available[0]
    print(f"\n選擇語言 · {title}")
    choices = {}
    for n, i in enumerate(versions, 1):
        song = songs[i]
        star = "★" if song["id"] in library.favorites else " "
        print(f'{n}. {star} {LANGUAGES[song["lang"]]}  {song["id"]}')
        choices[str(n)] = choices[song["lang"]] = i
    while True:
        value = input(f"語言編號或代碼（Enter {LANGUAGES[default]}，B 返回，Q 離開）> ").strip().lower()
        if value in ("b", "q"):
            return value
        if (value or default) in choices:
            return choices[value or default]


def choose(songs, library=None, history=None):
    library = library or Library()
    while True:
        indices = library.matches(songs)
        scope = "★ 我的最愛" if library.only else "曲庫"
        titles = {s["baseId"]: s["title"] for s in songs if s["lang"] == "zh"}
        groups = {}
        choices = {}
        for i in indices:
            groups.setdefault(songs[i]["baseId"], []).append(i)
            choices[songs[i]["id"]] = [i]
        print(f"\n{scope} · {len(groups)} 首 · {len(indices)} 個版本  搜尋：{library.query or '全部'}")
        for number, (base, versions) in enumerate(groups.items(), 1):
            title = titles.get(base, songs[versions[0]]["title"])
            star = "★" if any(songs[i]["id"] in library.favorites for i in versions) else " "
            print(f'{number:2}. {star} {title}')
            choices[str(number)] = choices[title.casefold()] = versions
        if not indices:
            print("沒有符合的歌曲，輸入 C 清除篩選")
        print("D 下載全部   DF 下載收藏   K 快取清單   K ID 移除快取   K clear 清空")
        print("/關鍵字 搜尋   L zh/en/ja/yue/all 語言   F 編號 收藏或取消   F 只看收藏／返回   C 清除")
        try:
            value = input("選擇歌名或編號，Enter 預設，Q 離開 > ").strip().casefold()
        except EOFError:
            return None
        if value == "q":
            return None
        if value in ("d", "df"):
            download(songs, library.favorites, "all" if value == "d" else "favorites")
        elif value == "k" or value.startswith("k "):
            manage_cache(songs, value[2:].strip() or "list")
        elif value.startswith("/"):
            library.query = value[1:].strip()
        elif value == "c":
            library.only, library.lang, library.query = False, "all", ""
        elif value == "f":
            library.only = not library.only
        elif value.startswith("l ") and value[2:].strip() in LANGUAGES:
            library.lang = value[2:].strip()
        else:
            favorite = value.startswith("f ")
            key = value[2:].strip() if favorite else value
            if not key and groups:
                key = "1"
                if len(indices) == len(songs) and "s102" in groups:
                    key = titles["s102"].casefold()
            versions = choices.get(key)
            if not versions:
                print("請輸入目前清單中的編號、歌名、ID 或指令")
                continue
            base = songs[versions[0]]["baseId"]
            try:
                chosen = choose_language(songs, versions, library, titles.get(base, base))
            except EOFError:
                return None
            if chosen == "q":
                return None
            if chosen == "b":
                continue
            if not favorite:
                return chosen
            song_id = songs[chosen]["id"]
            print(library.toggle(song_id), song_id)
            if history:
                history.save()


@contextmanager
def screen():
    if not sys.stdout.isatty() or os.environ.get("TERM") == "dumb":
        yield False
        return
    if sys.platform == "win32":
        api = c.WinDLL("kernel32")
        api.GetStdHandle.restype = c.c_void_p
        handle = c.c_void_p(api.GetStdHandle(-11))
        mode = c.c_uint()
        if not (api.GetConsoleMode(handle, c.byref(mode))
                and api.SetConsoleMode(handle, mode.value | 0x04)):
            yield False
            return
    try:
        print("\033[?1049h\033[?25l", end="", flush=True)
        yield True
    finally:
        print("\033[0m\033[?25h\033[?1049l", end="", flush=True)
        if sys.platform == "win32":
            api.SetConsoleMode(handle, mode.value)


def neighbors(lines, seconds):
    active = current(lines, seconds)
    after = next((i for i, row in enumerate(lines) if row["t"] > seconds), len(lines))
    before = after - (2 if active else 1)
    return (lines[before] if before >= 0 else None, active,
            lines[after] if after < len(lines) else None)


def clock(seconds):
    minutes, seconds = divmod(int(seconds), 60)
    return f"{minutes:02}:{seconds:02}"


MODES = ("單次播放", "單曲循環", "全部循環", "隨機播放")
LYRIC_MODES = {"both": "雙語", "original": "原文", "zh": "繁體中文"}


@dataclass
class Playback:
    volume: int = 100
    muted: bool = False
    mode: str = MODES[0]
    order: list = field(default_factory=list)
    lyric_mode: str = "both"

    @property
    def level(self):
        return 0 if self.muted else self.volume

    def status(self, translated=True, compact=False):
        volume = f"靜音（原 {self.volume}%）" if self.muted else f"{self.volume}%"
        lyrics = LYRIC_MODES[self.lyric_mode] if translated else "原文"
        if compact:
            return f"{'L ' if translated else ''}{lyrics}  {self.mode}  {'靜音' if self.muted else ''}{self.volume}%"
        return f"音量 {volume}    模式 {self.mode}    歌詞 {lyrics}"

    def lyric_rows(self, line):
        original = line["text"]
        translation = line.get("translation")
        if self.lyric_mode == "original" or not translation or translation == original:
            return (original,)
        if self.lyric_mode == "zh":
            return (translation,)
        return original, translation

    def control(self, key, player):
        if key == "l":
            modes = tuple(LYRIC_MODES)
            self.lyric_mode = modes[(modes.index(self.lyric_mode) + 1) % len(modes)]
            return
        if key == "r":
            self.mode = MODES[(MODES.index(self.mode) + 1) % len(MODES)]
            self.order.clear()
            return
        if key == "v":
            self.muted = not self.muted
        else:
            step = 5 if key in ("+", "=") else -5
            self.volume = min(100, max(0, self.volume + step))
            self.muted = False
        player.set_volume(self.level)

    def advance(self, index, count, action):
        if action is None:
            if self.mode == "單次播放":
                return None
            if self.mode == "單曲循環":
                return index
        step = -1 if action == "p" else 1
        if self.mode != "隨機播放":
            return (index + step) % count
        if not self.order:
            self.order = [i for i in range(count) if i != index]
            random.shuffle(self.order)
            self.order.insert(0, index)
        target = self.order.index(index) + step
        if target == count and count > 1:
            random.shuffle(self.order)
            if self.order[0] == index:
                self.order[0], self.order[1] = self.order[1], index
            target = 0
        return self.order[target]


@dataclass
class History:
    path: Path
    playback: Playback = field(default_factory=Playback)
    song: str = ""
    position: float = 0
    failed: bool = False
    library: Library = field(default_factory=Library)
    resume_only: bool = False

    def load(self, songs):
        try:
            data = json.loads(self.path.read_text(encoding="utf8"))
        except (OSError, ValueError, RecursionError):
            return
        if not isinstance(data, dict):
            return
        favorites = data.get("favorites")
        if isinstance(favorites, list):
            self.library.favorites = {key for key in favorites if isinstance(key, str) and key in songs}
        self.resume_only = data.get("favorites_only") is True
        language = data.get("language")
        if isinstance(language, str) and language in LANGUAGES and language != "all":
            self.library.preferred = language
        volume = data.get("volume")
        if type(volume) is int and 0 <= volume <= 100:
            self.playback.volume = volume
        self.playback.muted = data.get("muted") is True
        if data.get("mode") in MODES:
            self.playback.mode = data["mode"]
        lyric_mode = data.get("lyric_mode")
        if isinstance(lyric_mode, str) and lyric_mode in LYRIC_MODES:
            self.playback.lyric_mode = lyric_mode
        song = data.get("song")
        if isinstance(song, str) and song in songs and (not self.resume_only or song in self.library.favorites):
            self.song = song
            if "language" not in data:
                self.library.preferred = songs[song]["lang"]
            pos = data.get("position")
            if type(pos) in (int, float) and 0 <= pos < songs[song]["dur"]:
                self.position = pos

    def save(self):
        if self.failed:
            return
        data = dict(language=self.library.preferred, favorites=sorted(self.library.favorites), favorites_only=self.resume_only,
                    song=self.song, position=self.position, volume=self.playback.volume,
                    muted=self.playback.muted, mode=self.playback.mode, lyric_mode=self.playback.lyric_mode)
        temp = self.path.with_suffix(f".{os.getpid()}.tmp")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf8")
            temp.replace(self.path)
        except OSError as exc:
            self.failed = True
            print(f"無法儲存播放記錄：{exc}", file=sys.stderr)

    def prompt(self, songs):
        song = songs[self.song]
        print(f'上次播放：{song["title"]} · {self.song}  '
              f'{clock(self.position)} / {clock(song["dur"])}  {self.playback.status(song["lang"] != "zh")}')
        while True:
            try:
                key = input("Enter 繼續播放 / B 從頭播放 / M 選歌 / Q 離開 > ").strip().lower()
            except EOFError:
                return "q", 0
            if key in ("", "b"):
                self.library.only = self.resume_only and self.song in self.library.favorites
                return self.song, self.position if not key else 0
            if key in ("m", "q"):
                return (None if key == "m" else "q"), 0


def wrap_cells(text, limit):
    """Wrap CJK by terminal cells, keeping Latin words together where possible."""
    rows = []
    while text:
        used = space = 0
        for i, char in enumerate(text):
            if char.isspace():
                space = i
            if not unicodedata.combining(char):
                used += 2 if unicodedata.east_asian_width(char) in "WF" else 1
            if used > limit:
                cut = space if space and char.isascii() else max(1, i)
                rows.append(text[:cut].rstrip())
                text = text[cut:].lstrip()
                break
        else:
            rows.append(text)
            break
    return rows or [""]


def single_row(text, width):
    if width < 2:
        return "…"
    parts = wrap_cells(text, width)
    if len(parts) == 1:
        return parts[0]
    return wrap_cells(text, width - 1)[0] + "…"


def playback_controls(width, available, translated):
    if not available:
        return []
    if width >= 59 and available >= 4:
        return [
            "空白 暫停／繼續   ↑ P 上一首   ↓ N 下一首",
            "← A 倒轉 5 秒   → D 快轉 5 秒   M 選歌   Q 離開",
            "+ / - 音量   V 靜音   R 播放模式   F 收藏／取消",
            "切換語言   1 中文   2 英文   3 日文   4 粵語" + ("   L 切換歌詞" if translated else ""),
        ]
    if width >= 41 and available >= 3:
        return [
            "空白 暫停／繼續   ↑↓ 切歌   ←→ 5 秒",
            "+/- 音量   V 靜音   R 模式   F 收藏",
            ("L 歌詞   " if translated else "") + "1–4 語言   M 選歌   Q 離開",
        ]
    hint = "1–4 語言  空白 暫停  Q 離開" if width >= 29 else "1–4 語言  Q 離開"
    if translated and width >= 37:
        hint = "L 歌詞  " + hint
    return [single_row(hint, width - 1)]


def frame(title, lines, pos, duration, offset, paused, width, playback=None, height=24):
    playback = playback or Playback()
    translated = any(line.get("translation") for line in lines)
    pos = min(duration, max(0, pos))
    # Leave the last column free so consoles with automatic wrapping don't scroll.
    columns = max(1, width - 1)
    if width < 8:
        return "\033[H" + single_row("放大視窗", columns) + "\033[J"
    size = max(0, min(56, width - 24))
    filled = int(size * pos / duration)
    bar = "█" * filled + "─" * (size - filled)
    state = "暫停" if paused else "播放"
    progress = f"{state}  {clock(pos)} [{bar}] {clock(duration)}" if size else f"{state} {clock(pos)}/{clock(duration)}"
    status = playback.status(translated, compact=width < 56)
    header = [single_row(row, columns) for row in (title, status, progress)]
    bilingual = translated and playback.lyric_mode == "both"
    marker = "  ▶ " if width >= 36 else "▶ "
    indent = " " * len(marker)
    blocks = []
    for i, line in enumerate(neighbors(lines, pos + offset)):
        placeholder = "♫" if i == 1 else ""
        words = playback.lyric_rows(line) if line else (placeholder,)
        block = [indent + row for word in words for row in wrap_cells(word, columns - len(indent))]
        if i == 1:
            block[0] = "\033[1;96m" + marker + block[0][len(indent):]
            block[-1] += "\033[0m"
        # Keep the current lyric in place during gaps and identical translations.
        if bilingual and len(block) == 1:
            block.append("")
        blocks.append(block)

    available = height - len(header) - sum(map(len, blocks))
    if available < 0:
        # Drop the adjacent cues before dropping the current translation.
        blocks = [blocks[1]]
        space = height - len(blocks[0])
        if space < 1:
            return "\033[H" + single_row("請放大終端機視窗", columns) + "\033[J"
        if space == 1:
            label = LYRIC_MODES[playback.lyric_mode] if translated else "原文"
            header = [single_row(f"{'L ' if translated else ''}{label}  {state} {clock(pos)}", columns)]
        elif space == 2:
            header = header[1:]
        available = space - len(header)
    controls = playback_controls(width, available, translated)
    gap = [""] if available >= len(controls) + len(blocks) + 1 else []
    rows = header + gap
    for block in blocks:
        rows.extend(block + gap)
    rows.extend(controls)
    return "\033[H" + "\033[K\n".join(rows) + "\033[J"


LANGUAGE_KEYS = {"1": "zh", "2": "en", "3": "ja", "4": "yue"}


@dataclass
class LanguageSwitch:
    language: str
    position: float
    paused: bool


def translate_position(pos, source, duration, target, new_duration):
    """Map vocal progress separately from intro, instrumental gaps and outro."""
    def end(line):
        return line["t"] + line["d"]

    def scale(a, b, c, d):
        return c + (d - c) * max(0, min(1, (pos - a) / max(b - a, .001)))

    if not source or not target:
        result = pos * new_duration / duration
    elif pos < source[0]["t"]:
        result = scale(0, source[0]["t"], 0, target[0]["t"])
    elif pos >= end(source[-1]):
        result = scale(end(source[-1]), duration, end(target[-1]), new_duration)
    else:
        i = max(n for n, line in enumerate(source) if line["t"] <= pos)
        j = round(i * (len(target) - 1) / max(1, len(source) - 1))
        if pos < end(source[i]):
            result = scale(source[i]["t"], end(source[i]), target[j]["t"], end(target[j]))
        else:
            next_j = round((i + 1) * (len(target) - 1) / (len(source) - 1))
            result = end(target[j]) if next_j == j else scale(
                end(source[i]), source[i + 1]["t"], end(target[j]), target[next_j]["t"])
    return max(0, min(result, new_duration - .1))


def display(player, lines, offset, duration, read, title=None, playback=None, history=None, library=None, song_id=None, paused_at=None):
    checkpoint = time.monotonic()
    playback = playback or Playback()
    translated = any(line.get("translation") for line in lines)
    paused = paused_at is not None
    pos = paused_at
    previous = None
    while True:
        if not paused:
            pos = player.position()
            if pos is None:
                if history:
                    history.position = 0
                if title is None:
                    print("播放完畢")
                return
        key = read()
        if key in LANGUAGE_KEYS and library and LANGUAGE_KEYS[key] != library.preferred:
            if history:
                history.position = pos
            return LanguageSwitch(LANGUAGE_KEYS[key], pos, paused)
        if key in ("q", "m", "p", "n"):
            if history:
                history.position = pos
            return key
        if key == "f" and library:
            message = library.toggle(song_id)
            if title is None:
                print(message, song_id, flush=True)
            previous = None
            if library.only:
                if history:
                    history.position = pos
                return "m"
        elif key in ("+", "=", "-", "v", "r") or (key == "l" and translated):
            playback.control(key, player)
            if key == "l":
                previous = None
            if title is None:
                print(playback.status(translated), flush=True)
        elif key == " ":
            if paused:
                player.play(pos)
            else:
                player.pause()
                pos = player.elapsed_seconds()
            paused = not paused
        elif key in ("a", "d"):
            pos = max(0, min(duration - .1, pos + (5 if key == "d" else -5)))
            if not paused:
                player.play(pos)
            previous = None

        if history:
            history.position = pos
            now = time.monotonic()
            if key or (not paused and now - checkpoint >= 5):
                history.save()
                checkpoint = now

        if title is not None:
            width, height = shutil.get_terminal_size()
            marker = "★ " if library and song_id in library.favorites else ""
            view = frame(marker + title, lines, pos, duration, offset, paused, width, playback, height)
            if view != previous:
                print(view, end="", flush=True)
                previous = view
            time.sleep(0.025)
            continue

        line = current(lines, pos + offset)
        if (line, paused) != previous:
            minutes, seconds = divmod(int(pos), 60)
            words = "\n        ".join(playback.lyric_rows(line)) if line else "♫"
            state = "暫停 " if paused else ""
            print(f"[{minutes:02}:{seconds:02}] {state}{words}", flush=True)
            previous = (line, paused)
        time.sleep(0.025)


def run(songs, index, backend, start, offset, history=None):
    playback = history.playback if history else Playback()
    library = history.library if history else Library()
    paused_at = None
    prepared = None
    notice = ""
    while True:
        if index is None:
            index = choose(songs, library, history)
            if index is None:
                return
        song = songs[index]
        language = song["lang"]
        queue = [i for i in library.matches(songs) if songs[i]["lang"] == language]
        if not 0 <= start < song["dur"]:
            raise ValueError(f'起播秒數須介於 0 到 {song["dur"]} 之間')
        lines = song_lines(song)
        title = f'{song["id"]} · {LANGUAGES[language]} ({len(queue)} 首)'
        if library.only:
            title += " · 我的最愛"
        if notice:
            title = notice + " · " + title
            notice = ""
        title += " · " + song["title"]
        player = backend(prepared or audio_path(song["audio"]))
        prepared = None
        try:
            with keyboard() as read, screen() as live:
                if not live:
                    print(title, playback.status(language != "zh"), flush=True)
                player.set_volume(playback.level)
                if paused_at is None:
                    player.play(start)
                library.preferred = language
                if history:
                    history.resume_only = library.only
                    history.song, history.position = song["id"], start
                    history.save()
                try:
                    action = display(player, lines, offset, song["dur"], read,
                                     title if live else None, playback, history, library, song["id"], paused_at)
                finally:
                    if history:
                        history.save()
        finally:
            player.close()
        if isinstance(action, LanguageSwitch):
            target = next((i for i, item in enumerate(songs)
                           if item["baseId"] == song["baseId"] and item["lang"] == action.language), None)
            start = action.position
            if target is None:
                notice = "沒有此語言版本"
            else:
                version = songs[target]
                try:
                    prepared = audio_path(version["audio"])
                except (OSError, HTTPException):
                    notice = "無法載入新音檔，已返回原語言"
                else:
                    translated = assignment(version["src"])["lines"]
                    start = translate_position(start, lines, song["dur"], translated, version["dur"])
                    index = target
                    playback.order.clear()
                    if library.lang != "all":
                        library.lang = action.language
                    if library.only and version["id"] not in library.favorites:
                        library.only = False
                        notice = "已離開我的最愛"
                    if index not in library.matches(songs):
                        library.query = ""
            paused_at = start if action.paused else None
            continue
        paused_at = None
        if action == "q":
            return
        start = 0
        if action == "m":
            playback.order.clear()
            index = None
            continue
        target = playback.advance(queue.index(index), len(queue), action)
        index = queue[target] if target is not None else None
        if index is None and live:
            total = clock(song["dur"])
            print(f"{title}  {total} / {total}  播放完畢")
        if index is None:
            return


def main():
    songs = {song["id"]: song for song in assignment("data/songs.js")}
    parser = argparse.ArgumentParser(description="鋒兄宇宙 · 同步歌詞")
    parser.add_argument("song", nargs="?", help="歌曲 ID，省略時互動選歌")
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--download", choices=["all", "favorites"], help="離線下載全部或收藏")
    actions.add_argument("--cache", metavar="list|clear|ID", help="查看、清空或移除指定歌曲快取")
    actions.add_argument("--list", action="store_true", help="列出所有版本")
    parser.add_argument("--start", type=float, help="起播秒數")
    parser.add_argument("--offset", type=int, default=0, help="歌詞提前毫秒數，負值延後")
    parser.add_argument("--lyrics", choices=LYRIC_MODES, help="歌詞顯示：both 雙語、original 原文、zh 繁體中文")
    args = parser.parse_args()
    if args.list:
        for key, song in songs.items():
            print(f'{key:10} {song["lang"]:4} {song["title"]}')
        return
    history = History(Path.home() / ".effects" / "playback.json")
    history.load(songs)
    if args.lyrics:
        history.playback.lyric_mode = args.lyrics
    if args.download:
        if download(songs.values(), history.library.favorites, args.download):
            sys.exit(1)
        return
    if args.cache:
        if args.cache not in ("list", "clear") and args.cache not in songs:
            parser.error("請指定 list、clear 或歌曲 ID")
        manage_cache(songs.values(), args.cache)
        return
    selected = args.song
    if selected is None and not sys.stdin.isatty():
        selected = "s102"
    if selected and selected not in songs:
        parser.error("找不到歌曲，請用 --list 查看 ID")
    backend = {"darwin": MacPlayer, "win32": WindowsPlayer}.get(sys.platform)
    if not backend:
        parser.error("播放支援 macOS 和 Windows")
    start = args.start
    if selected is None and start is None and history.song:
        selected, start = history.prompt(songs)
        if selected == "q":
            return
    index = list(songs).index(selected) if selected else None
    try:
        run(list(songs.values()), index, backend, start or 0, args.offset / 1000, history)
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print()
    except (OSError, HTTPException) as exc:
        sys.exit(str(exc))
