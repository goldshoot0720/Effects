"""Build the installable archive without npm lifecycle scripts."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

CLI = Path(__file__).resolve().parent
ROOT = CLI.parent


def build():
    revision = subprocess.check_output(
        ["git", "log", "-1", "--format=%H", "--", "audio"], cwd=ROOT, text=True
    ).strip()
    if not revision or subprocess.check_output(["git", "status", "--porcelain", "--", "audio"], cwd=ROOT):
        raise SystemExit("Commit audio changes before packaging")
    songs = json.loads((ROOT / "data/songs.js").read_text(encoding="utf8").split("=", 1)[1].strip().rstrip(";"))
    with tempfile.TemporaryDirectory() as folder:
        stage = Path(folder)
        for file in [CLI / "effects.js", CLI / "package.json", ROOT / "effects.py"]:
            shutil.copy2(file, stage)
        (stage / "data/song").mkdir(parents=True)
        shutil.copy2(ROOT / "data/songs.js", stage / "data")
        shutil.copy2(ROOT / "data/cli_yue_zh.json", stage / "data")
        hashes = {}
        for song in songs:
            shutil.copy2(ROOT / song["src"], stage / song["src"])
            hashes[song["audio"]] = hashlib.sha256((ROOT / song["audio"]).read_bytes()).hexdigest()
        (stage / "audio.json").write_text(json.dumps(dict(revision=revision, hashes=hashes)), encoding="utf8")
        subprocess.run([shutil.which("npm"), "pack", "--cache", str(stage / ".npm"), "--ignore-scripts", "--pack-destination", str(CLI)],
                       cwd=stage, check=True)


if __name__ == "__main__":
    build()
