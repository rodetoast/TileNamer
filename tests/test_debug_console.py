import json
import os
from pathlib import Path
import subprocess
import sys

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]


def test_debug_cli_uses_real_window_preview_and_capture(tmp_path):
    source = tmp_path / "sheet with spaces.png"
    screenshot = tmp_path / "preview.png"
    Image.new("RGBA", (64, 32), (17, 40, 60, 255)).save(source)
    commands = [
        f"load {source}", "status", "grid image", "preview Solid", f"capture-preview {screenshot}",
        f"capture-preview {screenshot}", "status",
    ]
    process = subprocess.run(
        [sys.executable, str(ROOT / "main.py"),
         *(argument for command in commands for argument in ("--debug-command", command))],
        env={**os.environ, "QT_QPA_PLATFORM": "offscreen"}, capture_output=True, text=True, timeout=30,
    )
    assert process.returncode == 1, process.stderr
    rows = list(map(json.loads, process.stdout.splitlines()))
    assert len(rows) == 6, rows
    loaded, status, grid, preview, captured, rejected = rows
    assert loaded["image_size"] == status["image_size"] == [64, 32]
    assert grid["grid"]["mode"] == "image"
    assert preview["ok"] and preview["family"] == "Solid" and preview["cells"] > 0
    assert captured["ok"] and not rejected["ok"]
    assert str(tmp_path) not in process.stdout
    with Image.open(screenshot) as actual:
        assert list(actual.size) == captured["size"]
