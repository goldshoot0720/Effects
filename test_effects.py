import re
import unicodedata
import unittest
from unittest.mock import Mock, patch, call

import effects


class PlayerTests(unittest.TestCase):
    def test_catalog(self):
        songs = effects.assignment("data/songs.js")
        self.assertEqual(len(songs), 36)
        for song in songs:
            with self.subTest(song=song["id"]):
                data = effects.assignment(song["src"])
                self.assertEqual(data["audio"], song["audio"])
                self.assertTrue((effects.ROOT / song["audio"]).is_file())
                lines = data["lines"]
                self.assertEqual(len(lines), song["lines"])
                for line in lines:
                    self.assertIs(effects.current(lines, line["t"]), line)

    def test_gap_and_seek(self):
        lines = [{"t": 1, "d": 0.3}, {"t": 2, "d": 1}]
        for t, expected in [(0, None), (1.3, None), (2.5, lines[1]),
                            (1.2, lines[0]), (3, None)]:
            self.assertIs(effects.current(lines, t), expected)

    def test_windows_clock(self):
        player = effects.WindowsPlayer.__new__(effects.WindowsPlayer)
        player.started = False
        player.command = Mock(side_effect=["", "", "playing", "11430", "stopped", ""])
        player.play(11.25)
        self.assertEqual(player.position(), 11.43)
        self.assertIsNone(player.position())
        player.close()
        self.assertEqual([call.args[0] for call in player.command.call_args_list], [
            "set effects time format milliseconds", "play effects from 11250",
            "status effects mode", "status effects position", "status effects mode",
            "close effects"])

    @patch("builtins.input", side_effect=["bad", "1", "2", "s023", "q"])
    @patch("builtins.print")
    def test_menu(self, output, prompt):
        songs = effects.assignment("data/songs.js")
        self.assertEqual(effects.choose(songs), 1)
        self.assertEqual(effects.choose(songs), 0)
        self.assertIsNone(effects.choose(songs))

    @patch("effects.time.sleep")
    @patch("builtins.print")
    def test_paused_seek(self, output, sleep):
        player = Mock()
        player.position.return_value = player.elapsed_seconds.return_value = 1
        lines = [dict(t=1, d=1, text="甲"), dict(t=6, d=1, text="乙")]
        keys = iter(" da dq")
        effects.display(player, lines, 0, 20, keys.__next__)
        player.pause.assert_called_once()
        self.assertEqual(player.play.call_args_list, [call(1), call(6)])
        self.assertEqual([c.args[0] for c in output.call_args_list], [
            "[00:01] 暫停 甲", "[00:06] 暫停 乙", "[00:01] 暫停 甲",
            "[00:01] 甲", "[00:06] 乙"])

    @patch("effects.keyboard")
    @patch("builtins.print")
    def test_switch(self, output, keyboard):
        songs = effects.assignment("data/songs.js")
        backend = Mock()
        backend.return_value.position.return_value = 0
        keyboard.return_value.__enter__.return_value = iter("pnq").__next__
        effects.run(songs, 0, backend, 3, 0)
        self.assertEqual(backend.call_args_list, [
            call(effects.ROOT / songs[i]["audio"]) for i in [0, -4, 0]])
        self.assertEqual(backend.return_value.close.call_count, 3)
        self.assertEqual(backend.return_value.play.call_args_list, [call(3), call(0), call(0)])

    def test_neighbors(self):
        lines = [dict(t=i, d=1, text=str(i)) for i in (1, 3, 4)]
        a, b, c = lines
        for pos, expected in [(0, (None, None, a)), (1, (None, a, b)),
                              (2, (a, None, b)), (3, (a, b, c)),
                              (4, (b, c, None)), (5, (c, None, None))]:
            self.assertEqual(effects.neighbors(lines, pos), expected)

    def test_frame(self):
        lines = [dict(t=61, d=1, text="Now", translation="現在")]
        view = effects.frame("Song", lines, 60, 120, 1, True, 44)
        self.assertIn("暫停  01:00 [" + "█" * 10 + "─" * 10 + "] 02:00", view)
        self.assertIn("\033[1;96m  ▶ Now\033[K\n    現在\033[0m", view)
        self.assertEqual(view.count("\033[1;96m"), 1)

    @patch("effects.sys.platform", "darwin")
    @patch.dict("os.environ", TERM="xterm")
    @patch("sys.stdout")
    def test_screen_cleanup(self, output):
        with self.assertRaises(KeyboardInterrupt):
            with effects.screen() as live:
                self.assertTrue(live)
                raise KeyboardInterrupt
        output.write.assert_any_call("\033[0m\033[?25h\033[?1049l")

    def test_volume_and_status(self):
        p = effects.Playback()
        player = Mock()
        for key in "+-vv":
            p.control(key, player)
        self.assertEqual(player.set_volume.call_args_list,
                         [call(100), call(95), call(0), call(95)])
        p.control("v", player)
        p.control("r", player)
        view = effects.frame("Song", [], 1, 100, 0, True, 80, p)
        self.assertIn("靜音（原 95%）", view)
        self.assertIn("單曲循環", view)
        for _ in range(22):
            p.control("-", player)
        self.assertEqual(p.volume, 0)
        self.assertFalse(p.muted)

    def test_modes(self):
        p = effects.Playback()
        self.assertIsNone(p.advance(2, 3, None))
        p.control("r", None)
        self.assertEqual(p.advance(2, 3, None), 2)
        self.assertEqual(p.advance(2, 3, "n"), 0)
        p.control("r", None)
        self.assertEqual(p.advance(2, 3, None), 0)
        p.control("r", None)
        sequence = [2]
        for _ in range(29):
            sequence.append(p.advance(sequence[-1], 3, None))
        for i in range(0, 30, 3):
            self.assertEqual(set(sequence[i:i+3]), {0, 1, 2})
        self.assertTrue(all(a != b for a, b in zip(sequence, sequence[1:])))
        p.control("r", None)
        self.assertEqual(p.mode, "單次播放")

    @patch("effects.time.sleep")
    @patch("effects.keyboard")
    @patch("builtins.print")
    def test_mute_across_songs(self, output, keyboard, sleep):
        backend = Mock()
        backend.return_value.position.return_value = 1
        keyboard.return_value.__enter__.return_value = iter("-vnvq").__next__
        effects.run(effects.assignment("data/songs.js"), 0, backend, 0, 0)
        self.assertEqual(backend.return_value.set_volume.call_args_list,
                         [call(100), call(95), call(0), call(0), call(95)])

    def test_windows_volume(self):
        player = effects.WindowsPlayer.__new__(effects.WindowsPlayer)
        player.command = Mock()
        player.set_volume(35)
        player.command.assert_called_once_with("setaudio effects volume to 350")


class LyricsTests(unittest.TestCase):
    def test_catalog_translations_and_timing(self):
        for song in effects.assignment("data/songs.js"):
            with self.subTest(song=song["id"]):
                lines = effects.song_lines(song)
                source = effects.assignment(song["src"])["lines"]
                self.assertEqual(len(lines), len(source))
                for original, line in zip(source, lines):
                    for field in ("text", "t", "d"):
                        self.assertEqual(line[field], original[field])
                    if song["lang"] == "zh":
                        self.assertNotIn("translation", line)
                    else:
                        self.assertRegex(line["translation"], r"[一-鿿]")

    def test_three_cues_in_each_mode(self):
        lines = [dict(t=i, d=1, text=f"source{i}", translation=f"譯文{i}") for i in range(3)]
        for mode, label in effects.LYRIC_MODES.items():
            view = effects.frame("Song", lines, 1.3, 3, 0, False, 80,
                                 effects.Playback(lyric_mode=mode))
            self.assertIn("歌詞 " + label, view)
            self.assertIn("L 切換歌詞", view)
            for line in lines:
                self.assertEqual(line["text"] in view, mode != "zh")
                self.assertEqual(line["translation"] in view, mode != "original")
            self.assertIn("▶ 譯文1" if mode == "zh" else "▶ source1", view)

    def test_identical_lyrics_and_gaps(self):
        lines = [dict(t=1, d=1, text="相同", translation="相同"),
                 dict(t=3, d=1, text="唔該", translation="謝謝")]
        views = [effects.frame("Song", lines, t, 5, 0, False, 80) for t in range(5)]
        self.assertEqual({v.split("▶")[0].count("\n") for v in views}, {7})
        self.assertEqual(views[1].count("相同"), 1)
        self.assertIn("▶ ♫", views[2])

    def test_narrow_terminal_keeps_active_bilingual_lyrics(self):
        lines = [
            dict(t=0, d=1, text="Before", translation="上一句"),
            dict(t=1, d=1, text="Lucky cat Bu Bu brings you blessings today",
                 translation="招財喵布布今日為你送上祝福"),
            dict(t=2, d=1, text="After", translation="下一句"),
        ]
        title = "統一發票頭獎得主鋒兄威力彩頭獎得主塗哥（英文歌詞） · s103 · 英文 (9 首)"
        for width, height in [(80, 24), (48, 16), (40, 12), (32, 8)]:
            with self.subTest(size=(width, height)):
                view = effects.frame(title, lines, 1.5, 126, 0, False, width,
                                     effects.Playback(muted=True), height=height)
                plain = re.sub(r"\033\[[0-9;]*[A-Za-z]", "", view)
                self.assertLessEqual(len(plain.splitlines()), height)
                for row in plain.splitlines():
                    cells = sum(2 if unicodedata.east_asian_width(c) in "WF" else 1
                                for c in row)
                    self.assertLess(cells, width, row)
                current = view.split("▶ ")[1].split("\033[0m")[0].replace("\033[K", "")
                self.assertEqual(" ".join(current.split()), lines[1]["text"] + " " + lines[1]["translation"])
                self.assertIn("雙語", plain)
                if height >= 12:
                    self.assertIn("上一句", plain)
                    self.assertIn("下一句", plain)

    def test_compact_window_keeps_long_japanese_and_chinese_cue(self):
        song = next(s for s in effects.assignment("data/songs.js") if s["id"] == "s024-ja")
        lines = effects.song_lines(song)
        cue = max(lines, key=lambda line: len(line["text"]))
        view = effects.frame(song["title"], lines, cue["t"], song["dur"], 0, True, 24, height=8)
        self.assertLessEqual(len(view.splitlines()), 8)
        current = view.split("▶ ")[1].split("\033[0m")[0].replace("\033[K", "")
        expected = cue["text"] + cue["translation"]
        self.assertEqual("".join(current.split()), "".join(expected.split()))
        self.assertIn("雙語", view)

    @patch("effects.time.sleep")
    @patch("builtins.print")
    def test_plain_output_while_paused(self, output, sleep):
        player = Mock()
        keys = iter([None, "l", "l", "l", "q"])
        lines = [dict(t=2, d=1, text="Hello", translation="你好")]
        effects.display(player, lines, 0, 10, keys.__next__, paused_at=2)
        cues = [c.args[0] for c in output.call_args_list if c.args[0].startswith("[")]
        self.assertEqual(cues, ["[00:02] 暫停 Hello\n        你好",
                                "[00:02] 暫停 Hello", "[00:02] 暫停 你好",
                                "[00:02] 暫停 Hello\n        你好"])
        self.assertFalse(player.mock_calls)


class HistoryTests(unittest.TestCase):
    def setUp(self):
        from tempfile import TemporaryDirectory
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = effects.Path(folder.name) / "state" / "playback.json"
        self.songs = {s["id"]: s for s in effects.assignment("data/songs.js")}

    def reload(self):
        history = effects.History(self.path)
        history.load(self.songs)
        return history

    @patch("effects.time.sleep")
    @patch("effects.keyboard")
    @patch("builtins.print")
    def test_restart(self, output, keyboard, sleep):
        backend = Mock()
        player = backend.return_value
        player.position.return_value = player.elapsed_seconds.return_value = 12.75
        keyboard.return_value.__enter__.return_value = iter("-vr dq").__next__
        songs = list(self.songs.values())
        effects.run(songs, 0, backend, 0, 0, self.reload())
        saved = self.reload()
        self.assertEqual(saved.playback, effects.Playback(95, True, "單曲循環"))
        with patch("builtins.input", side_effect=["", "b", "m", "q"]):
            for expected in [(songs[0]["id"], 17.75), (songs[0]["id"], 0),
                             (None, 0), ("q", 0)]:
                self.assertEqual(saved.prompt(self.songs), expected)
        keyboard.return_value.__enter__.return_value = lambda: "q"
        player.position.return_value = 17.75
        effects.run(songs, 0, backend, saved.position, 0, saved)
        player.play.assert_called_with(17.75)
        player.set_volume.assert_called_with(0)

    def test_invalid_history(self):
        self.reload().save()
        for text in ["{", "null", '{"song":"gone"}',
                     '{"song":"s102","position":-1,"volume":101,"mode":"bad"}']:
            self.path.write_text(text, encoding="utf8")
            saved = self.reload()
            self.assertEqual(saved.position, 0)
            self.assertEqual(saved.playback, effects.Playback())

    @patch("effects.time.sleep")
    @patch("effects.keyboard")
    @patch("builtins.print")
    def test_interrupt_and_completion(self, output, keyboard, sleep):
        backend = Mock()
        backend.return_value.position.side_effect = [21.3, KeyboardInterrupt, None]
        keyboard.return_value.__enter__.return_value = lambda: None
        songs = list(self.songs.values())
        with self.assertRaises(KeyboardInterrupt):
            effects.run(songs, 0, backend, 0, 0, self.reload())
        self.assertEqual(self.reload().position, 21.3)
        effects.run(songs, 0, backend, 21.3, 0, self.reload())
        self.assertEqual(self.reload().position, 0)

    @patch("builtins.print")
    def test_search_and_favorites(self, output):
        songs = list(self.songs.values())
        history = self.reload()
        with patch("builtins.input", side_effect=["/百年", "L en", "F 1", "F", "1"]):
            index = effects.choose(songs, history.library, history)
        self.assertEqual(songs[index]["id"], "s023-en")
        saved = self.reload()
        self.assertEqual(saved.library.favorites, {"s023-en"})
        with patch("builtins.input", side_effect=["f", "f S023-EN", "", "c", "/S023-JA", "1"]):
            index = effects.choose(songs, saved.library, saved)
        self.assertEqual(songs[index]["id"], "s023-ja")
        self.assertFalse(self.reload().library.favorites)

    @patch("effects.keyboard")
    @patch("builtins.print")
    def test_filtered_queue(self, output, keyboard):
        backend = Mock()
        backend.return_value.position.return_value = 1
        history = self.reload()
        history.library.favorites = {"s023-en", "s024-en", "s023-ja"}
        for mode in ("全部循環", "隨機播放"):
            history.playback = effects.Playback(mode=mode)
            history.library.only = False
            keyboard.return_value.__enter__.return_value = iter("npq").__next__
            with patch("builtins.input", side_effect=["l en", "f", "1"]):
                effects.run(list(self.songs.values()), None, backend, 0, 0, history)
            self.assertEqual([c.args[0].stem for c in backend.call_args_list],
                             ["s023-en", "s024-en", "s023-en"])
            backend.reset_mock()
        saved = self.reload()
        with patch("builtins.input", return_value=""):
            saved.prompt(self.songs)
        self.assertTrue(saved.library.only)

    @patch("effects.time.sleep")
    @patch("effects.keyboard")
    @patch("builtins.print")
    def test_live_favorite(self, output, keyboard, sleep):
        backend = Mock()
        backend.return_value.position.return_value = 1
        keyboard.return_value.__enter__.return_value = iter("fq").__next__
        effects.run(list(self.songs.values()), 0, backend, 0, 0, self.reload())
        saved = self.reload()
        self.assertEqual(saved.library.favorites, {"s023"})
        saved.library.only = True
        keyboard.return_value.__enter__.return_value = iter("f").__next__
        with patch("builtins.input", return_value="q"):
            effects.run(list(self.songs.values()), 0, backend, 0, 0, saved)
        self.assertFalse(self.reload().library.favorites)
        self.assertEqual(backend.call_count, 2)

    @patch("builtins.print")
    @patch("builtins.input", side_effect=["1", "b", "9", "ja", "最瞎結婚理由", "4"])
    def test_title_then_language(self, prompt, output):
        songs = list(self.songs.values())
        self.assertEqual(songs[effects.choose(songs)]["id"], "s104")
        self.assertEqual(songs[effects.choose(songs)]["id"], "s029-yue")

    @patch("builtins.print")
    def test_cache(self, output):
        songs = list(self.songs.values())[:2]
        with patch.object(effects.Path, "home", return_value=self.path.parent):
            self.assertEqual(effects.download(songs, {"s023"}, "favorites"), 0)
            cache = effects.AudioCache()
            first, second = [cache.target(s["audio"]) for s in songs]
            self.assertTrue(first.exists())
            self.assertFalse(second.exists())
            first.write_bytes(b"broken")
            self.assertEqual(effects.download(songs, set(), "all"), 0)
            self.assertEqual(effects.checksum(first), first.stem)
            self.assertTrue(second.exists())
            with patch("builtins.input", side_effect=["n", "y", "y"]):
                effects.manage_cache(songs, "clear")
                self.assertTrue(first.exists())
                effects.manage_cache(songs, "s023")
                self.assertFalse(first.exists())
                self.assertTrue(second.exists())
                effects.manage_cache(songs, "clear")
                self.assertFalse(second.exists())

    @patch("builtins.print")
    @patch("effects.urllib.request.urlopen")
    def test_download_retry(self, request, output):
        import io
        import json
        root = self.path.parent
        root.mkdir()
        data = b"test"
        digest = effects.hashlib.sha256(data).hexdigest()
        (root / "audio.json").write_text(json.dumps({"revision":"test","hashes":{"test.mp3":digest}}))
        response = io.BytesIO(data)
        response.headers = {}
        request.side_effect = [OSError("offline"), response]
        with patch("effects.ROOT", root), patch.object(effects.Path, "home", return_value=root):
            with self.assertRaises(OSError):
                effects.audio_path("test.mp3")
            for _ in range(2):
                self.assertEqual(effects.audio_path("test.mp3").read_bytes(), data)
            self.assertEqual(request.call_count, 2)

    @patch("effects.keyboard")
    @patch("builtins.print")
    def test_language_queue_and_restart(self, output, keyboard):
        songs = list(self.songs.values())
        for language in ("zh", "en", "ja", "yue"):
            expected = [s["id"] for s in songs if s["lang"] == language]
            for mode in ("全部循環", "隨機播放"):
                history = self.reload()
                history.playback = effects.Playback(mode=mode)
                backend = Mock()
                with patch("builtins.input", side_effect=["9", language]), patch(
                        "effects.display", side_effect=[None] * 9 + ["q"]):
                    effects.run(songs, None, backend, 0, 0, history)
                played = [c.args[0].stem for c in backend.call_args_list]
                self.assertCountEqual(played[:9], expected)
                self.assertIn(played[9], expected)
                if mode == "全部循環":
                    self.assertEqual(played, [expected[-1]] + expected)
                saved = self.reload()
                with patch("builtins.input", side_effect=["1", ""]):
                    index = effects.choose(songs, saved.library, saved)
                self.assertEqual(songs[index]["lang"], language)

    def test_legacy_language(self):
        self.path.parent.mkdir()
        self.path.write_text('{"song":"s105"}', encoding="utf8")
        self.assertEqual(self.reload().library.preferred, "yue")
        self.assertEqual(self.reload().playback.lyric_mode, "both")

    def test_invalid_lyric_mode(self):
        self.path.parent.mkdir()
        self.path.write_text('{"lyric_mode":[],"volume":35}', encoding="utf8")
        self.assertEqual(self.reload().playback, effects.Playback(volume=35))

    @patch("effects.sys.platform", "darwin")
    @patch("effects.MacPlayer")
    @patch("effects.keyboard")
    @patch("effects.screen")
    @patch("builtins.print")
    def test_lyrics_flag_overrides_history(self, output, screen, keyboard, backend):
        screen.return_value.__enter__.return_value = False
        backend.return_value.position.return_value = 12.5
        keyboard.return_value.__enter__.return_value = lambda: "q"
        with patch.object(effects.Path, "home", return_value=self.path.parent):
            for mode in ("zh", "original", "both"):
                with patch("sys.argv", ["effects", "s105", "--lyrics", mode]):
                    effects.main()
                saved = effects.History(self.path.parent / ".effects/playback.json")
                saved.load(self.songs)
                self.assertEqual(saved.playback.lyric_mode, mode)
                self.assertEqual((saved.song, saved.position), ("s105", 12.5))

    @patch("effects.time.sleep")
    @patch("effects.screen")
    @patch("effects.keyboard")
    @patch("builtins.print")
    def test_lyrics_across_language_switch_and_restart(self, output, keyboard, screen, sleep):
        backend = Mock()
        screen.return_value.__enter__.return_value = True
        backend.return_value.position.return_value = 12
        keyboard.return_value.__enter__.return_value = iter(
            ["l", "l", "1", "l", "4", None, "q"]).__next__
        songs = list(self.songs.values())
        effects.run(songs, 33, backend, 12, 0, self.reload())
        views = [c.args[0] for c in output.call_args_list]
        self.assertIn("Lucky cat Bu Bu", views[0])
        self.assertNotIn("今日為你送上祝福", views[0])
        self.assertIn("今日為你送上祝福", views[1])
        self.assertNotIn("Lucky cat Bu Bu", views[1])
        self.assertNotIn("L 切換歌詞", views[2])
        self.assertIn("招財喵布布送來祝福滿滿", views[3])
        self.assertNotIn("送嚟", views[3])
        saved = self.reload()
        self.assertEqual((saved.song, saved.playback.lyric_mode), ("s105", "zh"))
        self.assertEqual(backend.return_value.play.call_count, 3)

    def test_switch_timing(self):
        data = {s["id"]: effects.assignment(s["src"])["lines"] for s in self.songs.values()}
        for src in self.songs.values():
            for dst in self.songs.values():
                if src["baseId"] != dst["baseId"]:
                    continue
                a, b = data[src["id"]], data[dst["id"]]
                for i, line in enumerate(a):
                    pos = line["t"] + line["d"] / 2
                    mapped = effects.translate_position(pos, a, src["dur"], b, dst["dur"])
                    j = round(i * (len(b)-1) / (len(a)-1))
                    self.assertIs(effects.current(b, mapped), b[j], (src["id"], dst["id"], i))

    @patch("effects.time.sleep")
    @patch("effects.keyboard")
    @patch("builtins.print")
    def test_switch_paused(self, output, keyboard, sleep):
        songs = list(self.songs.values())
        backend = Mock()
        backend.return_value.position.return_value = 12
        backend.return_value.elapsed_seconds.return_value = 12
        keyboard.return_value.__enter__.return_value = iter([" ", "2", None, "q"]).__next__
        effects.run(songs, 0, backend, 0, 0, self.reload())
        backend.return_value.play.assert_called_once_with(0)
        saved = self.reload()
        self.assertEqual((saved.song, saved.library.preferred), ("s023-en", "en"))
        lines = effects.assignment(self.songs[saved.song]["src"])["lines"]
        self.assertIn(effects.current(lines, saved.position)["text"], str(output.call_args_list))

    @patch("effects.keyboard")
    @patch("builtins.print")
    def test_switch_queue(self, output, keyboard):
        history = self.reload()
        history.library.lang = "zh"
        backend = Mock()
        backend.return_value.position.return_value = 12
        keyboard.return_value.__enter__.return_value = iter("2341" + "3nq").__next__
        songs = list(self.songs.values())
        effects.run(songs, 32, backend, 0, 0, history)
        self.assertEqual([c.args[0].stem for c in backend.call_args_list],
                         ["s102", "s103", "s104", "s105", "s102", "s104", "s023-ja"])
        self.assertEqual(self.reload().library.preferred, "ja")

    @patch("effects.keyboard")
    @patch("builtins.print")
    def test_switch_offline(self, output, keyboard):
        backend = Mock()
        backend.return_value.position.return_value = 12
        keyboard.return_value.__enter__.return_value = iter("2q").__next__
        with patch("effects.audio_path", side_effect=["original", OSError(), "original"]):
            effects.run(list(self.songs.values()), 0, backend, 0, 0, self.reload())
        backend.return_value.play.assert_called_with(12)
        self.assertEqual(self.reload().song, "s023")
