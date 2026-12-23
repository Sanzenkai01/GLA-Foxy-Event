from PySide6.QtCore import (
    QObject, QPoint, QRect, QRectF, QRunnable, QThreadPool, Qt, QTimer, Signal,
    Slot,
)
from PySide6.QtGui import (
    QColor, QGuiApplication, QPainter, QPen, QPixmap, QRegion,
)
from PySide6.QtWidgets import (
    QButtonGroup, QFrame, QHBoxLayout, QLabel, QPushButton, QToolButton,
    QVBoxLayout, QWidget,
)

from core.answer_matcher import AnswerMatcher
from core.foxy_database_importer import FoxyDatabaseImporter, ImportError
from core.foxy_memory import (
    FRUIT_COLORS,
    FRUIT_TYPES,
    GRID_COLUMNS,
    GRID_ROWS,
    FoxyMemoryRecognizer,
    FoxyMemoryTracker,
    fruit_icon_path,
)
from core.hotkeys import HotkeyManager
from core.ocr_engine import OcrEngine, OcrError
from core.screen_capture import CaptureError, capture_region


MEMORY_INSTRUCTIONS = (
    "A tela inteira e capturada para encontrar a arena e manter as marcas "
    "alinhadas enquanto voce caminha. Clique em Resetar para comecar."
)


class MemoryResizeBorder(QWidget):
    def __init__(self, overlay):
        super().__init__(
            None,
            Qt.Tool
            | Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.WindowDoesNotAcceptFocus,
        )
        self.overlay = overlay
        self.press_position = None
        self.start_geometry = None
        self.direction = ""
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)

    def sync_geometry(self):
        geometry = self.overlay.geometry()
        self.setGeometry(geometry)
        outer = QRegion(0, 0, self.width(), self.height())
        inner = QRegion(14, 14, self.width() - 28, self.height() - 28)
        self.setMask(outer.subtracted(inner))
        self.hide()

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.LeftButton:
            if self.press_position is None or self.start_geometry is None:
                return
            point = event.globalPosition().toPoint()
            delta = point - self.press_position
            left = self.start_geometry.left()
            top = self.start_geometry.top()
            right = self.start_geometry.right()
            bottom = self.start_geometry.bottom()
            if "left" in self.direction:
                left = min(left + delta.x(), right - 300)
            if "right" in self.direction:
                right = max(right + delta.x(), left + 300)
            if "top" in self.direction:
                top = min(top + delta.y(), bottom - 120)
            if "bottom" in self.direction:
                bottom = max(bottom + delta.y(), top + 120)
            self.overlay.setGeometry(QRect(
                left, top, right - left + 1, bottom - top + 1
            ))
            event.accept()
            return

        local = event.position().toPoint()
        margin = 14
        left = local.x() <= margin
        right = local.x() >= self.width() - margin
        top = local.y() <= margin
        bottom = local.y() >= self.height() - margin
        if (left and top) or (right and bottom):
            cursor = Qt.SizeFDiagCursor
        elif (right and top) or (left and bottom):
            cursor = Qt.SizeBDiagCursor
        elif left or right:
            cursor = Qt.SizeHorCursor
        else:
            cursor = Qt.SizeVerCursor
        self.setCursor(cursor)

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        self.press_position = event.globalPosition().toPoint()
        self.start_geometry = self.overlay.frameGeometry()
        local = event.position().toPoint()
        margin = 14
        left = local.x() <= margin
        right = local.x() >= self.width() - margin
        top = local.y() <= margin
        bottom = local.y() >= self.height() - margin
        self.direction = (
            ("top" if top else "bottom" if bottom else "")
            + ("left" if left else "right" if right else "")
        )
        event.accept()

    def mouseReleaseEvent(self, event):
        self.press_position = None
        self.start_geometry = None
        self.overlay.save_geometry()
        event.accept()


class DraggableFrame(QFrame):
    def __init__(self, parent, move_callback):
        super().__init__(parent)
        self.move_callback = move_callback
        self.press_position = None
        self.last_position = None

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.press_position = event.globalPosition().toPoint()
            self.last_position = self.press_position
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.press_position is None or not event.buttons() & Qt.LeftButton:
            super().mouseMoveEvent(event)
            return
        position = event.globalPosition().toPoint()
        if (position - self.press_position).manhattanLength() >= 8:
            self.move_callback(position - self.last_position)
            self.last_position = position
        event.accept()

    def mouseReleaseEvent(self, event):
        self.press_position = None
        self.last_position = None
        super().mouseReleaseEvent(event)


class DraggableButton(QPushButton):
    def __init__(self, text, parent, move_callback):
        super().__init__(text, parent)
        self.move_callback = move_callback
        self.press_position = None
        self.last_position = None
        self.dragging = False

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.press_position = event.globalPosition().toPoint()
            self.last_position = self.press_position
            self.dragging = False
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.press_position is None or not event.buttons() & Qt.LeftButton:
            super().mouseMoveEvent(event)
            return
        position = event.globalPosition().toPoint()
        if not self.dragging and (
            position - self.press_position
        ).manhattanLength() >= 8:
            self.dragging = True
            self.setDown(False)
        if self.dragging:
            self.move_callback(position - self.last_position)
            self.last_position = position
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        was_dragging = self.dragging
        self.press_position = None
        self.last_position = None
        self.dragging = False
        if was_dragging:
            self.setDown(False)
            event.accept()
            return
        super().mouseReleaseEvent(event)


class CaptureSignals(QObject):
    capture_finished = Signal(dict)
    capture_error = Signal(str)
    update_finished = Signal(int, str)
    update_error = Signal(str)
    memory_scan_finished = Signal(int, list, object)
    memory_scan_error = Signal(int, str)


class CaptureWorker(QRunnable):
    def __init__(self, region, languages, records, matcher, signals):
        super().__init__()
        self.region = region
        self.languages = languages
        self.records = records
        self.matcher = matcher
        self.signals = signals

    def run(self):
        try:
            image = capture_region(self.region)
            text = OcrEngine(self.languages).recognize(image)
            match = self.matcher.match(text, self.records)
            match["recognized_text"] = text
            self.signals.capture_finished.emit(match)
        except (CaptureError, OcrError, Exception) as exc:
            self.signals.capture_error.emit(str(exc))


class DatabaseUpdateWorker(QRunnable):
    def __init__(self, database, signals):
        super().__init__()
        self.database = database
        self.signals = signals

    def run(self):
        try:
            count = FoxyDatabaseImporter(self.database).update()
            self.signals.update_finished.emit(count, "Atualizacao concluida")
        except ImportError as exc:
            self.signals.update_error.emit(str(exc))


class MemoryScanWorker(QRunnable):
    def __init__(
        self, region, recognizer, generation, signals, previous_bounds=None
    ):
        super().__init__()
        self.region = region
        self.recognizer = recognizer
        self.generation = generation
        self.signals = signals
        self.previous_bounds = previous_bounds

    def run(self):
        try:
            image = capture_region(self.region)
            detections, bounds = self.recognizer.scan(
                image, self.previous_bounds
            )
            self.signals.memory_scan_finished.emit(
                self.generation, detections, bounds
            )
        except Exception as exc:
            self.signals.memory_scan_error.emit(self.generation, str(exc))


class CaptureOverlay(QWidget):
    hotkey_requested = Signal(str)

    def __init__(self, settings, database, history, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.database = database
        self.history = history
        self.app_mode = self.settings.get("app_mode", "quiz")
        if self.app_mode not in ("quiz", "memory"):
            self.app_mode = "quiz"
        self.answer_records = self.database.all_records()
        self.answer_matcher = AnswerMatcher(
            float(self.settings.get("minimum_similarity", 85)),
            float(self.settings.get("ambiguous_gap", 2)),
        )
        self.mode = "edit"
        self.resizing = False
        self.resize_direction = ""
        self.drag_position = QPoint()
        self.busy = False
        self.database_updating = False
        self.memory_generation = 0
        self.memory_recognizer = FoxyMemoryRecognizer()
        self.memory_tracker = FoxyMemoryTracker()
        self.memory_board_bounds = None
        self.memory_icons = {}
        for fruit in FRUIT_TYPES:
            path = fruit_icon_path(fruit)
            icon = QPixmap(str(path))
            if icon.isNull():
                raise OSError(f"Fruit image could not be loaded: {path}")
            self.memory_icons[fruit] = icon.scaled(
                96, 96, Qt.KeepAspectRatio, Qt.SmoothTransformation
            )
        self.thread_pool = QThreadPool.globalInstance()
        self.signals = CaptureSignals()
        self.hotkeys = HotkeyManager()
        self.result_timer = QTimer(self)
        self.result_timer.setSingleShot(True)
        self.result_timer.timeout.connect(self.clear_result)
        self.memory_timer = QTimer(self)
        self.memory_timer.setInterval(400)
        self.memory_timer.timeout.connect(self.scan_memory)

        self.setWindowFlags(
            Qt.Window
            | Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setMinimumSize(300, 120)

        self.toolbar_window = QWidget(
            None,
            Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint,
        )
        self.toolbar_window.setWindowTitle("GLA Foxy Event")
        self.toolbar_window.setMinimumWidth(350)
        self.toolbar_window.setFixedHeight(54)

        self.toolbar = DraggableFrame(self.toolbar_window, self.move_application)
        self.toolbar.setObjectName("toolbar")
        toolbar_layout = QHBoxLayout(self.toolbar)
        toolbar_layout.setContentsMargins(8, 5, 8, 5)
        toolbar_layout.setSpacing(8)

        self.result_label = QLabel(self.toolbar)
        self.result_label.setObjectName("result")
        self.result_label.setAlignment(Qt.AlignCenter)
        self.result_label.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.result_label.setText("")
        self.result_label.setMinimumWidth(120)
        self.result_label.setStyleSheet(
            """
            QLabel {
                color: white;
                background: rgba(24,28,34,238);
                border: 2px solid #718096;
                border-radius: 10px;
                padding: 8px;
                font-size: 18px;
                font-weight: 800;
            }
            """
        )
        self.result_label.show()
        self.capture_button = DraggableButton(
            "Verificar", self.toolbar, self.move_application
        )
        self.capture_button.setFixedHeight(36)
        self.capture_button.setCursor(Qt.PointingHandCursor)
        self.close_button = DraggableButton(
            "Fechar", self.toolbar, self.move_application
        )
        self.close_button.setFixedHeight(36)
        self.close_button.setCursor(Qt.PointingHandCursor)
        toolbar_layout.addWidget(self.result_label, 1)
        toolbar_layout.addWidget(self.capture_button)
        toolbar_layout.addWidget(self.close_button)
        self.toolbar.setGeometry(0, 0, 350, 54)

        self.toolbar.setStyleSheet(
            """
            QFrame#toolbar {
                background: rgba(22,26,32,245);
                border: 1px solid rgba(160,170,180,210);
                border-radius: 10px;
            }
            QPushButton {
                color: #f4f7fb;
                background: #384452;
                border: 1px solid #718096;
                border-radius: 7px;
                padding: 4px 14px;
                font-weight: 700;
            }
            QPushButton:hover { background: #4c5b6c; }
            QLabel#result {
                color: white;
                font-size: 20px;
                font-weight: 800;
            }
            """
        )

        self.capture_button.clicked.connect(self.on_action_button_clicked)
        self.close_button.clicked.connect(self.close)

        self.mode_window = QWidget(
            None,
            Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
            | Qt.WindowDoesNotAcceptFocus,
        )
        self.mode_window.setObjectName("modePanel")
        self.mode_window.setFixedSize(52, 104)
        self.mode_window.setAttribute(Qt.WA_TranslucentBackground, True)
        self.mode_layout = QVBoxLayout(self.mode_window)
        self.mode_layout.setContentsMargins(5, 5, 5, 5)
        self.mode_layout.setSpacing(4)
        self.mode_group = QButtonGroup(self.mode_window)
        self.mode_group.setExclusive(True)
        self.quiz_mode_button = QToolButton(self.mode_window)
        self.quiz_mode_button.setText("🦊")
        self.quiz_mode_button.setToolTip("Foxy Quiz")
        self.quiz_mode_button.setCheckable(True)
        self.quiz_mode_button.setFixedSize(42, 42)
        self.memory_mode_button = QToolButton(self.mode_window)
        self.memory_mode_button.setText("🍓")
        self.memory_mode_button.setToolTip(
            "Foxy Memory — encontra a arena automaticamente na tela inteira "
            "e acompanha o tabuleiro enquanto voce caminha."
        )
        self.memory_mode_button.setCheckable(True)
        self.memory_mode_button.setFixedSize(42, 42)
        self.mode_group.addButton(self.quiz_mode_button)
        self.mode_group.addButton(self.memory_mode_button)
        self.mode_layout.addWidget(self.quiz_mode_button)
        self.mode_layout.addWidget(self.memory_mode_button)
        self.mode_window.setStyleSheet(
            """
            QWidget#modePanel {
                background: rgba(22,26,32,245);
                border: 1px solid rgba(160,170,180,210);
                border-radius: 10px;
            }
            QToolButton {
                color: white;
                background: #384452;
                border: 1px solid #718096;
                border-radius: 8px;
                font-size: 22px;
            }
            QToolButton:hover { background: #4c5b6c; }
            QToolButton:checked {
                background: #2563EB;
                border: 2px solid #BFDBFE;
            }
            """
        )
        self.quiz_mode_button.clicked.connect(
            lambda: self.set_application_mode("quiz")
        )
        self.memory_mode_button.clicked.connect(
            lambda: self.set_application_mode("memory")
        )
        self.resize_border = MemoryResizeBorder(self)

        self.signals.capture_finished.connect(self.on_capture_finished)
        self.signals.capture_error.connect(self.on_capture_error)
        self.signals.update_finished.connect(self.on_update_finished)
        self.signals.update_error.connect(self.on_update_error)
        self.signals.memory_scan_finished.connect(self.on_memory_scan_finished)
        self.signals.memory_scan_error.connect(self.on_memory_scan_error)
        self.hotkey_requested.connect(self.dispatch_hotkey)

        self.restore_geometry()
        if self.app_mode == "memory":
            self.cover_memory_screen()
        self.register_hotkeys()
        self.show()
        self.toolbar_window.show()
        self.mode_window.show()
        self.mode_button_for_mode(self.app_mode).setChecked(True)
        self.setAttribute(
            Qt.WA_TransparentForMouseEvents,
            self.app_mode == "memory",
        )
        self.update_toolbar_position()
        self.resize_border.sync_geometry()
        self.update_action_controls()
        if self.app_mode == "memory":
            self.memory_timer.start()
            self.scan_memory()
        elif self.database.count() == 0 and not self.database_updating:
            self.update_database()

    def restore_geometry(self):
        key = "memory_overlay" if self.app_mode == "memory" else "overlay"
        overlay = self.settings.get(key, {})
        default_width, default_height = (
            (760, 570) if self.app_mode == "memory" else (700, 180)
        )
        x = int(overlay.get("x", 300))
        y = int(overlay.get("y", 300))
        width = max(300, int(overlay.get("width", default_width)))
        height = max(120, int(overlay.get("height", default_height)))
        self.setGeometry(QRect(x, y, width, height))

    def cover_memory_screen(self):
        screen = (
            QGuiApplication.screenAt(self.geometry().center()) or self.screen()
        )
        self.setGeometry(screen.geometry())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_toolbar_position()
        self.resize_border.sync_geometry()

    def moveEvent(self, event):
        super().moveEvent(event)
        self.update_toolbar_position()
        self.resize_border.sync_geometry()

    def update_toolbar_position(self):
        geometry = self.geometry()
        toolbar_height = self.toolbar_window.height()
        toolbar_width = max(350, geometry.width())
        if self.app_mode == "memory":
            toolbar_width = min(350, geometry.width())
            toolbar_x = geometry.x() + (geometry.width() - toolbar_width) // 2
            toolbar_y = geometry.y() + geometry.height() - toolbar_height - 8
            mode_x = geometry.x() + 8
            mode_y = geometry.y() + 8
        else:
            toolbar_x = geometry.x() + (geometry.width() - toolbar_width) // 2
            toolbar_y = geometry.y() + geometry.height() + 8
            mode_x = geometry.x() - self.mode_window.width() - 8
            mode_y = geometry.y() + max(
                0, (geometry.height() - self.mode_window.height()) // 2
            )
        self.toolbar.setGeometry(0, 0, toolbar_width, toolbar_height)
        self.toolbar_window.setGeometry(
            toolbar_x,
            toolbar_y,
            toolbar_width,
            toolbar_height,
        )
        self.mode_window.move(mode_x, mode_y)
        self.mode_window.raise_()
        self.toolbar_window.raise_()

    def save_geometry(self):
        geometry = self.frameGeometry()
        key = "memory_overlay" if self.app_mode == "memory" else "overlay"
        overlay = dict(self.settings.get(key, {}))
        overlay.update({
            "x": geometry.x(),
            "y": geometry.y(),
            "width": geometry.width(),
            "height": geometry.height(),
            "mode": self.mode,
        })
        self.settings.set(key, overlay)

    def move_application(self, delta):
        self.move(self.pos() + delta)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        if self.app_mode == "quiz":
            color = QColor(self.settings.get("overlay_color", "#00D4FF"))
            color.setAlpha(int(self.settings.get("overlay_opacity", 255)))
            border_width = max(1, int(self.settings.get("overlay_width", 3)))
            painter.setPen(QPen(color, border_width))
            painter.drawRect(
                self.rect().adjusted(
                    border_width // 2,
                    border_width // 2,
                    -border_width // 2,
                    -border_width // 2,
                )
            )
        if self.mode == "edit" and self.app_mode == "quiz":
            painter.setBrush(color)
            handle = 8
            rect = self.rect()
            for point in (
                rect.topLeft(), rect.topRight(), rect.bottomLeft(), rect.bottomRight(),
                QPoint(rect.center().x(), rect.top()), QPoint(rect.center().x(), rect.bottom()),
                QPoint(rect.left(), rect.center().y()), QPoint(rect.right(), rect.center().y()),
            ):
                painter.drawEllipse(point.x() - handle // 2, point.y() - handle // 2, handle, handle)
        if self.app_mode == "memory":
            self.paint_memory_grid(painter)
            self.paint_memory_marks(painter)

    def paint_memory_grid(self, painter):
        x, y, width, height = self.memory_board_bounds or (
            0, 0, self.width(), self.height()
        )
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(QColor(0, 212, 255, 115), 1, Qt.DashLine))
        for column in range(1, GRID_COLUMNS):
            line_x = round(x + column * width / GRID_COLUMNS)
            painter.drawLine(line_x, y, line_x, y + height)
        for row in range(1, GRID_ROWS):
            line_y = round(y + row * height / GRID_ROWS)
            painter.drawLine(x, line_y, x + width, line_y)

    def paint_memory_marks(self, painter):
        board_x, board_y, board_width, board_height = (
            self.memory_board_bounds or (
                0, 0, self.width(), self.height()
            )
        )
        cell_width = board_width / GRID_COLUMNS
        cell_height = board_height / GRID_ROWS
        inset = max(4, round(min(cell_width, cell_height) * 0.045))
        for cell, fruits in self.memory_tracker.marks.items():
            row, column = divmod(cell, GRID_COLUMNS)
            ordered_fruits = sorted(fruits, key=FRUIT_TYPES.index)
            rectangle = QRectF(
                board_x + column * cell_width + inset,
                board_y + row * cell_height + inset,
                cell_width - 2 * inset,
                cell_height - 2 * inset,
            )
            border_width = max(3, round(min(cell_width, cell_height) * 0.025))
            if len(ordered_fruits) == 1:
                painter.setBrush(Qt.NoBrush)
                painter.setPen(QPen(
                    QColor(FRUIT_COLORS[ordered_fruits[0]]),
                    border_width,
                ))
                painter.drawRoundedRect(
                    rectangle,
                    min(cell_width, cell_height) * 0.08,
                    min(cell_width, cell_height) * 0.08,
                )
            else:
                for index, fruit in enumerate(ordered_fruits):
                    painter.setBrush(Qt.NoBrush)
                    painter.setPen(QPen(
                        QColor(FRUIT_COLORS[fruit]),
                        border_width,
                    ))
                    start_angle = round(index * 360 / len(ordered_fruits) * 16)
                    span_angle = round(360 / len(ordered_fruits) * 16)
                    painter.drawArc(rectangle, start_angle, span_angle)
            latest = self.memory_tracker.latest.get(cell)
            if latest is not None:
                icon_inset = max(4, round(min(cell_width, cell_height) * 0.06))
                icon_rectangle = QRect(
                    round(board_x + column * cell_width) + icon_inset,
                    round(board_y + row * cell_height) + icon_inset,
                    round(cell_width) - 2 * icon_inset,
                    round(cell_height) - 2 * icon_inset,
                )
                painter.save()
                painter.setOpacity(0.55)
                painter.drawPixmap(icon_rectangle, self.memory_icons[latest])
                painter.restore()

    def mousePressEvent(self, event):
        if self.mode != "edit" or event.button() != Qt.LeftButton:
            return
        self.drag_position = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
        local = event.position().toPoint()
        margin = 12
        left = local.x() <= margin
        right = local.x() >= self.width() - margin
        top = local.y() <= margin
        bottom = local.y() >= self.height() - margin
        self.resize_direction = (
            ("top" if top else "bottom" if bottom else "")
            + ("left" if left else "right" if right else "")
        )
        self.resizing = bool(self.resize_direction)

    def mouseMoveEvent(self, event):
        if self.mode != "edit":
            return
        local = event.position().toPoint()
        margin = 12
        left = local.x() <= margin
        right = local.x() >= self.width() - margin
        top = local.y() <= margin
        bottom = local.y() >= self.height() - margin
        if not event.buttons() & Qt.LeftButton:
            if (left and top) or (right and bottom):
                self.setCursor(Qt.SizeFDiagCursor)
            elif (right and top) or (left and bottom):
                self.setCursor(Qt.SizeBDiagCursor)
            elif left or right:
                self.setCursor(Qt.SizeHorCursor)
            elif top or bottom:
                self.setCursor(Qt.SizeVerCursor)
            else:
                self.setCursor(Qt.ArrowCursor)
            return
        if self.resizing:
            point = event.globalPosition().toPoint()
            geometry = self.frameGeometry()
            left_edge = geometry.left()
            top_edge = geometry.top()
            right_edge = geometry.right()
            bottom_edge = geometry.bottom()
            if "left" in self.resize_direction:
                left_edge = min(point.x(), right_edge - 300)
            if "right" in self.resize_direction:
                right_edge = max(point.x(), left_edge + 300)
            if "top" in self.resize_direction:
                top_edge = min(point.y(), bottom_edge - 120)
            if "bottom" in self.resize_direction:
                bottom_edge = max(point.y(), top_edge + 120)
            self.setGeometry(QRect(left_edge, top_edge, right_edge - left_edge + 1, bottom_edge - top_edge + 1))
            return
        if self.drag_position:
            self.move(event.globalPosition().toPoint() - self.drag_position)

    def mouseReleaseEvent(self, event):
        self.drag_position = QPoint()
        self.resizing = False
        self.resize_direction = ""
        self.save_geometry()

    def region(self):
        geometry = self.geometry()
        return geometry.x(), geometry.y(), geometry.width(), geometry.height()

    def register_hotkeys(self):
        self.hotkeys.unregister_all()
        if self.app_mode != "quiz":
            return
        bindings = (
            ("capture_hotkey", self.capture_now),
        )
        for key, callback in bindings:
            combination = str(self.settings.get(key, "")).strip()
            if combination:
                self.hotkeys.register(
                    combination,
                    lambda hotkey=key: self.hotkey_requested.emit(hotkey),
                )

    @Slot(str)
    def dispatch_hotkey(self, key):
        if key == "capture_hotkey" and self.app_mode == "quiz":
            self.capture_now()

    def mode_button_for_mode(self, mode):
        return (
            self.memory_mode_button
            if mode == "memory"
            else self.quiz_mode_button
        )

    def set_application_mode(self, mode):
        if mode not in ("quiz", "memory"):
            return
        if mode == self.app_mode:
            self.mode_button_for_mode(mode).setChecked(True)
            return
        self.save_geometry()
        self.memory_generation += 1
        self.memory_timer.stop()
        self.result_timer.stop()
        self.app_mode = mode
        self.settings.set("app_mode", mode)
        self.restore_geometry()
        if mode == "memory":
            self.cover_memory_screen()
        self.setAttribute(
            Qt.WA_TransparentForMouseEvents,
            mode == "memory",
        )
        self.mode_button_for_mode(mode).setChecked(True)
        self.register_hotkeys()
        self.update_action_controls()
        if mode == "memory":
            self.memory_timer.start()
            self.scan_memory()
        elif self.database.count() == 0:
            self.update_database()
        else:
            self.clear_result()
        self.update()
        self.update_toolbar_position()
        self.resize_border.sync_geometry()

    def update_action_controls(self):
        if self.app_mode == "memory":
            self.capture_button.setText("Resetar")
            self.capture_button.setEnabled(True)
            self.result_label.setText("")
            self.result_label.setToolTip(MEMORY_INSTRUCTIONS)
            self.set_memory_status()
            self.resize_border.sync_geometry()
            return
        self.capture_button.setText("Verificar")
        self.capture_button.setEnabled(
            not self.busy and not self.database_updating
        )
        self.result_label.setToolTip("")
        self.resize_border.hide()
        self.set_memory_status()

    def on_action_button_clicked(self):
        if self.app_mode == "memory":
            self.reset_memory()
        else:
            self.capture_now()

    def reset_memory(self):
        if self.app_mode != "memory":
            return
        self.memory_generation += 1
        self.memory_tracker.reset()
        self.update()
        self.set_memory_status("AGUARDANDO...")
        if not self.busy:
            self.scan_memory()

    def scan_memory(self):
        if self.app_mode != "memory" or self.busy:
            return
        self.busy = True
        self.thread_pool.start(MemoryScanWorker(
            self.region(),
            self.memory_recognizer,
            self.memory_generation,
            self.signals,
            self.memory_board_bounds,
        ))

    @Slot(int, list, object)
    def on_memory_scan_finished(self, generation, detections, bounds=None):
        self.busy = False
        if generation != self.memory_generation or self.app_mode != "memory":
            if self.app_mode == "memory":
                self.scan_memory()
            return
        if bounds is None:
            if self.memory_board_bounds is None:
                self.set_memory_status("PROCURANDO GRADE")
            return
        bounds_changed = bounds != self.memory_board_bounds
        self.memory_board_bounds = bounds
        marks_changed = self.memory_tracker.observe(detections)
        if bounds_changed or marks_changed:
            self.update()
        if marks_changed:
            self.set_memory_status()
        if self.result_label.text() == "ERRO":
            self.set_memory_status()

    @Slot(int, str)
    def on_memory_scan_error(self, generation, message):
        self.busy = False
        if generation == self.memory_generation and self.app_mode == "memory":
            self.set_memory_status("ERRO", message)

    def set_memory_status(self, text=None, tooltip=None):
        if self.app_mode != "memory":
            return
        if text is None:
            positions = len(self.memory_tracker.marks)
            text = f"{positions} POSIÇÕES"
        self.result_label.setText(text)
        self.result_label.setToolTip(tooltip or MEMORY_INSTRUCTIONS)
        self.result_label.setStyleSheet(
            """
            QLabel {
                color: white;
                background: rgba(24,28,34,238);
                border: 2px solid #718096;
                border-radius: 10px;
                padding: 8px;
                font-size: 18px;
                font-weight: 800;
            }
            """
        )
        self.result_label.show()
        self.result_timer.stop()

    def capture_now(self):
        if self.app_mode != "quiz":
            return
        if self.busy:
            return
        self.busy = True
        self.capture_button.setEnabled(False)
        self.show_result_text("VERIFICANDO...", "#2563EB")
        worker = CaptureWorker(
            self.region(),
            self.settings.get("ocr_languages", ["pt", "en", "es"]),
            self.answer_records,
            self.answer_matcher,
            self.signals,
        )
        self.thread_pool.start(worker)

    @Slot(dict)
    def on_capture_finished(self, match):
        self.busy = False
        if self.app_mode != "quiz":
            return
        self.capture_button.setEnabled(True)
        recognized = match.pop("recognized_text", "")
        status = match["status"]
        if status == "true":
            label, color = "VERDADEIRO", "#18864B"
        elif status == "false":
            label, color = "FALSO", "#A93232"
        else:
            label, color = "NÃO REGISTRADO", "#6B7280"
        matched = match.get("matched_text") or ""
        self.show_result_text(label, color)
        self.history.add(
            recognized,
            matched or None,
            status,
            float(match.get("similarity", 0.0)),
            match.get("language"),
        )

    @Slot(str)
    def on_capture_error(self, message):
        self.busy = False
        if self.app_mode != "quiz":
            return
        self.capture_button.setEnabled(True)
        self.show_result_text("ERRO", "#A93232", message)

    def show_result_text(self, text, color, tooltip=""):
        font_size = int(self.settings.get("result_font_size", 18))
        self.result_label.setText(text)
        self.result_label.setToolTip(tooltip)
        self.result_label.setStyleSheet(
            f"""
            QLabel {{
                color: white;
                background: rgba(24,28,34,238);
                border: 2px solid {color};
                border-radius: 10px;
                padding: 8px;
                font-size: {font_size}px;
                font-weight: 800;
            }}
            """
        )
        self.result_label.show()
        self.result_label.raise_()
        if not bool(self.settings.get("result_keep_open", False)):
            duration = max(1, int(self.settings.get("result_duration", 5)))
            self.result_timer.start(duration * 1000)

    def clear_result(self):
        if self.app_mode == "memory":
            self.set_memory_status()
            return
        self.result_label.clear()
        self.result_label.setToolTip("")
        self.result_label.setStyleSheet(
            """
            QLabel {
                color: white;
                background: rgba(24,28,34,238);
                border: 2px solid #718096;
                border-radius: 10px;
                padding: 8px;
                font-size: 18px;
                font-weight: 800;
            }
            """
        )

    def update_database(self):
        if self.app_mode != "quiz":
            return
        if self.database_updating:
            return
        self.database_updating = True
        self.capture_button.setEnabled(False)
        self.show_result_text("ATUALIZANDO DATABASE...", "#2563EB")
        self.thread_pool.start(DatabaseUpdateWorker(self.database, self.signals))

    @Slot(int, str)
    def on_update_finished(self, count, message):
        self.database_updating = False
        self.answer_records = self.database.all_records()
        self.capture_button.setEnabled(
            self.app_mode == "memory" or not self.busy
        )
        if self.app_mode != "quiz":
            return
        self.clear_result()

    @Slot(str)
    def on_update_error(self, message):
        self.database_updating = False
        self.capture_button.setEnabled(
            self.app_mode == "memory" or not self.busy
        )
        if self.app_mode != "quiz":
            return
        self.show_result_text("ERRO", "#A93232", message)

    def closeEvent(self, event):
        self.save_geometry()
        self.memory_timer.stop()
        self.hotkeys.unregister_all()
        self.toolbar_window.close()
        self.mode_window.close()
        self.resize_border.close()
        event.accept()
