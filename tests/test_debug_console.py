import json
import os
from pathlib import Path
import subprocess
import sys

from PIL import Image
from tilenamer.model import AssetAssignment, AssignmentModel
from tilenamer.project import TileProject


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


def test_preview_cell_reads_actual_project_and_resolver(tmp_path):
    source = tmp_path / "sheet.png"
    Image.new("RGBA", (192, 32), (17, 40, 60, 255)).save(source)
    project = tmp_path / "fixture.tilenamer.json"
    model = AssignmentModel({
        "Solid_RightTopBridge": [AssetAssignment("Solid_RightTopBridge", 0, 0, 2, 1)],
        "Solid_Left": [(2, 0)],
        "Wall_Inner": [(3, 0)],
        "Platform_Center": [AssetAssignment("Platform_Center", 4, 0, 2, 1)],
    })
    TileProject(str(source), 32, model).save(project)
    original = project.read_bytes()
    commands = [f"load-project {project}", "preview Solid", "preview-cell 2 0",
                "preview-cell 5 0", "preview-cell 5 2", "preview-cell 3 0",
                "preview-cell 2 1", "preview-cell 0 0", "preview Wall",
                "preview-cell 10 1", "preview-cell 99 0"]
    process = subprocess.run(
        [sys.executable, str(ROOT / "main.py"),
         *(argument for command in commands for argument in ("--debug-command", command))],
        env={**os.environ, "QT_QPA_PLATFORM": "offscreen"}, capture_output=True, text=True, timeout=30,
    )
    assert process.returncode == 1, process.stderr
    rows = list(map(json.loads, process.stdout.splitlines()))
    assert len(rows) == len(commands), rows
    assert rows[0]["assignments"] == 4 and project.read_bytes() == original
    companion, optional, fallback, no_fit, outside, missing = rows[2:8]
    assert companion["status"] == "MULTICELL_OCCUPIED"
    assert companion["required_role"] == "Platform_Center"
    assert companion["rendered_role"] == "Solid_RightTopBridge"
    assert companion["anchor"] == [1, 0] and companion["occupied_cells"] == [[1, 0], [2, 0]]
    assert optional["status"] == "OPTIONAL_ABSENT" and not optional["direct_registered"]
    assert fallback["status"] == "ALLOWED_FALLBACK" and fallback["fallback_reason"]
    assert no_fit["status"] == "NO_FIT_CANDIDATE" and no_fit["direct_candidates"][0]["size"] == [2, 1]
    assert outside["status"] == "OUTSIDE_PATTERN"
    assert missing["status"] == "MISSING" and missing["occupied_cells"] == []
    assert rows[9]["status"] == "WARNING_FALLBACK" and rows[9]["rendered_role"] == "Wall_Inner"
    assert not rows[10]["ok"] and str(tmp_path) not in process.stdout
