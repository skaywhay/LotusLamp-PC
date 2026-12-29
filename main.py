import ctypes
from datetime import datetime
import json
import locale
import os
from pathlib import Path
import sys
import traceback

# Cap BLAS/OpenMP worker thread pools before numpy is ever imported
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")

MAX_CRASH_LOG_BYTES = 200_000


def _detect_ui_lang() -> str:
    try:
        appdata = os.environ.get("APPDATA")
        candidates = []
        if appdata:
            candidates.append(Path(appdata) / "LotusLampX" / "config.json")
        candidates.append(Path(__file__).resolve().parent / "config.json")
        for cfg_path in candidates:
            if cfg_path.exists():
                data = json.loads(cfg_path.read_text(encoding="utf-8"))
                if isinstance(data, dict) and str(data.get("language", "")).lower() in ("ru", "en"):
                    return str(data["language"]).lower()
    except Exception:
        pass
    try:
        loc = (locale.getlocale()[0] or "").lower()
        if loc.startswith("ru"):
            return "ru"
    except Exception:
        pass
    return "en"


def _report_fatal_error(exc: BaseException) -> None:
    appdata = os.environ.get("APPDATA")
    log_dir = Path(appdata) / "LotusLampX" if appdata else Path.home()
    log_path = log_dir / "crash.log"
    try:
        from lotus_pc.version import __version__
    except Exception:
        __version__ = "unknown"

    try:
        log_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().isoformat(timespec="seconds")
        entry = f"\n=== LotusLamp X v{__version__} | {ts} ===\n{traceback.format_exc()}\n"
        existing = ""
        if log_path.exists():
            raw = log_path.read_text(encoding="utf-8", errors="replace")
            if len(raw) > MAX_CRASH_LOG_BYTES:
                raw = raw[-MAX_CRASH_LOG_BYTES // 2 :]
            existing = raw
        log_path.write_text(existing + entry, encoding="utf-8")
    except Exception:
        pass

    if "--check" not in sys.argv:
        try:
            lang = _detect_ui_lang()
            if lang == "ru":
                title = "LotusLamp X — Ошибка запуска"
                msg = (
                    f"Не удалось запустить LotusLamp X:\n\n{exc}\n\n"
                    f"Подробности сохранены в:\n{log_path}"
                )
            else:
                title = "LotusLamp X — Startup Error"
                msg = (
                    f"Failed to start LotusLamp X:\n\n{exc}\n\n"
                    f"Details saved to:\n{log_path}"
                )
            ctypes.windll.user32.MessageBoxW(0, msg, title, 0x10)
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
