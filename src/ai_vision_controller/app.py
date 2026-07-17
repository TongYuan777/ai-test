"""PySide6 application entry point."""

import sys

from PySide6.QtWidgets import QApplication

from ai_vision_controller.ui.main_window import MainWindow


def run_app(argv: list[str] | None = None) -> int:
    """Initialize and run the Qt application."""
    app = QApplication(argv or [])
    app.setApplicationName("AI Vision Controller")
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(run_app(sys.argv))
