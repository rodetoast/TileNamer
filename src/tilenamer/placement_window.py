from __future__ import annotations

import math
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass

from PIL import Image
from PIL.ImageQt import ImageQt
from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor, QIcon, QMouseEvent, QPainter, QPainterPath, QPainterPathStroker,
    QPalette, QPen, QPixmap, QWheelEvent,
)
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy,
    QAbstractItemView, QHeaderView, QSlider, QStyle, QTreeWidget, QTreeWidgetItem,
    QVBoxLayout, QWidget,
)

from .exporter import extract_assignment_image
from .guides import GuideAsset, GuidePlacement, build_guide_placements, load_guide_registry
from .grid import GridReference
from .model import AssignmentModel
from .placement import (
    ALLOWED_FALLBACK, MISSING, MULTICELL_OCCUPIED, NO_FIT_CANDIDATE,
    OPTIONAL_ABSENT, UNSELECTED_CELL, WARNING_FALLBACK,
    PlacementCell, PlacementInspection, PlacementResult,
    available_families, available_patterns, build_placement_result,
)
from .preferences import Preferences
from .theme import colors_for


@dataclass(frozen=True)
class PlacementPreviewSource:
    model: AssignmentModel
    image: Image.Image | None
    grid: GridReference
    alpha_colors: tuple[tuple[int, int, int, int], tuple[int, int, int, int]]


class ContentAwareComboBox(QComboBox):
    """Keep the control compact while sizing its popup from rendered text."""

    def wheelEvent(self, event) -> None:  # noqa: N802
        event.ignore()

    def _popup_widths(self) -> tuple[int, int]:
        view = self.view()
        metrics = view.fontMetrics()
        text_width = max(
            (metrics.horizontalAdvance(self.itemText(index)) for index in range(self.count())),
            default=0,
        )
        delegate_width = max(
            (view.sizeHintForIndex(view.model().index(index, 0)).width()
             for index in range(self.count())),
            default=0,
        )
        style = self.style()
        scrollbar = style.pixelMetric(QStyle.PixelMetric.PM_ScrollBarExtent, None, self)
        frame = view.frameWidth() * 2
        icon_area = self.view().iconSize().width() + 8 if any(
            not self.itemIcon(index).isNull() for index in range(self.count())
        ) else 0
        # Use both the delegate's real size hint and font metrics. Scrollbar and
        # frame space belong outside the item rect and must be reserved separately.
        item_width = max(delegate_width, text_width + 14 + icon_area)
        view_width = item_width + scrollbar + frame + 6
        popup = view.window()
        margins = popup.contentsMargins() if popup is not None else None
        popup_extra = margins.left() + margins.right() if margins is not None else 0
        required = view_width + popup_extra
        screen = self.screen()
        maximum = screen.availableGeometry().width() - 16 if screen is not None else required
        popup_width = max(self.width(), min(required, maximum))
        return popup_width, min(view_width, max(1, popup_width - popup_extra))

    def popup_content_width(self) -> int:
        return self._popup_widths()[0]

    def update_popup_width(self) -> int:
        view = self.view()
        view.setTextElideMode(Qt.TextElideMode.ElideNone)
        view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        width, view_width = self._popup_widths()
        view.setMinimumWidth(view_width)
        view.setMaximumWidth(16777215)
        popup = view.window()
        if popup is not None and popup is not self:
            popup.setMinimumWidth(width)
            popup.setMaximumWidth(16777215)
            if popup.isVisible():
                popup.resize(width, popup.height())
        return width

    def showPopup(self) -> None:  # noqa: N802
        self.update_popup_width()
        super().showPopup()
        self.update_popup_width()
        QTimer.singleShot(0, self.update_popup_width)


class PlacementCanvas(QWidget):
    tile_clicked = Signal(object)
    zoom_changed = Signal(float)

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("placementCanvas")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(360, 240)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.result: PlacementResult | None = None
        self.inspection: PlacementInspection | None = None
        self.pixmaps: dict[object, QPixmap] = {}
        self.guide_placements: tuple[GuidePlacement, ...] = ()
        self.guide_pixmaps: dict[GuideAsset, QPixmap] = {}
        self.guides_enabled = True
        self.guide_opacity = 25
        self.diagnostics_enabled = True
        self.diagnostic_opacity = 100
        self.show_grid = True
        self.alpha_colors = (QColor(138, 143, 150), QColor(107, 112, 119))
        self.workspace_color = QColor("#24272b")
        self.field_color = QColor("#30353a")
        self.allowed_fallback_color = QColor("#f2b66d")
        self.warning_fallback_color = QColor("#f09a9a")
        self.missing_fill_color = QColor(176, 64, 64, 48)
        self.missing_border_color = QColor(218, 88, 78, 175)
        self.nofit_fill_color = QColor(176, 112, 32, 48)
        self.nofit_border_color = QColor(184, 112, 28, 190)
        self.warning_fill_color = QColor(210, 65, 65, 88)
        self.grid_color = QColor(235, 239, 242, 105)
        self.selection_color = QColor(colors_for("dark").selection_border)
        self.zoom = 1.0
        self.pan_offset = QPointF()
        self.fit_mode = True
        self._view_initialized = False
        self._fit_pending = False
        self._space_down = False
        self._panning = False
        self._press_pos: QPointF | None = None
        self._last_pan_pos: QPointF | None = None
        self.hovered_cell: PlacementCell | None = None
        self.hovered_coord: tuple[int, int] | None = None
        self.selected_coord: tuple[int, int] | None = None

    def set_preview(self, result: PlacementResult | None, source: PlacementPreviewSource) -> None:
        if (result is None or self.result is None
                or (result.family, result.pattern_name) != (self.result.family, self.result.pattern_name)):
            self.selected_coord = None
        self.result = result
        self.inspection = PlacementInspection(result, source.model) if result else None
        self._set_hovered_cell(None)
        self.alpha_colors = tuple(QColor(*color) for color in source.alpha_colors)
        self.pixmaps.clear()
        if result is not None and source.image is not None:
            for cell in result.cells:
                identity = cell.assignment_identity
                if identity is None or identity in self.pixmaps:
                    continue
                assignment = next((a for a in source.model.assets(cell.category)
                                   if a.selected_cells == identity.selected_cells), None)
                if assignment is None:
                    continue
                try:
                    image = extract_assignment_image(source.image, assignment, source.grid)
                except ValueError:
                    continue
                self.pixmaps[identity] = QPixmap.fromImage(ImageQt(image).copy())
        if result is not None and self.fit_mode:
            self.request_fit()
        self.update()

    def set_guides(
        self, placements: tuple[GuidePlacement, ...], enabled: bool, opacity: int,
    ) -> None:
        self.guide_placements = placements
        retained = {
            asset: pixmap for asset, pixmap in self.guide_pixmaps.items()
            if any(placement.asset == asset for placement in placements)
        }
        for placement in placements:
            if placement.asset not in retained:
                retained[placement.asset] = QPixmap(str(placement.asset.path))
        self.guide_pixmaps = retained
        self.guides_enabled = bool(enabled)
        self.guide_opacity = max(5, min(80, int(opacity)))
        self.update()

    def set_guides_enabled(self, enabled: bool) -> None:
        self.guides_enabled = bool(enabled)
        self.update()

    def set_guide_opacity(self, opacity: int) -> None:
        self.guide_opacity = max(5, min(80, int(opacity)))
        self.update()

    def set_diagnostics_enabled(self, enabled: bool) -> None:
        self.diagnostics_enabled = bool(enabled)
        self.update()

    def set_diagnostic_opacity(self, opacity: int) -> None:
        self.diagnostic_opacity = max(10, min(100, int(opacity)))
        self.update()

    def set_grid_visible(self, visible: bool) -> None:
        self.show_grid = visible
        self.update()

    def set_theme(self, dark: bool) -> None:
        colors = colors_for("dark" if dark else "light")
        self.workspace_color = QColor(colors.window)
        self.field_color = QColor(colors.field if not dark else colors.button)
        self.allowed_fallback_color = QColor(colors.fallback)
        self.warning_fallback_color = QColor(colors.diagnostic_warning)
        self.missing_fill_color = QColor(colors.diagnostic_missing)
        self.missing_fill_color.setAlpha(48)
        self.missing_border_color = QColor(colors.diagnostic_missing)
        self.missing_border_color.setAlpha(190)
        self.nofit_fill_color = QColor(colors.diagnostic_nofit)
        self.nofit_fill_color.setAlpha(48)
        self.nofit_border_color = QColor(colors.diagnostic_nofit)
        self.nofit_border_color.setAlpha(200)
        self.warning_fill_color = QColor(colors.diagnostic_warning)
        self.warning_fill_color.setAlpha(88)
        self.grid_color = QColor(colors.primary_text)
        self.grid_color.setAlpha(105 if dark else 72)
        self.selection_color = QColor(colors.selection_border)
        self.update()

    def fit_view(self) -> None:
        self.fit_mode = True
        self._apply_fit()

    def request_fit(self) -> None:
        self.fit_mode = True
        if self._fit_pending:
            return
        self._fit_pending = True
        QTimer.singleShot(0, self._apply_fit)

    def reset_for_open(self) -> None:
        self._view_initialized = False
        self.fit_mode = True
        self.pan_offset = QPointF()

    def _fit_zoom(self) -> float | None:
        result = self.result
        if result is None or result.width <= 0 or result.height <= 0:
            return None
        margin = 20.0
        available_width = self.width() - margin * 2
        available_height = self.height() - margin * 2
        if available_width <= 0 or available_height <= 0:
            return None
        return min(
            available_width / (result.width * 32.0),
            available_height / (result.height * 32.0),
            8.0,
        )

    def _apply_fit(self) -> None:
        self._fit_pending = False
        if not self.fit_mode:
            return
        fit_zoom = self._fit_zoom()
        if fit_zoom is None:
            return
        self.zoom = max(0.01, fit_zoom)
        self.pan_offset = QPointF()
        self._view_initialized = True
        self.zoom_changed.emit(self.zoom)
        self.update()

    def set_zoom(self, zoom: float, anchor: QPointF | None = None) -> None:
        old_scale, old_origin = self._view_transform()
        new_zoom = max(0.25, min(8.0, float(zoom)))
        self.fit_mode = False
        self._view_initialized = True
        if math.isclose(new_zoom, self.zoom):
            return
        anchor = anchor or QPointF(self.width() / 2, self.height() / 2)
        world = (anchor - old_origin) / old_scale if old_scale else QPointF()
        self.zoom = new_zoom
        new_scale, new_origin = self._view_transform(include_pan=False)
        self.pan_offset = anchor - new_origin - world * new_scale
        self.zoom_changed.emit(self.zoom)
        self.update()

    def _view_transform(self, include_pan: bool = True) -> tuple[float, QPointF]:
        result = self.result
        if result is None or result.width <= 0 or result.height <= 0:
            return 1.0, QPointF()
        scale = 32.0 * self.zoom
        origin = QPointF(
            (self.width() - result.width * scale) / 2,
            (self.height() - result.height * scale) / 2,
        )
        if include_pan:
            origin += self.pan_offset
        return scale, origin

    def content_screen_rect(self) -> QRectF:
        if self.result is None:
            return QRectF()
        scale, origin = self._view_transform()
        return QRectF(origin.x(), origin.y(),
                      self.result.width * scale, self.result.height * scale)

    def logical_cell_center(self, coord: tuple[int, int]) -> QPointF:
        scale, origin = self._view_transform()
        return origin + QPointF((coord[0] + .5) * scale, (coord[1] + .5) * scale)

    def hit_test(self, position: QPointF) -> PlacementCell | None:
        coord = self._logical_coord(position)
        return self.inspection.cells.get(coord) if self.inspection else None

    def _logical_coord(self, position: QPointF) -> tuple[int, int] | None:
        scale, origin = self._view_transform()
        if self.result is None or scale <= 0:
            return None
        world = (position - origin) / scale
        return (math.floor(world.x()), math.floor(world.y()))

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(720, 420)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Space and not event.isAutoRepeat():
            self.set_space_held(True)
            event.accept()
        else:
            super().keyPressEvent(event)

    def keyReleaseEvent(self, event) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Space and not event.isAutoRepeat():
            self.set_space_held(False)
            event.accept()
        else:
            super().keyReleaseEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() != Qt.MouseButton.LeftButton:
            return super().mousePressEvent(event)
        self.setFocus(Qt.FocusReason.MouseFocusReason)
        self._press_pos = event.position()
        if self._space_down:
            self._panning = True
            self.fit_mode = False
            self._view_initialized = True
            self._last_pan_pos = event.position()
            self._set_hovered_cell(None)
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
        event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._panning and self._last_pan_pos is not None:
            self.pan_offset += event.position() - self._last_pan_pos
            self._last_pan_pos = event.position()
            self.update()
            event.accept()
        else:
            self._set_hovered_cell(self.hit_test(event.position()), self._logical_coord(event.position()))
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() != Qt.MouseButton.LeftButton:
            return super().mouseReleaseEvent(event)
        was_panning, press_pos = self._panning, self._press_pos
        self._panning = False
        self._last_pan_pos = self._press_pos = None
        self.setCursor(Qt.CursorShape.OpenHandCursor if self._space_down
                       else Qt.CursorShape.ArrowCursor)
        if not was_panning and press_pos is not None:
            if (event.position() - press_pos).manhattanLength() <= 5:
                coord = self._logical_coord(event.position())
                cell = self.hit_test(event.position())
                self.selected_coord = coord if cell is not None else None
                self.update()
                if cell is not None:
                    self.tile_clicked.emit(cell)
        if not self._space_down:
            self._set_hovered_cell(self.hit_test(event.position()), self._logical_coord(event.position()))
        event.accept()

    def wheelEvent(self, event: QWheelEvent) -> None:  # noqa: N802
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.set_zoom(self.zoom * 1.2 ** (event.angleDelta().y() / 120), event.position())
            event.accept()
        else:
            super().wheelEvent(event)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if self.fit_mode and self.result is not None:
            self.request_fit()

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._set_hovered_cell(None)
        super().leaveEvent(event)

    def set_space_held(self, held: bool) -> None:
        self._space_down = held
        if not held:
            self._panning = False
            self._last_pan_pos = None
        self._update_interaction_cursor()

    def cancel_interaction(self) -> None:
        self._space_down = False
        self._panning = False
        self._last_pan_pos = None
        self._press_pos = None
        self._set_hovered_cell(None)
        self.unsetCursor()

    def _set_hovered_cell(self, cell: PlacementCell | None,
                          coord: tuple[int, int] | None = None) -> None:
        if cell is self.hovered_cell and coord == self.hovered_coord:
            return
        self.hovered_cell = cell
        self.hovered_coord = coord
        self.setToolTip(self._provenance_tooltip(cell, coord) if cell is not None else "")
        self._update_interaction_cursor()
        self.update()

    def _provenance_tooltip(self, cell: PlacementCell,
                            coord: tuple[int, int] | None = None) -> str:
        data = self.inspection.at(coord or (cell.x, cell.y))
        lines = [f"필요: {data['required_role']}",
                 f"직접 등록 후보: {len(data['direct_candidates'])}개"]
        if cell.is_reference_fallback:
            reason = ("브릿지 규칙에 따라 대응하는 일반 타일을 표시합니다."
                      if cell.fallback_severity == ALLOWED_FALLBACK
                      else "Wall 대각선 타일이 없어 Inner를 경고와 함께 표시합니다.")
            lines.extend((f"대체 표시: {cell.rendered_source_role}", reason))
        elif data["status"] == MULTICELL_OCCUPIED:
            lines.append(f"멀티셀 점유: {cell.rendered_source_role} · 기준 좌표 ({cell.x}, {cell.y})")
        elif cell.assignment_identity is not None:
            lines.append(f"실제 사용: {cell.rendered_source_role}")
        elif cell.is_no_fit:
            lines.append("등록 후보가 있으나 이 위치의 크기·형상 또는 점유 조건에 맞지 않습니다.")
        elif cell.is_optional_absent:
            lines.append("선택 역할 미등록 · 브릿지 전용 타일과 배치 가능한 대체 후보가 없습니다.")
        else:
            lines.append("누락 · 배치할 수 있는 타일이 없습니다.")
        if cell.assignment_identity is not None:
            lines.extend((cell.filename, f"{cell.width_cells}×{cell.height_cells} · 실제 점유 {len(cell.occupied_cells)}셀"))
        return "\n".join(lines)

    def _update_interaction_cursor(self) -> None:
        if self._panning:
            cursor = Qt.CursorShape.ClosedHandCursor
        elif self._space_down:
            cursor = Qt.CursorShape.OpenHandCursor
        elif self.hovered_cell is not None:
            cursor = Qt.CursorShape.PointingHandCursor
        else:
            cursor = Qt.CursorShape.ArrowCursor
        self.setCursor(cursor)

    def _paint_footprint_outline(self, painter: QPainter, cell: PlacementCell,
                                  scale: float, origin: QPointF, *, selected: bool = False) -> None:
        shape = QPainterPath()
        for x, y in cell.occupied_cells:
            shape.addRect(QRectF(origin.x() + x * scale, origin.y() + y * scale, scale, scale))
        shape = shape.simplified()
        if selected:
            stroker = QPainterPathStroker()
            stroker.setWidth(2 * min(3.5, scale / 8))
            stroker.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
            shape = shape.subtracted(stroker.createStroke(shape))
        color = self.selection_color if selected else QColor("#ff9a76" if cell.is_warning else "#55efff")
        painter.setPen(QPen(color, 1.5 if selected else 3.0, Qt.PenStyle.SolidLine,
                            Qt.PenCapStyle.SquareCap, Qt.PenJoinStyle.MiterJoin))
        painter.drawPath(shape)

    def _paint_actual(self, painter: QPainter, scale: float, origin: QPointF) -> None:
        if self.result is None:
            return
        for cell in self.result.cells:
            pixmap = self.pixmaps.get(cell.assignment_identity)
            if cell.is_missing or pixmap is None or pixmap.isNull():
                continue
            xs, ys = zip(*cell.occupied_cells)
            target = QRectF(
                origin.x() + min(xs) * scale,
                origin.y() + min(ys) * scale,
                (max(xs) - min(xs) + 1) * scale,
                (max(ys) - min(ys) + 1) * scale,
            )
            painter.drawPixmap(target, pixmap, QRectF(pixmap.rect()))

    def _paint_guides(self, painter: QPainter, scale: float, origin: QPointF) -> None:
        if not self.guides_enabled:
            return
        painter.save()
        painter.setOpacity(self.guide_opacity / 100.0)
        for placement in self.guide_placements:
            pixmap = self.guide_pixmaps.get(placement.asset)
            if pixmap is None or pixmap.isNull() or not placement.occupied_cells:
                continue
            xs, ys = zip(*placement.occupied_cells)
            # Preserve native pixels that extend above a logical footprint
            # (notably Top Sequence artwork) by scaling from the 32 px
            # reference cell and bottom-aligning to the occupied bounds.
            native_width = pixmap.width() / 32.0 * scale
            native_height = pixmap.height() / 32.0 * scale
            bottom = origin.y() + (max(ys) + 1) * scale
            target = QRectF(
                origin.x() + min(xs) * scale,
                bottom - native_height,
                native_width,
                native_height,
            )
            painter.drawPixmap(target, pixmap, QRectF(pixmap.rect()))
        painter.restore()

    def _paint_diagnostics(self, painter: QPainter, scale: float, origin: QPointF) -> None:
        if self.result is None or not self.diagnostics_enabled:
            return
        painter.save()
        painter.setOpacity(self.diagnostic_opacity / 100.0)
        for cell in self.result.cells:
            if cell.is_missing or cell.is_no_fit:
                fill = self.nofit_fill_color if cell.is_no_fit else self.missing_fill_color
                border = self.nofit_border_color if cell.is_no_fit else self.missing_border_color
                for x, y in cell.occupied_cells:
                    rect = QRectF(
                        origin.x() + x * scale, origin.y() + y * scale, scale, scale,
                    )
                    painter.fillRect(rect.adjusted(2, 2, -2, -2), fill)
                    painter.setPen(QPen(border, 1.5))
                    painter.drawRect(rect.adjusted(2, 2, -2, -2))
            if cell.fallback_severity == WARNING_FALLBACK:
                for x, y in cell.occupied_cells:
                    rect = QRectF(
                        origin.x() + x * scale, origin.y() + y * scale, scale, scale,
                    )
                    painter.fillRect(rect.adjusted(2, 2, -2, -2), self.warning_fill_color)
                    painter.setPen(QPen(self.warning_fallback_color, 2.0))
                    painter.drawRect(rect.adjusted(2, 2, -2, -2))
            elif cell.fallback_severity == ALLOWED_FALLBACK:
                painter.setPen(QPen(self.allowed_fallback_color, 2.0))
                for x, y in cell.occupied_cells:
                    rect = QRectF(
                        origin.x() + x * scale, origin.y() + y * scale, scale, scale,
                    )
                    painter.drawRect(rect.adjusted(2, 2, -2, -2))
        painter.restore()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        painter.fillRect(self.rect(), self.workspace_color)
        if self.result is None:
            return
        scale, origin = self._view_transform()
        field_rect = QRectF(
            origin.x(), origin.y(), self.result.width * scale, self.result.height * scale,
        )
        painter.fillRect(field_rect, self.field_color)
        self._paint_guides(painter, scale, origin)
        self._paint_actual(painter, scale, origin)
        self._paint_diagnostics(painter, scale, origin)
        if self.show_grid:
            painter.setPen(QPen(self.grid_color, 1))
            for y in range(self.result.height):
                for x in range(self.result.width):
                    painter.drawRect(QRectF(origin.x() + x * scale,
                                            origin.y() + y * scale, scale, scale))
        if self.hovered_cell is not None:
            self._paint_footprint_outline(painter, self.hovered_cell, scale, origin)
        selected = self.inspection.cells.get(self.selected_coord)
        if selected is not None:
            self._paint_footprint_outline(painter, selected, scale, origin, selected=True)


class PlacementPreviewWindow(QWidget):
    assignment_locate_requested = Signal(object)
    missing_role_locate_requested = Signal(str)
    optional_role_locate_requested = Signal(str)
    no_fit_role_requested = Signal(str)
    fallback_role_locate_requested = Signal(object)

    def __init__(self, parent: QWidget,
                 source_provider: Callable[[], PlacementPreviewSource],
                 app_icon: QIcon, theme: str,
                 preferences: Preferences | None = None) -> None:
        super().__init__(parent, Qt.WindowType.Window)
        self.setObjectName("placementPreviewWindow")
        self.setWindowTitle("TileNamer — 배치 미리보기")
        if not app_icon.isNull():
            self.setWindowIcon(app_icon)
        self.setMinimumSize(640, 480)
        self.resize(820, 600)
        self.source_provider = source_provider
        self.preferences = preferences or Preferences.default()
        self.guide_registry = load_guide_registry()
        self.refresh_count = 0
        self._positioned = False
        self.refresh_timer = QTimer(self)
        self.refresh_timer.setSingleShot(True)
        self.refresh_timer.setInterval(60)
        self.refresh_timer.timeout.connect(self.refresh_preview)
        self._build_ui()
        application = QApplication.instance()
        if application is not None:
            application.installEventFilter(self)
        self.apply_theme(theme)

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 12, 12, 12)
        outer.setSpacing(8)
        header = QHBoxLayout()
        title = QLabel("배치 미리보기", objectName="placementTitle")
        header.addWidget(title)
        header.addStretch(1)
        outer.addLayout(header)
        controls = QFrame(objectName="placementControls")
        control_rows = QVBoxLayout(controls)
        control_rows.setContentsMargins(8, 6, 8, 6)
        control_rows.setSpacing(5)
        row = QHBoxLayout()
        row.setSpacing(6)
        control_rows.addLayout(row)
        row.addWidget(QLabel("세트"))
        self.family_combo = ContentAwareComboBox(objectName="placementFamily")
        for family in available_families():
            self.family_combo.addItem(family, family)
        row.addWidget(self.family_combo)
        row.addSpacing(12)
        row.addWidget(QLabel("패턴"))
        self.pattern_combo = ContentAwareComboBox(objectName="placementPattern")
        row.addWidget(self.pattern_combo)
        row.addStretch(1)
        self.fit_button = QPushButton("맞춤", objectName="placementFit")
        self.zoom_out_button = QPushButton("−", objectName="placementZoomOut")
        self.zoom_label = QLabel("—", objectName="placementZoomLabel")
        self.zoom_label.setMinimumWidth(48)
        self.zoom_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.zoom_in_button = QPushButton("+", objectName="placementZoomIn")
        for widget in (self.fit_button, self.zoom_out_button, self.zoom_label,
                       self.zoom_in_button):
            row.addWidget(widget)
        self.grid_toggle = QCheckBox("격자")
        self.grid_toggle.setChecked(True)
        row.addWidget(self.grid_toggle)

        overlay_row = QHBoxLayout()
        overlay_row.setSpacing(6)
        control_rows.addLayout(overlay_row)
        self.guide_toggle = QPushButton(objectName="placementGuideToggle")
        self.guide_toggle.setCheckable(True)
        self.guide_toggle.setChecked(self.preferences.placement_guide_enabled)
        overlay_row.addWidget(self.guide_toggle)
        self.guide_opacity_label = QLabel(
            "예시 투명도", objectName="placementGuideOpacityLabel",
        )
        overlay_row.addWidget(self.guide_opacity_label)
        self.guide_opacity_slider = QSlider(
            Qt.Orientation.Horizontal, objectName="placementGuideOpacity",
        )
        self.guide_opacity_slider.setRange(5, 80)
        self.guide_opacity_slider.setValue(self.preferences.placement_guide_opacity)
        self.guide_opacity_slider.setFixedWidth(88)
        overlay_row.addWidget(self.guide_opacity_slider)
        self.guide_opacity_value = QLabel(objectName="placementGuideOpacityValue")
        self.guide_opacity_value.setMinimumWidth(34)
        overlay_row.addWidget(self.guide_opacity_value)
        overlay_row.addSpacing(14)
        self.diagnostic_toggle = QPushButton(objectName="placementDiagnosticToggle")
        self.diagnostic_toggle.setCheckable(True)
        self.diagnostic_toggle.setChecked(
            self.preferences.placement_diagnostic_enabled,
        )
        self.diagnostic_toggle.setToolTip(
            "필요한 타일 없음, 크기 불일치, 대체 표시 상태를 표시합니다",
        )
        overlay_row.addWidget(self.diagnostic_toggle)
        self.diagnostic_opacity_label = QLabel(
            "진단 투명도", objectName="placementDiagnosticOpacityLabel",
        )
        overlay_row.addWidget(self.diagnostic_opacity_label)
        self.diagnostic_opacity_slider = QSlider(
            Qt.Orientation.Horizontal, objectName="placementDiagnosticOpacity",
        )
        self.diagnostic_opacity_slider.setRange(10, 100)
        self.diagnostic_opacity_slider.setValue(
            self.preferences.placement_diagnostic_opacity,
        )
        self.diagnostic_opacity_slider.setFixedWidth(88)
        overlay_row.addWidget(self.diagnostic_opacity_slider)
        self.diagnostic_opacity_value = QLabel(
            objectName="placementDiagnosticOpacityValue",
        )
        self.diagnostic_opacity_value.setMinimumWidth(38)
        overlay_row.addWidget(self.diagnostic_opacity_value)
        overlay_row.addStretch(1)
        outer.addWidget(controls)
        self.canvas = PlacementCanvas()
        outer.addWidget(self.canvas, 1)
        self.empty_label = QLabel(
            "등록된 타일이 없습니다.\n\n타일을 등록하면 배치 결과가 여기에 표시됩니다.",
            self.canvas, objectName="placementEmpty",
        )
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.summary_label = QLabel(
            "", objectName="placementSummary",
        )
        self.summary_label.setWordWrap(True)
        self.summary_label.setToolTip(
            "직접 등록은 패턴에 등장하는 역할 중 후보가 있는 역할 수입니다. "
            "배치 수는 대체와 멀티셀을 포함해 실제로 점유한 논리 셀 수입니다. "
            "예시·진단 표시 여부와 관계없이 집계합니다."
        )
        self.details_toggle = QPushButton("배치 상세")
        self.details_toggle.setCheckable(True)
        self.details_toggle.setEnabled(False)
        self.details_toggle.setAccessibleName("배치 상세 펼치기 또는 접기")
        detail_header = QHBoxLayout()
        detail_header.addWidget(self.summary_label, 1)
        detail_header.addWidget(self.details_toggle)
        outer.addLayout(detail_header)
        self.details_scroll = QTreeWidget(objectName="placementDetails")
        self.details_scroll.setColumnCount(3)
        self.details_scroll.setHeaderLabels(["상태", "역할", "셀"])
        self.details_scroll.setRootIsDecorated(False)
        self.details_scroll.setUniformRowHeights(True)
        self.details_scroll.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        header = self.details_scroll.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.details_scroll.setMaximumHeight(140)
        self.details_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.details_scroll.hide()
        self.details_toggle.toggled.connect(self.details_scroll.setVisible)
        outer.addWidget(self.details_scroll)
        self.family_combo.currentIndexChanged.connect(self._family_changed)
        self.pattern_combo.currentIndexChanged.connect(self._pattern_changed)
        self.guide_toggle.toggled.connect(self._guide_toggled)
        self.guide_opacity_slider.valueChanged.connect(self._guide_opacity_changed)
        self.diagnostic_toggle.toggled.connect(self._diagnostic_toggled)
        self.diagnostic_opacity_slider.valueChanged.connect(
            self._diagnostic_opacity_changed,
        )
        self.grid_toggle.toggled.connect(self.canvas.set_grid_visible)
        self.canvas.tile_clicked.connect(self._canvas_tile_clicked)
        self.canvas.zoom_changed.connect(
            lambda zoom: self.zoom_label.setText(f"{round(zoom * 100):d}%"))
        self.zoom_out_button.clicked.connect(lambda: self.canvas.set_zoom(self.canvas.zoom / 1.25))
        self.zoom_in_button.clicked.connect(lambda: self.canvas.set_zoom(self.canvas.zoom * 1.25))
        self.fit_button.clicked.connect(self.canvas.fit_view)
        self._guide_toggled(self.guide_toggle.isChecked())
        self._guide_opacity_changed(self.guide_opacity_slider.value())
        self._diagnostic_toggled(self.diagnostic_toggle.isChecked())
        self._diagnostic_opacity_changed(self.diagnostic_opacity_slider.value())
        self._family_changed()

    def _guide_toggled(self, enabled: bool) -> None:
        self.guide_toggle.setText("예시 켬" if enabled else "예시 끔")
        self.guide_opacity_label.setEnabled(enabled)
        self.guide_opacity_slider.setEnabled(enabled)
        self.guide_opacity_value.setEnabled(enabled)
        self.preferences.placement_guide_enabled = enabled
        self.canvas.set_guides_enabled(enabled)

    def _guide_opacity_changed(self, value: int) -> None:
        self.guide_opacity_value.setText(f"{value}%")
        self.preferences.placement_guide_opacity = value
        self.canvas.set_guide_opacity(value)

    def _diagnostic_toggled(self, enabled: bool) -> None:
        self.diagnostic_toggle.setText("진단 켬" if enabled else "진단 끔")
        self.diagnostic_opacity_label.setEnabled(enabled)
        self.diagnostic_opacity_slider.setEnabled(enabled)
        self.diagnostic_opacity_value.setEnabled(enabled)
        self.preferences.placement_diagnostic_enabled = enabled
        self.canvas.set_diagnostics_enabled(enabled)

    def _diagnostic_opacity_changed(self, value: int) -> None:
        self.diagnostic_opacity_value.setText(f"{value}%")
        self.preferences.placement_diagnostic_opacity = value
        self.canvas.set_diagnostic_opacity(value)

    def _family_changed(self, *_args) -> None:
        family = str(self.family_combo.currentData() or "Solid")
        self.pattern_combo.blockSignals(True)
        self.pattern_combo.clear()
        for pattern in available_patterns(family):
            self.pattern_combo.addItem(pattern, pattern)
        self.pattern_combo.blockSignals(False)
        self.family_combo.update_popup_width()
        self.pattern_combo.update_popup_width()
        self.canvas.request_fit()
        if self.isVisible():
            self.refresh_preview()

    def _pattern_changed(self, *_args) -> None:
        self.canvas.request_fit()
        if self.isVisible():
            self.refresh_preview()

    def _canvas_tile_clicked(self, cell: PlacementCell) -> None:
        if cell.is_reference_fallback:
            self.fallback_role_locate_requested.emit(cell)
        elif cell.is_optional_absent:
            self.optional_role_locate_requested.emit(cell.required_category)
        elif cell.is_no_fit:
            self.no_fit_role_requested.emit(cell.required_category)
        elif cell.assignment_identity is None:
            self.missing_role_locate_requested.emit(cell.required_category)
        else:
            self.assignment_locate_requested.emit(cell.assignment_identity)

    def _is_preview_object(self, obj) -> bool:
        current = obj
        while current is not None:
            if current is self:
                return True
            current = current.parent() if hasattr(current, "parent") else None
        return False

    def _space_scope_active(self, receiver) -> bool:
        application = QApplication.instance()
        if application is None or not self.isVisible():
            return False
        return (
            self._is_preview_object(application.focusWidget())
            or self._is_preview_object(application.activeWindow())
        )

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        event_type = event.type()
        if event_type == QEvent.Type.WindowDeactivate and watched is self:
            self.canvas.cancel_interaction()
            return False
        if event_type not in (
            QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress, QEvent.Type.KeyRelease,
        ):
            return super().eventFilter(watched, event)
        if not hasattr(event, "key") or event.key() != Qt.Key.Key_Space:
            return super().eventFilter(watched, event)
        if not self._space_scope_active(watched):
            return super().eventFilter(watched, event)
        event.accept()
        if event_type == QEvent.Type.KeyPress:
            self.canvas.set_space_held(True)
        elif event_type == QEvent.Type.KeyRelease:
            self.canvas.set_space_held(False)
        return True

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self.empty_label.setGeometry(self.canvas.rect())

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self.canvas.reset_for_open()
        self.refresh_preview()
        if not self._positioned:
            self._position_next_to_parent()
            self._positioned = True

    def closeEvent(self, event) -> None:  # noqa: N802
        self.refresh_timer.stop()
        self.canvas.cancel_interaction()
        super().closeEvent(event)

    def _position_next_to_parent(self) -> None:
        parent, screen = self.parentWidget(), self.parentWidget().screen()
        if parent is None or screen is None:
            return
        available, frame = screen.availableGeometry(), parent.frameGeometry()
        x, y = frame.right() + 8, max(available.top(), frame.top())
        if x + self.width() <= available.right():
            self.move(x, min(y, available.bottom() - self.height()))

    def schedule_refresh(self, *_args) -> None:
        if self.isVisible():
            self.refresh_timer.start()

    def refresh_preview(self) -> None:
        source = self.source_provider()
        guide_placements: tuple[GuidePlacement, ...] = ()
        if source.image is None:
            result = None
            self.empty_label.show()
        else:
            family = str(self.family_combo.currentData() or "Solid")
            pattern = str(self.pattern_combo.currentData() or "종합")
            result = build_placement_result(family, source.model, pattern)
            guide_placements = build_guide_placements(
                family, pattern, self.guide_registry,
            )
            self.empty_label.hide()
        self.canvas.set_preview(result, source)
        self._update_details()
        self.canvas.set_guides(
            guide_placements, self.guide_toggle.isChecked(),
            self.guide_opacity_slider.value(),
        )
        self.guide_toggle.setToolTip(
            "샘플 기반 예시 가이드 표시" if guide_placements
            else "사용 가능한 예시 이미지가 없습니다"
        )
        self.refresh_count += 1

    def _update_details(self) -> None:
        inspection = self.canvas.inspection
        counts: dict[str, Counter[str]] = {}
        if inspection is not None:
            for coord, role in inspection.roles.items():
                status = inspection.coordinate_status(coord)
                cell = inspection.cells.get(coord)
                if status in (ALLOWED_FALLBACK, WARNING_FALLBACK, MULTICELL_OCCUPIED):
                    if role != cell.rendered_source_role:
                        role = f"{role} → {cell.rendered_source_role}"
                counts.setdefault(status, Counter())[role] += 1
            summary = (f"직접 등록 {inspection.registered_role_count}/{len(inspection.result.required_roles)} 역할 · "
                       f"배치 {inspection.placed_cell_count}/{len(inspection.roles)} 셀 · "
                       f"누락 {sum(counts.get(MISSING, {}).values())} 셀")
            for status, caption in ((NO_FIT_CANDIDATE, "불일치"), (WARNING_FALLBACK, "대체 경고")):
                if status in counts:
                    summary += f" · {caption} {sum(counts[status].values())} 셀"
        else:
            summary = "이미지를 열면 배치와 누락을 확인할 수 있습니다."
        self.summary_label.setText(summary)
        sections = (
            (MISSING, "누락", "error"),
            (NO_FIT_CANDIDATE, "크기·형상 불일치", "warning"),
            (WARNING_FALLBACK, "대체 경고", "warning"),
            (ALLOWED_FALLBACK, "허용된 대체", "secondary_text"),
            (MULTICELL_OCCUPIED, "멀티셀 점유", "secondary_text"),
            (OPTIONAL_ABSENT, "선택 역할 미등록", "secondary_text"),
            (UNSELECTED_CELL, "비정형 타일의 빈 셀", "secondary_text"),
        )
        self.details_scroll.clear()
        for status, caption, tone in sections:
            for role, count in sorted(counts.get(status, {}).items()):
                row = QTreeWidgetItem(self.details_scroll, [caption, role, str(count)])
                row.setData(0, Qt.ItemDataRole.UserRole, tone)
                row.setToolTip(1, role)
                row.setTextAlignment(2, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        rows = self.details_scroll.topLevelItemCount()
        self._apply_detail_colors()
        self.details_toggle.setText(f"배치 상세 · {rows}건" if rows else "배치 상세")
        self.details_toggle.setEnabled(bool(rows))
        if not rows:
            self.details_toggle.setChecked(False)

    def _apply_detail_colors(self) -> None:
        for index in range(self.details_scroll.topLevelItemCount()):
            row = self.details_scroll.topLevelItem(index)
            row.setForeground(0, QColor(getattr(self._detail_colors,
                                               row.data(0, Qt.ItemDataRole.UserRole))))

    def update_alpha(self, colors) -> None:
        source = self.source_provider()
        self.canvas.set_preview(self.canvas.result, PlacementPreviewSource(
            source.model, source.image, source.grid, colors))

    def apply_theme(self, theme: str) -> None:
        dark = theme == "dark"
        colors = colors_for(theme)
        self._detail_colors = colors
        self._apply_detail_colors()
        window_background = colors.window if dark else colors.panel
        self.setStyleSheet(f"""
            QWidget#placementPreviewWindow {{
                background: {window_background}; color: {colors.primary_text};
            }}
            #placementControls {{
                background: {colors.window}; border: 1px solid {colors.border};
            }}
            QComboBox, QPushButton {{
                min-height: 30px; background: {colors.button};
                color: {colors.primary_text}; border: 1px solid {colors.border};
                border-radius: 6px; padding: 0 6px;
            }}
            QPushButton:focus, QComboBox:focus {{ border-color: {colors.focus}; }}
            QPushButton:hover:enabled {{ border-color: {colors.selection_border}; }}
            QPushButton:disabled {{ color: {colors.disabled_text}; }}
            #placementControls QLabel, #placementControls QCheckBox {{
                color: {colors.primary_text}; background: transparent;
            }}
            #placementControls QLabel:disabled {{ color: {colors.disabled_text}; }}
            #placementGuideToggle:checked,
            #placementDiagnosticToggle:checked {{
                border-color: {colors.selection_border}; background: {colors.selected};
            }}
            QSlider::groove:horizontal {{
                height: 4px; background: {colors.border};
            }}
            QSlider::handle:horizontal {{
                width: 12px; margin: -5px 0; background: {colors.accent};
                border-radius: 6px;
            }}
            QSlider::groove:horizontal:disabled {{ background: {colors.border}; }}
            QSlider::handle:horizontal:disabled {{ background: {colors.disabled_text}; }}
            #placementZoomLabel {{ color: {colors.primary_text}; font-weight: 600; }}
            #placementCanvas {{ border: 1px solid {colors.border}; }}
            #placementEmpty {{ color: {colors.secondary_text}; background: transparent; }}
            #placementSummary {{ color: {colors.primary_text}; font-weight: 600; }}
            #placementTitle {{ color: {colors.primary_text}; font-size: 16px; font-weight: 600; }}
            #placementDetails {{
                border: 1px solid {colors.divider}; background: {colors.field};
                color: {colors.primary_text};
            }}
            #placementDetails::item {{ min-height: 23px; }}
            #placementDetails QHeaderView::section {{
                background: {colors.panel}; color: {colors.secondary_text};
                padding: 4px 7px; border: 0; border-bottom: 1px solid {colors.divider};
            }}
            #placementDetails QScrollBar:vertical {{ width: 10px; background: {colors.field}; }}
            #placementDetails QScrollBar::handle:vertical {{
                background: {colors.border}; min-height: 24px; border-radius: 4px;
            }}
            #placementDetails QScrollBar::add-line:vertical,
            #placementDetails QScrollBar::sub-line:vertical {{ height: 0; }}
        """)
        self._apply_combo_popup_theme(dark)
        self.canvas.set_theme(dark)

    def _apply_combo_popup_theme(self, dark: bool) -> None:
        colors = colors_for("dark" if dark else "light")
        foreground, background = QColor(colors.primary_text), QColor(colors.panel)
        selected_foreground = QColor(colors.primary_text)
        selected_background = QColor(colors.selected)
        hover_background = (
            QColor(colors.button).lighter(125)
            if dark else QColor(colors.accent).lighter(185)
        )
        disabled = QColor(colors.disabled_text)
        for combo in (self.family_combo, self.pattern_combo):
            view = combo.view()
            palette = view.palette()
            palette.setColor(QPalette.ColorRole.Text, foreground)
            palette.setColor(QPalette.ColorRole.Base, background)
            palette.setColor(QPalette.ColorRole.HighlightedText, selected_foreground)
            palette.setColor(QPalette.ColorRole.Highlight, selected_background)
            palette.setColor(
                QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, disabled,
            )
            view.setPalette(palette)
            view.setStyleSheet("""
                QAbstractItemView {
                    color: %s; background: %s; border: 1px solid %s;
                    outline: 0; selection-color: %s; selection-background-color: %s;
                }
                QAbstractItemView::item { min-height: 28px; padding: 2px 7px; }
                QAbstractItemView::item:hover { color: %s; background: %s; }
                QAbstractItemView::item:selected { color: %s; background: %s; }
                QAbstractItemView::item:disabled { color: %s; }
            """ % (
                foreground.name(), background.name(),
                QColor(colors.border).name(),
                selected_foreground.name(), selected_background.name(),
                foreground.name(), hover_background.name(),
                selected_foreground.name(), selected_background.name(), disabled.name(),
            ))
            combo.update_popup_width()
