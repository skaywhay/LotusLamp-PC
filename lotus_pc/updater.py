from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import tempfile
import threading
from typing import Callable
import urllib.error
import urllib.request
import webbrowser

from .version import GITHUB_REPO, __version__


@dataclass(frozen=True)
class UpdateInfo:
    latest_version: str
    release_url: str
    installer_url: str | None
    notes: str


def parse_version(tag: str) -> tuple[int, ...]:
    cleaned = (tag or "").strip().lstrip("vV")
    parts = re.findall(r"\d+", cleaned)
    if not parts:
        return (0,)
    return tuple(int(p) for p in parts)


def is_newer_version(latest: str, current: str = __version__) -> bool:
    a = parse_version(latest)
    b = parse_version(current)
    max_len = max(len(a), len(b))
    a_pad = a + (0,) * (max_len - len(a))
    b_pad = b + (0,) * (max_len - len(b))
    return a_pad > b_pad


def check_for_updates_sync(timeout: float = 6.0) -> tuple[UpdateInfo | None, str | None]:
    url = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"LotusLampX/{__version__}",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            # No releases published yet
            return None, None
        return None, f"HTTP {exc.code}"
    except Exception as exc:
        return None, str(exc)

    tag = str(data.get("tag_name") or "").strip()
    if not tag or not is_newer_version(tag, __version__):
        return None, None

    release_url = str(data.get("html_url") or f"https://github.com/{GITHUB_REPO}/releases/latest")
    installer_url: str | None = None
    for asset in data.get("assets") or []:
        name = str(asset.get("name") or "")
        dl = str(asset.get("browser_download_url") or "")
        if name.lower().endswith(".exe") and "setup" in name.lower() and dl:
            installer_url = dl
            break

    notes = str(data.get("body") or "").strip()
    return UpdateInfo(
        latest_version=tag.lstrip("vV"),
        release_url=release_url,
        installer_url=installer_url,
        notes=notes,
    ), None


def check_for_updates_async(on_result: Callable[[UpdateInfo | None, str | None], None]) -> None:
    def _worker() -> None:
        info, err = check_for_updates_sync()
        try:
            on_result(info, err)
        except Exception:
            pass

    threading.Thread(target=_worker, name="UpdateCheck", daemon=True).start()


def download_and_launch_update(
    info: UpdateInfo,
    on_done: Callable[[bool, str], None],
) -> None:
    """Download Setup.exe to %TEMP% and launch it, or open release page in browser."""
    if not info.installer_url:
        try:
            webbrowser.open(info.release_url)
            on_done(True, "Открыта страница релиза в браузере")
        except Exception as exc:
            on_done(False, f"Не удалось открыть браузер: {exc}")
        return

    def _worker() -> None:
        target = Path(tempfile.gettempdir()) / f"LotusLampX-Setup-{info.latest_version}.exe"
        req = urllib.request.Request(
            info.installer_url,
            headers={"User-Agent": f"LotusLampX/{__version__}"},
        )
        try:
            with urllib.request.urlopen(req, timeout=60.0) as resp, target.open("wb") as out:
                while True:
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    out.write(chunk)
            os.startfile(str(target))  # type: ignore[attr-defined]
            on_done(True, "Установщик обновления запущен")
        except Exception as exc:
            try:
                webbrowser.open(info.release_url)
            except Exception:
                pass
            on_done(False, f"Ошибка загрузки ({exc}), открыта страница релиза")

    threading.Thread(target=_worker, name="UpdateDownload", daemon=True).start()
