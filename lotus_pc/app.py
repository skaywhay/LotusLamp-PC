from __future__ import annotations

import sys

from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication

from .main_window import MainWindow

SINGLE_INSTANCE_KEY = "LotusLampX_SingleInstance_v1"


def _notify_running_instance(server_name: str = SINGLE_INSTANCE_KEY) -> bool:
    """If another instance is already running, ask it to show/raise its window and return True."""
    try:
        sock = QLocalSocket()
        sock.connectToServer(server_name)
        if sock.waitForConnected(250):
            sock.write(b"ACTIVATE\n")
            sock.flush()
            sock.waitForBytesWritten(250)
            sock.disconnectFromServer()
            return True
    except Exception:
        pass
    return False


def _start_instance_server(window: MainWindow, server_name: str = SINGLE_INSTANCE_KEY) -> QLocalServer | None:
    try:
        QLocalServer.removeServer(server_name)
        server = QLocalServer(window)
        if not server.listen(server_name):
            return None

        def _on_new_connection() -> None:
            while server.hasPendingConnections():
                conn = server.nextPendingConnection()
                if conn is None:
                    continue
                try:
                    conn.waitForReadyRead(150)
                    _ = bytes(conn.readAll())
                    conn.disconnectFromServer()
                    conn.deleteLater()
                except Exception:
                    pass
                window._restore_from_tray()

        server.newConnection.connect(_on_new_connection)
        return server
    except Exception:
        return None


def main(argv: list[str] | None = None) -> int:
    args = sys.argv if argv is None else argv
    check_mode = "--check" in args

    app = QApplication(args)
    app.setStyle("Fusion")
    app.setApplicationName("LotusLamp X")
    app.setQuitOnLastWindowClosed(False)

    if not check_mode and _notify_running_instance():
        return 0

    window = MainWindow(auto_connect=not check_mode, persist_config=not check_mode)
    if check_mode:
        window.show()
        app.processEvents()
        window._force_quit = True
        window._cleanup()
        window.close()
        return 0

    server = _start_instance_server(window)
    if server is not None:
        app.aboutToQuit.connect(server.close)

    window.show()
    return app.exec()
