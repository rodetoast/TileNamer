from pathlib import Path
import struct
import subprocess
import zlib

from PIL import Image
import pytest

from tilenamer.image_loader import (
    AsepriteLoadError, find_aseprite, load_source_image, render_aseprite_document,
)


def test_png_and_jpg_loading(tmp_path: Path) -> None:
    png = tmp_path / "source.png"
    jpg = tmp_path / "source.jpg"
    Image.new("RGBA", (33, 35), (1, 2, 3, 4)).save(png)
    Image.new("RGB", (32, 32), (5, 6, 7)).save(jpg)
    assert load_source_image(png).mode == "RGBA"
    assert load_source_image(jpg).size == (32, 32)


@pytest.mark.parametrize(("scenario", "code", "stage"), [
    ("start", "HOST_START", "launch"),
    ("exit", "HOST_EXIT", "before_script"),
    ("timeout", "HOST_TIMEOUT", "before_script"),
    ("lua", "LUA_FAILED", "layers_failed"),
    ("numbered", "OUTPUT_MISSING", "complete"),
    ("json", "METADATA_INVALID", "decode_metadata"),
    ("png", "PNG_INVALID", "decode_png"),
])
def test_aseprite_failure_distinguishes_process_lua_and_outputs(tmp_path, monkeypatch, scenario, code, stage):
    def run(command, **kwargs):
        if scenario == "start":
            raise PermissionError(13, "cannot start")
        if scenario == "timeout":
            raise subprocess.TimeoutExpired(command, 120, stderr=b"partial stderr")
        parameters = dict(value.split("=", 1) for value in command if "=" in value)
        png = Path(parameters["output"])
        if scenario in ("numbered", "json", "png", "lua"):
            Path(parameters["status"]).write_text(
                "layers_failed\nsynthetic Lua error" if scenario == "lua" else "complete\n",
                encoding="utf-8",
            )
        if scenario in ("numbered", "json", "png"):
            Path(parameters["metadata"]).write_text(
                "{invalid" if scenario == "json" else '{"layers": []}', encoding="utf-8",
            )
        if scenario == "numbered":
            png.with_name("first-frame1.png").touch()
        elif scenario in ("json", "png"):
            png.write_bytes(b"invalid PNG")
        return subprocess.CompletedProcess(command, 7 if scenario == "exit" else 0,
                                           stdout="", stderr="")

    monkeypatch.setattr("tilenamer.image_loader.subprocess.run", run)
    with pytest.raises(AsepriteLoadError) as failure:
        render_aseprite_document(tmp_path / "source.aseprite", executable=tmp_path / "Aseprite.exe")
    error = failure.value
    assert error.info["code"] == code and error.info["stage"] == stage
    assert error.info["png_created"] == (scenario in ("json", "png"))
    assert error.info["json_created"] == (scenario in ("numbered", "json", "png"))
    assert error.info["returncode"] == {"start": None, "timeout": None, "exit": 7}.get(scenario, 0)
    assert error.action and "Aseprite" in str(error)
    if scenario in ("lua", "timeout"):
        assert {"lua": "synthetic Lua error", "timeout": "partial stderr"}[scenario] in error.detail


def test_real_aseprite_multiframe_keeps_metadata_and_returns_first_frame(tmp_path):
    executable = find_aseprite()
    if executable is None:
        pytest.skip("Aseprite CLI is not installed")

    def chunk(kind, data):
        return struct.pack("<IH", len(data) + 6, kind) + data

    def frame(*chunks):
        return struct.pack("<IHH8x", 16 + sum(map(len, chunks)), 0xF1FA, len(chunks)) + b"".join(chunks)

    def cel(pixel):
        header = struct.pack("<HhhBH7xHH", 0, 0, 0, 255, 2, 32, 32)
        return chunk(0x2005, header + zlib.compress(bytes(pixel) * 1024))

    layer = chunk(0x2004, struct.pack("<HHHHHHB3xH", 3, 0, 0, 0, 0, 0, 255, 3) + b"Ink")
    first_pixel = (20, 60, 100, 255)
    frames = frame(layer, cel(first_pixel)) + frame(cel((80, 120, 160, 255)))
    header = bytearray(128)
    struct.pack_into("<IHHHHHI", header, 0, len(frames) + 128, 0xA5E0, 2, 32, 32, 32, 1)
    struct.pack_into("<BBhhHH", header, 34, 1, 1, 0, 0, 32, 32)
    original = header + frames
    source = tmp_path / "two frames.aseprite"
    source.write_bytes(original)

    loaded = render_aseprite_document(source, executable=executable)

    assert loaded.image.tobytes() == bytes(first_pixel) * 1024
    assert [cel.frame_index for cel in loaded.layers[0].cels] == [0, 1]
    assert source.read_bytes() == original
