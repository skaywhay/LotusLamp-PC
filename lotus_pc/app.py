from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from .main_window import MainWindow


def main(argv: list[str] | None = None) -> int:
    args = sys.argv if argv is None else argv
    check_mode = "--check" in args

    app = QApplication(args)
    app.setStyle("Fusion")
    app.setApplicationName("LotusLamp X")
    app.setQuitOnLastWindowClosed(False)

    window = MainWindow(auto_connect=not check_mode)
    if check_mode:
        window.show()
        app.processEvents()
        window._cleanup()
        window.close()
        return 0

    window.show()
    return app.exec()
