from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import time
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from .grid import GridReference
from .grid_detection import CelMetadata, detect_layer_grid

RASTER_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tif", ".tiff"}
ASEPRITE_EXTENSIONS = {".ase", ".aseprite"}
SUPPORTED_EXTENSIONS = RASTER_EXTENSIONS | ASEPRITE_EXTENSIONS


class AsepriteLoadError(RuntimeError):
    def __init__(self, code: str, reason: str, action: str, *, stage: str,
                 returncode: int | None = None, png: bool = False, metadata: bool = False,
                 stdout: str = "", stderr: str = "", script_error: str = "",
                 elapsed_ms: int | None = None):
        super().__init__(f"Aseprite 불러오기 실패 · {reason}")
        self.action = action
        self.info = {
            "code": code, "stage": stage, "returncode": returncode,
            "png_created": png, "json_created": metadata, "elapsed_ms": elapsed_ms,
            "stdout_present": bool(stdout.strip()), "stderr_present": bool(stderr.strip()),
        }
        self.detail = "\n".join((
            *(f"{key}: {value if value is not None else '확인 불가'}"
              for key, value in self.info.items()),
            f"Lua: {script_error.strip()[-3000:] or '(출력 없음)'}",
            f"stdout: {stdout.strip()[-3000:] or '(출력 없음)'}",
            f"stderr: {stderr.strip()[-3000:] or '(출력 없음)'}",
        ))


@dataclass(frozen=True)
class AsepriteLayer:
    identity: str
    name: str
    kind: str
    visible: bool
    children: tuple["AsepriteLayer", ...] = ()
    uuid: str = ""
    cel_x: int | None = None
    cel_y: int | None = None
    grid_origin_x: int | None = None
    grid_origin_y: int | None = None
    grid_width: int | None = None
    grid_height: int | None = None
    stack_index: int = 0
    cels: tuple[CelMetadata, ...] = ()
    grid_confidence: str = "low"
    grid_detection_method: str = "unavailable"
    grid_detection_score: float = 0.0


@dataclass(frozen=True)
class LoadedSource:
    image: Image.Image
    layers: tuple[AsepriteLayer, ...] = ()
    layer_visibility: dict[str, bool] | None = None
    document_grid: GridReference | None = None


def find_aseprite() -> Path | None:
    override = os.environ.get("ASEPRITE_PATH")
    candidates: list[Path] = []
    if override:
        candidates.append(Path(override))
    command = shutil.which("aseprite") or shutil.which("Aseprite.exe")
    if command:
        candidates.append(Path(command))
    for base in filter(None, (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"))):
        root = Path(base)
        candidates.extend(
            (
                root / "Aseprite" / "Aseprite.exe",
                root / "Steam" / "steamapps" / "common" / "Aseprite" / "Aseprite.exe",
            )
        )
    local = os.environ.get("LOCALAPPDATA")
    if local:
        candidates.append(Path(local) / "Programs" / "Aseprite" / "Aseprite.exe")
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()
    return None


ASEPRITE_LAYER_SCRIPT = r'''
local function status(stage, detail)
  local marker = assert(io.open(app.params["status"], "w"))
  marker:write(stage, "\n", detail or "")
  marker:close()
end

local stage = "document"
local function run()
status(stage)
local source = app.activeSprite
if source == nil then error("Aseprite document is not open") end

local function escape_json(value)
  value = string.gsub(value, "\\", "\\\\")
  value = string.gsub(value, '"', '\\"')
  value = string.gsub(value, '[%z\1-\31]', function(c)
    return string.format("\\u%04x", string.byte(c))
  end)
  return value
end

local requested = {}
for identity, visible in string.gmatch(app.params["visibility"] or "", "([^|=]+)=([01])") do
  requested[identity] = visible == "1"
end

local alignment = {}
for identity, x, y in string.gmatch(app.params["alignment"] or "", "([^|=]+)=(-?%d+),(-?%d+)") do
  alignment[identity] = { x=tonumber(x), y=tonumber(y) }
end

local stack_index = 0
local function layer_json(layers, prefix)
  local result = {}
  for index, layer in ipairs(layers) do
    stack_index = stack_index + 1
    local identity = prefix == "" and tostring(index) or prefix .. "/" .. tostring(index)
    if requested[identity] ~= nil then layer.isVisible = requested[identity] end
    local kind = "image"
    if layer.isGroup then kind = "group" elseif layer.isTilemap then kind = "tilemap" end
    local children = "[]"
    if layer.isGroup then children = layer_json(layer.layers, identity) end
    local cels = {}
    local cel_x = "null"
    local cel_y = "null"
    for frame_index, frame in ipairs(source.frames) do
      local cel = not layer.isGroup and layer:cel(frame) or nil
      if cel ~= nil then
        if cel_x == "null" then
          cel_x = tostring(cel.position.x)
          cel_y = tostring(cel.position.y)
        end
        local image_file = ""
        if kind == "image" and app.params["cel_dir"] ~= nil then
          image_file = "layer_" .. string.gsub(identity, "/", "_") ..
            "_frame_" .. tostring(frame_index - 1) .. ".png"
          cel.image:saveAs(app.params["cel_dir"] .. "/" .. image_file)
        end
        table.insert(cels,
          '{"frame_index":' .. tostring(frame_index - 1) ..
          ',"x":' .. tostring(cel.position.x) .. ',"y":' .. tostring(cel.position.y) ..
          ',"width":' .. tostring(cel.bounds.width) ..
          ',"height":' .. tostring(cel.bounds.height) ..
          ',"image_width":' .. tostring(cel.image.width) ..
          ',"image_height":' .. tostring(cel.image.height) ..
          ',"opacity":' .. tostring(cel.opacity) ..
          ',"image_file":"' .. escape_json(image_file) .. '"}')
      end
    end
    local grid_x = "null"
    local grid_y = "null"
    local grid_width = "null"
    local grid_height = "null"
    if layer.isTilemap and layer.tileset ~= nil then
      local grid = layer.tileset.grid
      grid_x = tostring(grid.origin.x)
      grid_y = tostring(grid.origin.y)
      grid_width = tostring(grid.tileSize.width)
      grid_height = tostring(grid.tileSize.height)
    end
    local correction = alignment[identity]
    if correction ~= nil and not layer.isGroup then
      for _, frame in ipairs(source.frames) do
        local corrected_cel = layer:cel(frame)
        if corrected_cel ~= nil then
          corrected_cel.position = Point(
            corrected_cel.position.x - correction.x,
            corrected_cel.position.y - correction.y
          )
        end
      end
    end
    table.insert(result,
      '{"identity":"' .. identity .. '","name":"' .. escape_json(layer.name) ..
      '","kind":"' .. kind .. '","visible":' .. tostring(layer.isVisible) ..
      ',"uuid":"' .. escape_json(tostring(layer.uuid or "")) ..
      '","stack_index":' .. tostring(stack_index) ..
      ',"cel_x":' .. cel_x .. ',"cel_y":' .. cel_y ..
      ',"cels":[' .. table.concat(cels, ",") .. ']' ..
      ',"grid_origin_x":' .. grid_x .. ',"grid_origin_y":' .. grid_y ..
      ',"grid_width":' .. grid_width .. ',"grid_height":' .. grid_height ..
      ',"children":' .. children .. '}')
  end
  return "[" .. table.concat(result, ",") .. "]"
end

stage = "layers"
status(stage)
local grid = source.gridBounds
local layers = layer_json(source.layers, "")
stage = "metadata"
status(stage)
local metadata = assert(io.open(app.params["metadata"], "w"))
assert(metadata:write('{"canvas":{"width":' .. tostring(source.width) ..
  ',"height":' .. tostring(source.height) .. '},"document_grid":{"x":' .. tostring(grid.x) ..
  ',"y":' .. tostring(grid.y) .. ',"width":' .. tostring(grid.width) ..
  ',"height":' .. tostring(grid.height) .. '},"layers":' .. layers .. '}'))
assert(metadata:close())
stage = "render"
status(stage)
-- saveCopyAs exports every frame even when activeFrame is set.
-- Metadata has already been captured from the entire document. Trim only
-- the batch process's in-memory sprite before saving a PNG copy.
app.transaction(function()
  for index = #source.frames, 2, -1 do
    source:deleteFrame(source.frames[index])
  end
end)
source:saveCopyAs(app.params["output"])
status("complete")
end

local ok, failure = xpcall(run, function(message) return tostring(message) end)
if not ok then
  status(stage .. "_failed", failure)
  error(failure)
end
'''


def _coerce_layer(
    payload: dict,
    canvas_size: tuple[int, int] = (0, 0),
    document_origin: tuple[int, int] | None = None,
    cel_dir: Path | None = None,
) -> AsepriteLayer:
    cels = tuple(
        CelMetadata(
            int(cel.get("frame_index", 0)), int(cel.get("x", 0)), int(cel.get("y", 0)),
            int(cel.get("width", cel.get("image_width", 0))),
            int(cel.get("height", cel.get("image_height", 0))),
            int(cel.get("opacity", 255)),
        )
        for cel in payload.get("cels", [])
    )
    images: list[Image.Image] = []
    if cel_dir is not None:
        for cel in payload.get("cels", []):
            filename = str(cel.get("image_file", ""))
            if not filename:
                continue
            path = cel_dir / filename
            if path.is_file():
                with Image.open(path) as image:
                    images.append(image.convert("RGBA").copy())
    raw_grid_x = int(payload["grid_origin_x"]) if payload.get("grid_origin_x") is not None else None
    raw_grid_y = int(payload["grid_origin_y"]) if payload.get("grid_origin_y") is not None else None
    detection = detect_layer_grid(
        str(payload.get("kind", "image")), cels, canvas_size,
        tileset_origin=(raw_grid_x or 0, raw_grid_y or 0) if raw_grid_x is not None else None,
        layer_images=tuple(images), document_origin=document_origin,
    )
    return AsepriteLayer(
        identity=str(payload["identity"]),
        name=str(payload["name"]),
        kind=str(payload.get("kind", "image")),
        visible=bool(payload.get("visible", True)),
        children=tuple(
            _coerce_layer(child, canvas_size, document_origin, cel_dir)
            for child in payload.get("children", [])
        ),
        uuid=str(payload.get("uuid", "")),
        cel_x=int(payload["cel_x"]) if payload.get("cel_x") is not None else None,
        cel_y=int(payload["cel_y"]) if payload.get("cel_y") is not None else None,
        grid_origin_x=detection.origin_x,
        grid_origin_y=detection.origin_y,
        grid_width=int(payload["grid_width"]) if payload.get("grid_width") is not None else None,
        grid_height=int(payload["grid_height"]) if payload.get("grid_height") is not None else None,
        stack_index=int(payload.get("stack_index", 0)),
        cels=cels,
        grid_confidence=detection.confidence,
        grid_detection_method=detection.method,
        grid_detection_score=detection.score,
    )


def _flatten_visibility(layers: tuple[AsepriteLayer, ...]) -> dict[str, bool]:
    result: dict[str, bool] = {}

    def visit(layer: AsepriteLayer) -> None:
        result[layer.identity] = layer.visible
        for child in layer.children:
            visit(child)

    for layer in layers:
        visit(layer)
    return result


def render_aseprite_document(
    source_path: str | Path,
    visibility: dict[str, bool] | None = None,
    executable: Path | None = None,
    alignment_offsets: dict[str, tuple[int, int]] | None = None,
) -> LoadedSource:
    aseprite = executable or find_aseprite()
    if aseprite is None:
        raise AsepriteLoadError("HOST_NOT_FOUND", "Aseprite.exe를 찾지 못했습니다.",
                                "Aseprite 설치 또는 ASEPRITE_PATH를 확인하세요.", stage="host")
    source = Path(source_path).resolve()
    started = time.monotonic()
    with ExitStack() as workspace:
        try:
            temp_root = Path(workspace.enter_context(tempfile.TemporaryDirectory(prefix="tilenamer-")))
            cel_dir = temp_root / "cels"
            cel_dir.mkdir()
            script = temp_root / "render-layers.lua"
            script.write_text(ASEPRITE_LAYER_SCRIPT, encoding="utf-8")
        except OSError as error:
            raise AsepriteLoadError(
                "TEMP_SETUP", "렌더링 임시 폴더 또는 Lua 파일을 준비할 수 없습니다.",
                "임시 폴더의 쓰기 권한과 디스크 여유 공간을 확인하세요.", stage="prepare",
            ) from error
        output = temp_root / "first-frame.png"
        metadata = temp_root / "layers.json"
        marker = temp_root / "status.txt"
        encoded_visibility = "|".join(
            f"{identity}={1 if visible else 0}"
            for identity, visible in sorted((visibility or {}).items())
        )
        encoded_alignment = "|".join(
            f"{identity}={offset[0]},{offset[1]}"
            for identity, offset in sorted((alignment_offsets or {}).items())
            if offset != (0, 0)
        )
        command = [
            str(aseprite), "--batch", str(source),
            "--script-param", f"output={output}",
            "--script-param", f"metadata={metadata}",
            "--script-param", f"visibility={encoded_visibility}",
            "--script-param", f"alignment={encoded_alignment}",
            "--script-param", f"cel_dir={cel_dir}",
            "--script-param", f"status={marker}",
            "--script", str(script),
        ]
        result = None
        lua_failures = {
            "document_failed": "문서 열기", "layers_failed": "레이어·셀 분석",
            "metadata_failed": "레이어 JSON 저장", "render_failed": "첫 프레임 렌더",
        }
        lua_stages = {"document", "layers", "metadata", "render", "complete", *lua_failures}

        def marker_status():
            try:
                with marker.open("rb") as file:
                    raw = file.read(8192).decode("utf-8", "replace")
            except OSError:
                return "before_script", ""
            step, _, detail = raw.partition("\n")
            step = step.strip()
            return (step if step in lua_stages else "unknown_script_step"), detail

        def failure(code, reason, action, stage=None, timeout=None):
            step, detail = marker_status()
            streams = result or timeout

            def stream(name):
                value = getattr(streams, name, None) or ""
                return value.decode("utf-8", "replace") if isinstance(value, bytes) else value
            return AsepriteLoadError(
                code, reason, action, stage=stage or step,
                returncode=result.returncode if result else None, png=output.is_file(),
                metadata=metadata.is_file(), stdout=stream("stdout"), stderr=stream("stderr"),
                script_error=detail, elapsed_ms=round((time.monotonic() - started) * 1000),
            )

        try:
            result = subprocess.run(command, capture_output=True, encoding="utf-8",
                                    errors="replace", timeout=120,
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except subprocess.TimeoutExpired as error:
            raise failure("HOST_TIMEOUT", "120초 안에 처리를 끝내지 못했습니다.",
                          "프레임·레이어 수를 확인하고 Aseprite에서 파일이 열리는지 확인하세요.",
                          timeout=error) from error
        except OSError as error:
            raise failure("HOST_START", "Aseprite 프로세스를 시작할 수 없습니다.",
                          "설치 경로와 실행 권한을 확인하세요.", "launch") from error
        step, _ = marker_status()
        advice = "Aseprite에서 원본을 직접 열어 확인하고, 문제가 계속되면 상세 오류를 복사하세요."
        if step in lua_failures:
            raise failure("LUA_FAILED", f"{lua_failures[step]} 단계에서 실패했습니다.", advice)
        if result.returncode != 0:
            raise failure("HOST_EXIT", f"Aseprite가 오류 종료했습니다 ({result.returncode}).", advice)
        if not output.is_file() or not metadata.is_file():
            reason = ("Lua 시작 기록과 필요한 출력이 없습니다." if step == "before_script" else
                      "Aseprite가 필요한 PNG 또는 레이어 JSON을 생성하지 않았습니다.")
            raise failure("OUTPUT_MISSING", reason, advice)
        try:
            payload = json.loads(metadata.read_text(encoding="utf-8"))
            if not isinstance(payload["layers"], list):
                raise ValueError("layers must be a list")
            layers, document_grid = _decode_metadata(payload, cel_dir)
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
            raise failure("METADATA_INVALID", "레이어 JSON 또는 셀 데이터를 읽을 수 없습니다.",
                          advice, "decode_metadata") from error
        try:
            with Image.open(output) as rendered:
                image = rendered.convert("RGBA").copy()
        except (OSError, ValueError) as error:
            raise failure("PNG_INVALID", "생성된 첫 프레임 PNG를 읽을 수 없습니다.",
                          advice, "decode_png") from error
        return LoadedSource(image, layers, _flatten_visibility(layers), document_grid)


def _decode_metadata(payload: dict, cel_dir: Path) -> tuple[tuple[AsepriteLayer, ...], GridReference]:
    document = payload.get("document_grid") or {}
    document_grid = GridReference(
        int(document.get("width", 32)), int(document.get("height", 32)),
        int(document.get("x", 0)), int(document.get("y", 0)), "document",
    )
    canvas = payload.get("canvas") or {}
    canvas_size = (int(canvas.get("width", 0)), int(canvas.get("height", 0)))
    document_origin = None
    if (document_grid.cell_width, document_grid.cell_height) == (32, 32):
        document_origin = (document_grid.origin_x, document_grid.origin_y)
    layers = tuple(
        _coerce_layer(layer, canvas_size, document_origin, cel_dir)
        for layer in payload["layers"]
    )
    return layers, document_grid


def render_aseprite_first_frame(source_path: str | Path, executable: Path | None = None) -> Image.Image:
    return render_aseprite_document(source_path, executable=executable).image


def load_source_document(
    path: str | Path,
    layer_visibility: dict[str, bool] | None = None,
    alignment_offsets: dict[str, tuple[int, int]] | None = None,
) -> LoadedSource:
    source = Path(path)
    suffix = source.suffix.lower()
    if suffix in ASEPRITE_EXTENSIONS:
        return render_aseprite_document(
            source, layer_visibility, alignment_offsets=alignment_offsets
        )
    if suffix not in RASTER_EXTENSIONS:
        raise ValueError(f"지원하지 않는 이미지 형식: {suffix}")
    with Image.open(source) as image:
        return LoadedSource(image.convert("RGBA").copy(), (), {})


def load_source_image(path: str | Path) -> Image.Image:
    return load_source_document(path).image
