from pathlib import Path
import sys

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from core.database import Database
from core.settings import Settings
from core.history import History
from ui.capture_overlay import CaptureOverlay


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("GLA Foxy Event")
    app.setApplicationDisplayName("GLA Foxy Event")
    app.setWindowIcon(QIcon(str(
        Path(__file__).resolve().parent / "data" / "icon.png"
    )))

    settings = Settings()
    database = Database()
    history = History()
    window = CaptureOverlay(settings, database, history)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
