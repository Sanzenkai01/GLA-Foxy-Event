from PySide6.QtWidgets import (
    QCheckBox, QDoubleSpinBox, QFormLayout, QFrame,
    QHBoxLayout, QLabel, QLineEdit, QPushButton, QSpinBox, QVBoxLayout,
)
from PySide6.QtCore import Signal


class SettingsWindow(QFrame):
    settings_saved = Signal()

    def __init__(self, settings):
        super().__init__()
        self.settings = settings
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        header = QHBoxLayout()
        header.addWidget(QLabel("Configuracoes"))
        close = QPushButton("Fechar")
        close.setFixedHeight(26)
        close.clicked.connect(self.hide)
        header.addStretch()
        header.addWidget(close)
        layout.addLayout(header)
        self.database_status = QLabel("Database")
        form = QFormLayout()
        self.capture_hotkey = QLineEdit(settings.get("capture_hotkey", "F6"))
        self.toggle_hotkey = QLineEdit(settings.get("toggle_overlay_hotkey", "F8"))
        self.main_hotkey = QLineEdit(settings.get("main_window_hotkey", "F9"))
        self.languages = QLineEdit(",".join(settings.get("ocr_languages", ["pt", "en", "es"])))
        self.minimum = QDoubleSpinBox()
        self.minimum.setRange(50.0, 100.0)
        self.minimum.setValue(float(settings.get("minimum_similarity", 85)))
        self.opacity = QSpinBox()
        self.opacity.setRange(20, 255)
        self.opacity.setValue(int(settings.get("overlay_opacity", 255)))
        self.border_width = QSpinBox()
        self.border_width.setRange(1, 10)
        self.border_width.setValue(int(settings.get("overlay_width", 3)))
        self.border_color = QLineEdit(settings.get("overlay_color", "#00D4FF"))
        self.duration = QSpinBox()
        self.duration.setRange(1, 300)
        self.duration.setValue(int(settings.get("result_duration", 5)))
        self.keep_open = QCheckBox("Manter resultado aberto")
        self.keep_open.setChecked(bool(settings.get("result_keep_open", False)))
        self.auto_update = QCheckBox("Atualizacao automatica")
        self.auto_update.setChecked(bool(settings.get("auto_update", True)))
        self.save_captures = QCheckBox("Salvar imagens capturadas")
        self.save_captures.setChecked(bool(settings.get("save_captures", False)))
        form.addRow("Capturar", self.capture_hotkey)
        form.addRow("Mostrar/ocultar", self.toggle_hotkey)
        form.addRow("Abrir janela", self.main_hotkey)
        form.addRow("Idiomas OCR", self.languages)
        form.addRow("Similaridade minima", self.minimum)
        form.addRow("Opacidade moldura", self.opacity)
        form.addRow("Espessura borda", self.border_width)
        form.addRow("Cor borda", self.border_color)
        form.addRow("Duracao resultado (s)", self.duration)
        form.addRow("", self.keep_open)
        form.addRow("", self.auto_update)
        form.addRow("", self.save_captures)
        layout.addWidget(self.database_status)
        layout.addLayout(form)
        buttons = QHBoxLayout()
        cancel = QPushButton("Cancelar")
        save = QPushButton("Salvar")
        cancel.clicked.connect(self.hide)
        save.clicked.connect(self.save)
        buttons.addStretch()
        buttons.addWidget(cancel)
        buttons.addWidget(save)
        layout.addLayout(buttons)
        self.setStyleSheet(
            "QFrame { background: rgba(28,32,38,248); border: 1px solid #697586;"
            " border-radius: 10px; }"
            " QLabel { color: white; }"
            " QLineEdit, QDoubleSpinBox, QSpinBox { background: #303741; color: white;"
            " border: 1px solid #697586; border-radius: 5px; padding: 4px; }"
            " QCheckBox { color: white; }"
            " QPushButton { color: white; background: #3d4652; border-radius: 5px;"
            " border: 1px solid #697586; padding: 5px 10px; }"
        )

    def save(self) -> None:
        values = {
            "capture_hotkey": self.capture_hotkey.text().strip().upper(),
            "toggle_overlay_hotkey": self.toggle_hotkey.text().strip().upper(),
            "main_window_hotkey": self.main_hotkey.text().strip().upper(),
            "ocr_languages": [item.strip() for item in self.languages.text().split(",") if item.strip()],
            "minimum_similarity": self.minimum.value(),
            "overlay_opacity": self.opacity.value(),
            "overlay_width": self.border_width.value(),
            "overlay_color": self.border_color.text().strip(),
            "result_duration": self.duration.value(),
            "result_keep_open": self.keep_open.isChecked(),
            "auto_update": self.auto_update.isChecked(),
            "save_captures": self.save_captures.isChecked(),
        }
        for key, value in values.items():
            self.settings.set(key, value)
        self.settings_saved.emit()
        self.hide()

    def refresh_values(self) -> None:
        self.capture_hotkey.setText(self.settings.get("capture_hotkey", "F6"))
        self.toggle_hotkey.setText(self.settings.get("toggle_overlay_hotkey", "F8"))
        self.main_hotkey.setText(self.settings.get("main_window_hotkey", "F9"))
