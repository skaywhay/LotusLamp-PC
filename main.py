import ctypes
import os
from pathlib import Path
import sys
import traceback


def _report_fatal_error(exc: BaseException) -> None:
    appdata = os.environ.get("APPDATA")
    log_dir = Path(appdata) / "LotusLampX" if appdata else Path.home()
    log_path = log_dir / "crash.log"
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
        log_path.write_text(traceback.format_exc(), encoding="utf-8")
    except Exception:
        pass

    if "--check" not in sys.argv:
        try:
            msg = (
                f"Не удалось запустить LotusLamp X:\n\n{exc}\n\n"
                f"Подробности сохранены в:\n{log_path}"
            )
            ctypes.windll.user32.MessageBoxW(0, msg, "LotusLamp X — Ошибка запуска", 0x10)
        except Exception:
            pass


if __name__ == "__main__":
    try:
        from lotus_pc.app import main

        raise SystemExit(main(sys.argv))
    except SystemExit:
        raise
    except Exception as exc:
        _report_fatal_error(exc)
        raise SystemExit(1)
