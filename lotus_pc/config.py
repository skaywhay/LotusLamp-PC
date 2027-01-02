from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import shutil
import sys
from typing import Any
import winreg

APP_NAME = "LotusLampX"
RUN_REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
CONFIG_VERSION = 1


def _resolve_config_path() -> Path:
    if getattr(sys, "frozen", False):
        appdata = os.environ.get("APPDATA")
        base = Path(appdata) / APP_NAME if appdata else Path(sys.executable).resolve().parent
        base.mkdir(parents=True, exist_ok=True)
        target = base / "config.json"
        if not target.exists():
            # Migrate legacy config.json if present next to the exe or project root
            exe_dir = Path(sys.executable).resolve().parent
            for candidate in (
                exe_dir / "config.json",
                exe_dir.parent.parent / "config.json",
            ):
                if candidate.exists() and candidate.is_file():
                    try:
                        shutil.copy2(candidate, target)
                        break
                    except Exception:
                        pass
        return target
    return Path(__file__).resolve().parent.parent / "config.json"


CONFIG_PATH = _resolve_config_path()

DEFAULT_CONFIG: dict[str, Any] = {
    "config_version": CONFIG_VERSION,
    "language": "ru",
    "device_address": "",
    "device_name": "",
    "protocol": "auto",
    "color_order": "RGB",
    "power_variant": "standard",
    "power_on": True,
    "last_color": [255, 80, 0],
    "brightness": 100,
    "last_effect_id": None,
    "effect_speed": 60,
    "favorite_effects": [],
    "gamma_enabled": False,
    "gamma_value": 2.0,
    "ble_interval_ms": 40,
    "restore_state_on_connect": True,
    "window_geometry": None,
    "user_presets": [],
    "ambilight": {
        "monitor": 1,
        "zone": "edges",
        "fps": 20,
        "smoothing": 0.35,
        "saturation": 1.45,
        "brightness": 1.0,
        "min_brightness": 0.03,
        "black_screen_off_sec": 0,
    },
    "audio": {
        "mode": "kick_flash",
        "sensitivity": 1.6,
        "reactivity": 0.65,
        "brightness": 1.0,
        "min_brightness": 0.12,
        "fixed_brightness": False,
        "source_kind": "device",
        "target_exe": "",
        "device_index": None,
        "noise_gate": 0.0015,
        "palette": "rainbow",
        "custom_color": [255, 80, 0],
        "silence_fallback": False,
    },
    "auto_connect": True,
    "minimize_to_tray": True,
    "check_updates": True,
}


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def normalize_user_preset(item: Any) -> dict[str, Any] | None:
    """Normalize legacy ([r, g, b] or {'rgb': ...}) and extended preset entries."""
    name = ""
    brightness = 100
    rgb_raw: Any = None
    if isinstance(item, dict):
        rgb_raw = item.get("rgb")
        name = str(item.get("name") or "").strip()[:32]
        try:
            brightness = max(0, min(100, int(item.get("brightness", 100))))
        except (TypeError, ValueError):
            brightness = 100
    elif isinstance(item, (list, tuple)):
        rgb_raw = item

    if not isinstance(rgb_raw, (list, tuple)) or len(rgb_raw) != 3:
        return None
    try:
        rgb = [
            max(0, min(255, int(rgb_raw[0]))),
            max(0, min(255, int(rgb_raw[1]))),
            max(0, min(255, int(rgb_raw[2]))),
        ]
    except (TypeError, ValueError):
        return None
    return {"name": name, "rgb": rgb, "brightness": brightness}


def _migrate_config(data: dict[str, Any]) -> dict[str, Any]:
    merged = _deep_merge(DEFAULT_CONFIG, data)
    merged["config_version"] = CONFIG_VERSION

    # Normalize user presets cleanly while preserving backward compatibility
    raw_presets = merged.get("user_presets")
    if isinstance(raw_presets, list):
        norm_presets: list[dict[str, Any]] = []
        for item in raw_presets:
            norm = normalize_user_preset(item)
            if norm is not None:
                norm_presets.append(norm)
        merged["user_presets"] = norm_presets
    else:
        merged["user_presets"] = []

    return merged


def load_config(path: Path = CONFIG_PATH) -> dict[str, Any]:
    if not path.exists():
        return copy.deepcopy(DEFAULT_CONFIG)
    try:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return copy.deepcopy(DEFAULT_CONFIG)
        return _migrate_config(data)
    except Exception:
        return copy.deepcopy(DEFAULT_CONFIG)


def save_config(cfg: dict[str, Any], path: Path = CONFIG_PATH) -> bool:
    """Atomically write JSON config via temp file + fsync + os.replace."""
    tmp_path = path.with_name(path.name + ".tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = dict(cfg)
        payload["config_version"] = CONFIG_VERSION
        with tmp_path.open("w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, path)
        return True
    except Exception:
        try:
            if tmp_path.exists():
                tmp_path.unlink()
        except Exception:
            pass
        return False


def _autostart_command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{Path(sys.executable).resolve()}"'
    py_dir = Path(sys.executable).resolve().parent
    pyw = py_dir / "pythonw.exe"
    exe = pyw if pyw.exists() else Path(sys.executable).resolve()
    script = Path(__file__).resolve().parent.parent / "main.py"
    return f'"{exe}" "{script}"'


def get_autostart() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_REG_PATH, 0, winreg.KEY_READ) as key:
            val, _ = winreg.QueryValueEx(key, APP_NAME)
            return bool(val)
    except OSError:
        return False


def set_autostart(enabled: bool) -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_REG_PATH, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, _autostart_command())
            else:
                try:
                    winreg.DeleteValue(key, APP_NAME)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False
