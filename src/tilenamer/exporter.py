from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import stat
from tempfile import mkdtemp

from PIL import Image

from .config import CategoryRule
from .grid import GridReference
from .model import AssetAssignment, AssignmentModel, TileCoord


@dataclass(frozen=True)
class ExportItem:
    category: str
    assignment: AssetAssignment
    output_path: Path

    @property
    def coord(self) -> TileCoord:
        return self.assignment.origin


def effective_output_directory(
    output_root: str | Path, rules: list[CategoryRule],
) -> Path:
    """Return the folder that directly contains exported PNG files.

    TileNamer's current category configuration uses one shared subfolder. If a
    future configuration uses several folders, the base itself is the only
    truthful common destination.
    """
    root = Path(output_root)
    subfolders = {rule.subfolder for rule in rules if rule.subfolder}
    return root / next(iter(subfolders)) if len(subfolders) == 1 else root


def output_asset_count(model: AssignmentModel) -> int:
    return sum(1 for _ in model.all_assets())


def build_export_plan(output_root: str | Path, model: AssignmentModel,
                      rules: list[CategoryRule], category: str | None = None) -> list[ExportItem]:
    root = Path(output_root)
    by_name = {rule.name: rule for rule in rules}
    selected = [category] if category else list(model.assignments)
    plan: list[ExportItem] = []
    seen: set[Path] = set()
    for name in selected:
        if name not in by_name:
            raise ValueError(f"설정에 없는 카테고리: {name}")
        rule = by_name[name]
        for position, assignment in enumerate(model.assets(name)):
            target = root / rule.subfolder / rule.filename(position)
            key = target.resolve()
            if key in seen:
                raise ValueError(f"생성 계획 내부 파일명 충돌: {target}")
            seen.add(key)
            plan.append(ExportItem(name, assignment, target))
    return plan


def find_existing_collisions(plan: list[ExportItem]) -> list[Path]:
    return list(snapshot_export_collisions(plan))


@dataclass(frozen=True)
class FileStamp:
    device: int
    inode: int
    size: int
    modified_ns: int


def _file_stamp(path: Path) -> FileStamp | None:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(info.st_mode) or (
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    ):
        raise OSError(f"일반 파일이 아닌 출력 대상: {path}")
    return FileStamp(info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)


def snapshot_export_collisions(plan: list[ExportItem]) -> dict[Path, FileStamp]:
    return {
        item.output_path: stamp
        for item in plan
        if (stamp := _file_stamp(item.output_path)) is not None
    }


def extract_assignment_image(
    source: Image.Image, assignment: AssetAssignment, grid: GridReference,
) -> Image.Image:
    """Extract one rectangle or sparse cell mask with transparent holes."""
    left, top, right, bottom = grid.pixel_rect(assignment)
    if left < 0 or top < 0 or right > source.width or bottom > source.height:
        raise ValueError(f"이미지 범위를 벗어난 에셋: {assignment.origin}")
    if assignment.is_rectangular:
        return source.crop((left, top, right, bottom)).convert("RGBA")
    output = Image.new("RGBA", (assignment.output_width_px, assignment.output_height_px))
    for x_cell, y_cell in assignment.selected_cells or ():
        cell = AssetAssignment("_cell", x_cell, y_cell)
        cell_box = grid.pixel_rect(cell)
        relative = (
            (x_cell - assignment.x_cell) * grid.cell_width,
            (y_cell - assignment.y_cell) * grid.cell_height,
        )
        output.alpha_composite(source.crop(cell_box).convert("RGBA"), relative)
    return output


class ExportWriteError(OSError):
    """The outcome of a failed write or cleanup, after recovery was attempted."""

    def __init__(self, message: str, *, written: tuple[Path, ...] = (),
                 unresolved: tuple[str, ...] = (), cleanup: tuple[str, ...] = ()):
        super().__init__(message)
        self.written = written
        self.unresolved = unresolved
        self.cleanup = cleanup


@dataclass
class _StagedTile:
    target: Path
    png: Path
    original: Path
    stamp: FileStamp
    original_moved: bool = False
    published: bool = False


def _publish_new(source: Path, target: Path) -> None:
    # Windows rename atomically refuses an existing destination. POSIX rename
    # replaces it, so use an exclusive link there and remove the stage later.
    if os.name == "nt":
        source.rename(target)
    else:
        os.link(source, target)


def _rollback(staged: list[_StagedTile]) -> tuple[str, ...]:
    unresolved = []
    for tile in reversed(staged):
        if not (tile.published or tile.original_moved):
            continue
        try:
            current = _file_stamp(tile.target)
            if current is not None and (not tile.published or current != tile.stamp):
                raise OSError("출력 파일이 외부에서 변경되었습니다.")
            if tile.original_moved:
                if current is None:
                    _publish_new(tile.original, tile.target)
                else:
                    tile.original.replace(tile.target)
                tile.original_moved = False
            elif current is not None:
                tile.target.unlink()
        except OSError as error:
            try:
                remaining = _file_stamp(tile.target)
                if remaining is None:
                    state = "출력 경로에 파일 없음"
                elif tile.published and remaining == tile.stamp:
                    state = "이번에 저장된 PNG가 남아 있음"
                else:
                    state = "다른 파일이 남아 있음"
            except OSError:
                state = "출력 파일 상태 확인 불가"
            backup = f" · 원본 백업 {tile.original}" if tile.original_moved else ""
            unresolved.append(f"{tile.target} · {state}{backup} · {error}")
    return tuple(unresolved)


def _clean_stage(folders: dict[Path, Path], staged: list[_StagedTile],
                 preserve_originals: bool) -> tuple[str, ...]:
    keep = {
        tile.original for tile in staged if preserve_originals and tile.original_moved
    }
    errors = []
    for folder in folders.values():
        try:
            for path in folder.iterdir():
                if path not in keep:
                    path.unlink()
            if not any(path.parent == folder for path in keep):
                folder.rmdir()
        except OSError as error:
            errors.append(f"{folder} · {error}")
    return tuple(errors)


def export_tiles(source: Image.Image, plan: list[ExportItem], tile_size: int = 32,
                 overwrite: bool = False, grid: GridReference | None = None, *,
                 approved_overwrites: dict[Path, FileStamp] | None = None) -> list[Path]:
    if tile_size != 32:
        raise ValueError("이 버전의 셀 크기는 32×32여야 합니다.")
    reference = grid or GridReference(tile_size, tile_size)
    targets = [item.output_path.parent.resolve() / item.output_path.name for item in plan]
    if len(set(targets)) != len(targets):
        raise ValueError("생성 계획에 동일한 출력 경로가 있습니다.")
    target_set = set(targets)
    before = {}
    for item, target in zip(plan, targets):
        if not reference.contains(item.assignment, *source.size):
            raise ValueError(f"이미지 범위를 벗어난 출력: {item.output_path.name}")
        for parent in target.parents:
            if parent in target_set or (parent.exists() and not parent.is_dir()):
                raise NotADirectoryError(str(parent))
        stamp = _file_stamp(target)
        if stamp is not None and not overwrite:
            raise FileExistsError(str(target))
        if approved_overwrites is not None and stamp != approved_overwrites.get(item.output_path):
            raise OSError(f"승인 후 출력 대상이 변경되었습니다: {target.name}")
        before[target] = stamp

    folders: dict[Path, Path] = {}
    staged: list[_StagedTile] = []
    phase = "PNG 준비"
    target = None
    try:
        for index, (item, target) in enumerate(zip(plan, targets)):
            folder = folders.get(target.parent)
            if folder is None:
                target.parent.mkdir(parents=True, exist_ok=True)
                folder = Path(mkdtemp(prefix=".tilenamer-export-", dir=target.parent))
                folders[target.parent] = folder
            png = folder / f"{index}.png"
            with png.open("xb") as stream:
                extract_assignment_image(source, item.assignment, reference).save(stream, format="PNG")
                stream.flush()
                os.fsync(stream.fileno())
            stamp = _file_stamp(png)
            if stamp is None:
                raise FileNotFoundError(str(png))
            staged.append(_StagedTile(target, png, folder / f"{index}.original", stamp))

        phase = "PNG 저장"
        for tile in staged:
            target = tile.target
            if _file_stamp(target) != before[target]:
                raise OSError("출력 준비 중 대상 파일이 변경되었습니다. 다시 확인해 주세요.")
            if before[target] is not None:
                target.rename(tile.original)
                tile.original_moved = True
            _publish_new(tile.png, target)
            tile.published = True
    except Exception as error:
        unresolved = _rollback(staged)
        cleanup = _clean_stage(folders, staged, preserve_originals=True)
        raise ExportWriteError(
            f"{phase} 실패 · {target.name if target else '—'}\n{error}",
            unresolved=unresolved, cleanup=cleanup,
        ) from error

    written = [item.output_path for item in plan]
    cleanup = _clean_stage(folders, staged, preserve_originals=False)
    if cleanup:
        raise ExportWriteError("PNG 저장은 완료했으나 임시 파일 정리에 실패했습니다.",
                               written=tuple(written), cleanup=cleanup)
    return written
