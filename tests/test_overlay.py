import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QColor, QImage, QMouseEvent, QPainter
from PySide6.QtWidgets import QApplication, QPushButton

from core.settings import Settings
from ui.capture_overlay import CaptureOverlay


class StubDatabase:
    def count(self):
        return 1

    def last_updated(self):
        return "test"

    def all_records(self):
        return []


class StubHistory:
    def __init__(self):
        self.entries = []

    def list(self, query="", result_filter="all"):
        return []

    def add(self, recognized_text, matched_text, result, similarity, language):
        self.entries.append(
            (recognized_text, matched_text, result, similarity, language)
        )

    def clear(self):
        pass


class StubHotkeys:
    def __init__(self):
        self.registered = []

    def unregister_all(self):
        self.registered.clear()

    def register(self, combination, callback):
        self.registered.append(combination)
        return True


def test_overlay_starts_editable_with_fixed_bottom_controls(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr("ui.capture_overlay.HotkeyManager", StubHotkeys)
    settings = Settings(tmp_path / "settings.json")
    settings.data["overlay"].update(
        {"x": 100, "y": 100, "width": 600, "height": 200, "mode": "edit"}
    )

    overlay = CaptureOverlay(settings, StubDatabase(), StubHistory())
    try:
        assert overlay.mode == "edit"
        assert overlay.toolbar_window.isVisible()
        assert overlay.toolbar.isVisible()
        assert not overlay.testAttribute(Qt.WA_TransparentForMouseEvents)
        assert overlay.hotkeys.registered == ["F6"]
        assert overlay.toolbar_window.geometry().top() > (
            overlay.geometry().top() + overlay.geometry().height()
        )
        assert [
            button.text()
            for button in overlay.toolbar.findChildren(QPushButton)
        ] == ["Verificar", "Fechar"]
        captures = []
        overlay.capture_now = lambda: captures.append("capture")
        overlay.dispatch_hotkey("capture_hotkey")
        assert captures == ["capture"]
    finally:
        overlay.close()
        app.processEvents()


def test_no_hotkey_can_toggle_edit_mode(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr("ui.capture_overlay.HotkeyManager", StubHotkeys)
    settings = Settings(tmp_path / "settings.json")
    overlay = CaptureOverlay(settings, StubDatabase(), StubHistory())
    try:
        overlay.dispatch_hotkey("edit_hotkey")
        assert overlay.mode == "edit"
        assert overlay.hotkeys.registered == ["F6"]
    finally:
        overlay.close()
        app.processEvents()


def test_edit_mode_allows_resizing_capture_frame(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr("ui.capture_overlay.HotkeyManager", StubHotkeys)
    settings = Settings(tmp_path / "settings.json")
    settings.data["overlay"].update({"x": 100, "y": 100, "width": 600, "height": 200})
    overlay = CaptureOverlay(settings, StubDatabase(), StubHistory())
    try:
        overlay.mousePressEvent(QMouseEvent(
            QEvent.MouseButtonPress,
            QPointF(599, 100),
            QPointF(699, 200),
            Qt.LeftButton,
            Qt.LeftButton,
            Qt.NoModifier,
        ))
        overlay.mouseMoveEvent(QMouseEvent(
            QEvent.MouseMove,
            QPointF(699, 100),
            QPointF(799, 200),
            Qt.NoButton,
            Qt.LeftButton,
            Qt.NoModifier,
        ))
        overlay.mouseReleaseEvent(QMouseEvent(
            QEvent.MouseButtonRelease,
            QPointF(699, 100),
            QPointF(799, 200),
            Qt.LeftButton,
            Qt.NoButton,
            Qt.NoModifier,
        ))

        assert overlay.width() == 700
        assert overlay.height() == 200
        assert settings.get("overlay")["width"] == 700
    finally:
        overlay.close()
        app.processEvents()


def test_toolbar_and_buttons_can_drag_the_application(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr("ui.capture_overlay.HotkeyManager", StubHotkeys)
    settings = Settings(tmp_path / "settings.json")
    settings.data["overlay"].update({"x": 100, "y": 100, "width": 600, "height": 200})
    overlay = CaptureOverlay(settings, StubDatabase(), StubHistory())
    try:
        start = overlay.pos()
        overlay.toolbar.mousePressEvent(QMouseEvent(
            QEvent.MouseButtonPress,
            QPointF(10, 10),
            QPointF(500, 500),
            Qt.LeftButton,
            Qt.LeftButton,
            Qt.NoModifier,
        ))
        overlay.toolbar.mouseMoveEvent(QMouseEvent(
            QEvent.MouseMove,
            QPointF(30, 25),
            QPointF(520, 515),
            Qt.NoButton,
            Qt.LeftButton,
            Qt.NoModifier,
        ))
        overlay.toolbar.mouseReleaseEvent(QMouseEvent(
            QEvent.MouseButtonRelease,
            QPointF(30, 25),
            QPointF(520, 515),
            Qt.LeftButton,
            Qt.NoButton,
            Qt.NoModifier,
        ))
        assert overlay.pos() == start + QPoint(20, 15)

        start = overlay.pos()
        overlay.capture_button.mousePressEvent(QMouseEvent(
            QEvent.MouseButtonPress,
            QPointF(10, 10),
            QPointF(600, 600),
            Qt.LeftButton,
            Qt.LeftButton,
            Qt.NoModifier,
        ))
        overlay.capture_button.mouseMoveEvent(QMouseEvent(
            QEvent.MouseMove,
            QPointF(25, 20),
            QPointF(615, 610),
            Qt.NoButton,
            Qt.LeftButton,
            Qt.NoModifier,
        ))
        overlay.capture_button.mouseReleaseEvent(QMouseEvent(
            QEvent.MouseButtonRelease,
            QPointF(25, 20),
            QPointF(615, 610),
            Qt.LeftButton,
            Qt.NoButton,
            Qt.NoModifier,
        ))
        assert overlay.pos() == start + QPoint(15, 10)
        assert not overlay.busy
    finally:
        overlay.close()
        app.processEvents()


def test_result_displays_only_verdict_while_history_keeps_ocr_details(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr("ui.capture_overlay.HotkeyManager", StubHotkeys)
    settings = Settings(tmp_path / "settings.json")
    history = StubHistory()
    overlay = CaptureOverlay(settings, StubDatabase(), history)
    try:
        assert overlay.result_label.isVisible()
        assert overlay.result_label.text() == ""
        initial_capture_geometry = overlay.capture_button.geometry()
        initial_close_geometry = overlay.close_button.geometry()

        overlay.on_capture_finished({
            "status": "true",
            "matched_text": "A resposta oficial",
            "similarity": 97.0,
            "language": "pt",
            "recognized_text": "Texto lido pela captura",
        })
        assert overlay.result_label.text() == "VERDADEIRO"
        assert overlay.capture_button.geometry() == initial_capture_geometry
        assert overlay.close_button.geometry() == initial_close_geometry
        assert "OCR" not in overlay.result_label.text()
        assert history.entries[-1] == (
            "Texto lido pela captura",
            "A resposta oficial",
            "true",
            97.0,
            "pt",
        )

        overlay.on_capture_finished({
            "status": "false",
            "matched_text": "Outra resposta oficial",
            "similarity": 96.0,
            "language": "en",
            "recognized_text": "Outro texto lido",
        })
        assert overlay.result_label.text() == "FALSO"
        assert "Outro texto lido" not in overlay.result_label.text()

        overlay.on_capture_finished({
            "status": "not_found",
            "similarity": 42.0,
            "recognized_text": "Uma pergunta que nao consta da base",
        })
        assert overlay.result_label.text() == "NÃO REGISTRADO"
    finally:
        overlay.close()
        app.processEvents()


def test_memory_mode_has_its_own_reset_action_and_click_through_frame(
    tmp_path, monkeypatch
):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr("ui.capture_overlay.HotkeyManager", StubHotkeys)
    settings = Settings(tmp_path / "settings.json")
    settings.data["overlay"].update(
        {"x": 100, "y": 100, "width": 600, "height": 200}
    )
    overlay = CaptureOverlay(settings, StubDatabase(), StubHistory())
    overlay.scan_memory = lambda: None
    try:
        assert overlay.quiz_mode_button.isChecked()
        overlay.memory_mode_button.click()

        assert overlay.app_mode == "memory"
        assert overlay.testAttribute(Qt.WA_TransparentForMouseEvents)
        assert overlay.memory_timer.isActive()
        assert overlay.capture_button.text() == "Resetar"
        assert overlay.geometry() == overlay.screen().geometry()
        assert overlay.region() == (
            overlay.geometry().x(),
            overlay.geometry().y(),
            overlay.geometry().width(),
            overlay.geometry().height(),
        )
        assert [
            button.text()
            for button in overlay.toolbar.findChildren(QPushButton)
        ] == ["Resetar", "Fechar"]
        assert overlay.quiz_mode_button.parent() is overlay.toolbar
        assert overlay.memory_mode_button.parent() is overlay.toolbar
        assert (
            overlay.toolbar.layout().indexOf(overlay.quiz_mode_button)
            < overlay.toolbar.layout().indexOf(overlay.memory_mode_button)
            < overlay.toolbar.layout().indexOf(overlay.capture_button)
            < overlay.toolbar.layout().indexOf(overlay.close_button)
        )
        screen_geometry = overlay.screen().geometry()
        assert overlay.toolbar_window.geometry().left() >= screen_geometry.left()
        assert overlay.toolbar_window.geometry().right() <= screen_geometry.right()
        assert overlay.toolbar_window.geometry().top() >= screen_geometry.top()
        assert overlay.toolbar_window.geometry().bottom() <= screen_geometry.bottom()
        assert not overlay.resize_border.isVisible()
        assert overlay.hotkeys.registered == []

        overlay.memory_tracker.marks[0] = {"blue"}
        overlay.memory_tracker.latest[0] = "blue"
        overlay.reset_memory()
        assert overlay.memory_tracker.marks == {}
        assert overlay.memory_tracker.latest == {}
        visible = ["blue"] + [None] * 11
        assert overlay.memory_tracker.observe(visible)
        assert overlay.memory_tracker.marks == {0: {"blue"}}
        assert overlay.result_label.text() == "AGUARDANDO..."

        overlay.quiz_mode_button.click()
        assert overlay.app_mode == "quiz"
        assert overlay.quiz_mode_button.isChecked()
        assert not overlay.testAttribute(Qt.WA_TransparentForMouseEvents)
        assert not overlay.memory_timer.isActive()
        assert overlay.capture_button.text() == "Verificar"
        assert not overlay.resize_border.isVisible()
        assert overlay.hotkeys.registered == ["F6"]
        assert overlay.width() == 600
    finally:
        overlay.close()
        app.processEvents()


def test_memory_marks_redraw_when_the_detected_board_moves(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr("ui.capture_overlay.HotkeyManager", StubHotkeys)
    overlay = CaptureOverlay(
        Settings(tmp_path / "settings.json"), StubDatabase(), StubHistory()
    )
    overlay.scan_memory = lambda: None
    try:
        overlay.set_application_mode("memory")
        detections = ["blue"] + [None] * 11
        overlay.on_memory_scan_finished(
            overlay.memory_generation, detections, (10, 20, 400, 300)
        )
        assert overlay.memory_tracker.marks == {0: {"blue"}}

        updates = []
        monkeypatch.setattr(overlay, "update", lambda: updates.append(True))
        overlay.on_memory_scan_finished(
            overlay.memory_generation, detections, (30, 40, 400, 300)
        )

        assert overlay.memory_board_bounds == (30, 40, 400, 300)
        assert updates

        overlay.on_memory_scan_finished(
            overlay.memory_generation, detections, (36, 46, 406, 306)
        )
        assert overlay.memory_board_bounds == (33, 43, 403, 303)

        overlay.on_memory_scan_finished(
            overlay.memory_generation, [None] * 12, None
        )
        assert overlay.memory_tracker.marks == {0: {"blue"}}
        assert overlay.memory_board_bounds == (33, 43, 403, 303)
        assert not overlay.memory_board_visible
    finally:
        overlay.close()
        app.processEvents()


def test_memory_mode_draws_four_by_three_alignment_guides(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr("ui.capture_overlay.HotkeyManager", StubHotkeys)
    overlay = CaptureOverlay(
        Settings(tmp_path / "settings.json"), StubDatabase(), StubHistory()
    )
    overlay.scan_memory = lambda: None
    try:
        overlay.set_application_mode("memory")
        image = QImage(
            overlay.width(),
            overlay.height(),
            QImage.Format_ARGB32,
        )
        image.fill(Qt.transparent)
        overlay.render(image)

        assert image.pixelColor(
            image.width() // 4, image.height() // 2
        ).alpha() == 0

        overlay.memory_board_bounds = (
            0, 0, overlay.width(), overlay.height()
        )
        overlay.memory_board_visible = True
        image.fill(Qt.transparent)
        overlay.render(image)

        for column in range(1, 4):
            x = round(column * overlay.width() / 4)
            assert any(image.pixelColor(x, y).alpha() for y in range(image.height()))
        for row in range(1, 3):
            y = round(row * overlay.height() / 3)
            assert any(image.pixelColor(x, y).alpha() for x in range(image.width()))
        assert "tela inteira" in overlay.memory_mode_button.toolTip()
    finally:
        overlay.close()
        app.processEvents()


def test_fruit_overlay_fills_cell_with_transparency(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr("ui.capture_overlay.HotkeyManager", StubHotkeys)
    overlay = CaptureOverlay(
        Settings(tmp_path / "settings.json"), StubDatabase(), StubHistory()
    )
    try:
        overlay.memory_board_bounds = (
            0, 0, overlay.width(), overlay.height()
        )
        overlay.memory_board_visible = True
        overlay.memory_tracker.marks[0] = {"blue"}
        overlay.memory_tracker.latest[0] = "blue"
        image = QImage(
            overlay.width(),
            overlay.height(),
            QImage.Format_ARGB32,
        )
        image.fill(Qt.transparent)
        painter = QPainter(image)
        overlay.paint_memory_marks(painter)
        painter.end()

        center = image.pixelColor(overlay.width() // 8, overlay.height() // 6)
        assert 128 <= center.alpha() < 200
    finally:
        overlay.close()
        app.processEvents()


def test_memory_mark_border_uses_the_background_category_color(
    tmp_path, monkeypatch
):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr("ui.capture_overlay.HotkeyManager", StubHotkeys)
    overlay = CaptureOverlay(
        Settings(tmp_path / "settings.json"), StubDatabase(), StubHistory()
    )
    try:
        overlay.memory_board_bounds = (0, 0, 400, 300)
        overlay.memory_tracker.marks[0] = {"purple"}
        image = QImage(400, 300, QImage.Format_ARGB32)
        image.fill(Qt.transparent)
        painter = QPainter(image)
        overlay.paint_memory_marks(painter)
        painter.end()

        assert image.pixelColor(50, 5) == QColor("#C084FC")
    finally:
        overlay.close()
        app.processEvents()


def test_memory_status_updates_when_a_fruit_location_is_confirmed(
    tmp_path, monkeypatch
):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr("ui.capture_overlay.HotkeyManager", StubHotkeys)
    settings = Settings(tmp_path / "settings.json")
    overlay = CaptureOverlay(settings, StubDatabase(), StubHistory())
    overlay.scan_memory = lambda: None
    try:
        overlay.set_application_mode("memory")
        detections = ["blue"] + [None] * 11

        bounds = (0, 0, overlay.width(), overlay.height())
        overlay.on_memory_scan_finished(
            overlay.memory_generation, detections, bounds
        )
        assert overlay.memory_tracker.marks == {0: {"blue"}}
        assert overlay.result_label.text() == "1 POSIÇÕES"
        assert "tela inteira" in overlay.result_label.toolTip()
    finally:
        overlay.close()
        app.processEvents()


def test_reset_action_stays_enabled_during_database_updates(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr("ui.capture_overlay.HotkeyManager", StubHotkeys)
    settings = Settings(tmp_path / "settings.json")
    overlay = CaptureOverlay(settings, StubDatabase(), StubHistory())
    overlay.scan_memory = lambda: None
    try:
        overlay.database_updating = True
        overlay.set_application_mode("memory")
        assert overlay.capture_button.isEnabled()

        overlay.set_application_mode("quiz")
        assert not overlay.capture_button.isEnabled()
        overlay.on_update_finished(1, "Atualizacao concluida")
        assert overlay.capture_button.isEnabled()
    finally:
        overlay.close()
        app.processEvents()
