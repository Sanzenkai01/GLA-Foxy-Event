from PySide6.QtWidgets import (
    QComboBox, QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QTableWidget, QTableWidgetItem, QVBoxLayout,
)


class HistoryWindow(QFrame):
    def __init__(self, history):
        super().__init__()
        self.history = history
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        header = QHBoxLayout()
        header.addWidget(QLabel("Historico"))
        close = QPushButton("Fechar")
        close.setFixedHeight(26)
        close.clicked.connect(self.hide)
        header.addStretch()
        header.addWidget(close)
        layout.addLayout(header)
        controls = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Pesquisar...")
        self.filter = QComboBox()
        self.filter.addItems(["all", "true", "false", "not_found"])
        self.refresh_button = QPushButton("Atualizar")
        self.clear_button = QPushButton("Limpar")
        controls.addWidget(QLabel("Pesquisa"))
        controls.addWidget(self.search)
        controls.addWidget(QLabel("Resultado"))
        controls.addWidget(self.filter)
        controls.addWidget(self.refresh_button)
        controls.addWidget(self.clear_button)
        layout.addLayout(controls)
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels([
            "Data", "Texto reconhecido", "Texto encontrado", "Resultado",
            "Similaridade", "Idioma", "ID",
        ])
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table)
        self.search.textChanged.connect(self.refresh)
        self.filter.currentTextChanged.connect(self.refresh)
        self.refresh_button.clicked.connect(self.refresh)
        self.clear_button.clicked.connect(self.clear)
        self.refresh()
        self.setStyleSheet(
            "QFrame { background: rgba(28,32,38,248); border: 1px solid #697586;"
            " border-radius: 10px; }"
            " QLabel { color: white; }"
            " QLineEdit, QComboBox { background: #303741; color: white;"
            " border: 1px solid #697586; border-radius: 5px; padding: 4px; }"
            " QPushButton { color: white; background: #3d4652; border-radius: 5px;"
            " border: 1px solid #697586; padding: 5px 10px; }"
            " QTableWidget { background: #252a31; color: white; "
            "gridline-color: #697586; }"
            " QHeaderView::section { background: #3d4652; color: white;"
            " border: 1px solid #697586; }"
        )

    def refresh(self) -> None:
        rows = self.history.list(self.search.text().strip(), self.filter.currentText())
        self.table.setRowCount(len(rows))
        for row_index, row in enumerate(rows):
            values = [
                row["created_at"], row["recognized_text"], row["matched_text"] or "",
                row["result"], f'{row["similarity"]:.1f}',
                row["language"] or "", str(row["id"]),
            ]
            for column, value in enumerate(values):
                self.table.setItem(row_index, column, QTableWidgetItem(value))

    def clear(self) -> None:
        if self.clear_button.text() != "Confirmar":
            self.clear_button.setText("Confirmar")
            return
        if self.clear_button.text() == "Confirmar":
            self.history.clear()
            self.clear_button.setText("Limpar")
            self.refresh()
