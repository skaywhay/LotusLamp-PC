from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import sys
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
    portable_url: str | None = None
    checksums_url: str | None = None
    installer_name: str = ""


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


def is_portable_install() -> bool:
    """Return True when running from a frozen Portable bundle (no Inno Setup uninstaller next to exe)."""
    if not getattr(sys, "frozen", False):
        return False
    exe_dir = Path(sys.executable).resolve().parent
    return not (exe_dir / "unins000.exe").exists()


def parse_sha256sums(text: str) -> dict[str, str]:
    """Parse standard `<sha256>  <filename>` lines into a lowercase filename -> hex digest map."""
    result: dict[str, str] = {}
    cleaned = (text or "").lstrip("\ufeff")
    for line in cleaned.splitlines():
        line = line.lstrip("\ufeff").strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(None, 1)
        if len(parts) != 2:
            continue
        digest, fname = parts[0].lstrip("\ufeff").strip().lower(), parts[1].strip().lstrip("*")
        if re.fullmatch(r"[0-9a-f]{64}", digest):
            result[Path(fname).name.lower()] = digest
    return result


def verify_sha256(file_path: Path, checksums_text: str, filename: str) -> bool:
    """Verify file SHA-256 against SHA256SUMS.txt content. Returns False if missing or mismatch."""
    sums = parse_sha256sums(checksums_text)
    expected = sums.get(Path(filename).name.lower())
    if not expected:
        return False
    h = hashlib.sha256()
    with file_path.open("rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest().lower() == expected


def check_for_updates_sync(timeout: float = 10.0) -> tuple[UpdateInfo | None, str | None]:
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
            return None, None
        return None, f"HTTP {exc.code}"
    except Exception as exc:
        return None, str(exc)

    tag = str(data.get("tag_name") or "").strip()
    if not tag or not is_newer_version(tag, __version__):
        return None, None

    release_url = str(data.get("html_url") or f"https://github.com/{GITHUB_REPO}/releases/latest")
    installer_url: str | None = None
    installer_name = ""
    portable_url: str | None = None
    checksums_url: str | None = None

    for asset in data.get("assets") or []:
        name = str(asset.get("name") or "")
        lower = name.lower()
        dl = str(asset.get("browser_download_url") or "")
        if not dl:
            continue
        if lower.endswith(".exe") and "setup" in lower and installer_url is None:
            installer_url = dl
            installer_name = name
        elif lower.endswith(".zip") and "portable" in lower and portable_url is None:
            portable_url = dl
        elif lower in ("sha256sums.txt", "checksums.txt") and checksums_url is None:
            checksums_url = dl

    notes = str(data.get("body") or "").strip()
    return UpdateInfo(
        latest_version=tag.lstrip("vV"),
        release_url=release_url,
        installer_url=installer_url,
        notes=notes,
        portable_url=portable_url,
        checksums_url=checksums_url,
        installer_name=installer_name,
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
    on_done: Callable[[bool, str, dict], None],
    on_progress: Callable[[int, int], None] | None = None,
) -> None:
    """Download Setup.exe (with SHA-256 verification when published) or open Portable/Release page."""
    if is_portable_install():
        target_url = info.portable_url or info.release_url
        try:
            webbrowser.open(target_url)
            on_done(True, "upd_portable_browser", {})
        except Exception as exc:
            on_done(False, "upd_browser_err", {"error": str(exc)})
        return

    if not info.installer_url:
        try:
            webbrowser.open(info.release_url)
            on_done(True, "upd_release_browser", {})
        except Exception as exc:
            on_done(False, "upd_browser_err", {"error": str(exc)})
        return

    def _worker() -> None:
        fname = info.installer_name or f"LotusLampX-Setup-{info.latest_version}.exe"
        target = Path(tempfile.gettempdir()) / fname
        req = urllib.request.Request(
            info.installer_url,
            headers={"User-Agent": f"LotusLampX/{__version__}"},
        )
        try:
            expected_sums_text: str | None = None
            if info.checksums_url:
                sum_req = urllib.request.Request(
                    info.checksums_url,
                    headers={"User-Agent": f"LotusLampX/{__version__}"},
                )
                with urllib.request.urlopen(sum_req, timeout=15.0) as sresp:
                    expected_sums_text = sresp.read().decode("utf-8-sig", errors="replace")

            downloaded = 0
            with urllib.request.urlopen(req, timeout=60.0) as resp, target.open("wb") as out:
                total_hdr = resp.headers.get("Content-Length")
                total = int(total_hdr) if total_hdr and total_hdr.isdigit() else 0
                while True:
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    out.write(chunk)
                    downloaded += len(chunk)
                    if on_progress:
                        try:
                            on_progress(downloaded, total)
                        except Exception:
                            pass

            if expected_sums_text is not None:
                if not verify_sha256(target, expected_sums_text, fname):
                    try:
                        target.unlink(missing_ok=True)
                    except Exception:
                        pass
                    on_done(False, "upd_sha_mismatch", {})
                    return

            os.startfile(str(target))  # type: ignore[attr-defined]
            on_done(True, "upd_launched", {})
        except Exception as exc:
            try:
                if target.exists():
                    target.unlink()
            except Exception:
                pass
            try:
                webbrowser.open(info.release_url)
            except Exception:
                pass
            on_done(False, "upd_download_err", {"error": str(exc)})

    threading.Thread(target=_worker, name="UpdateDownload", daemon=True).start()
