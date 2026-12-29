from __future__ import annotations

import asyncio
from enum import Enum
import threading
import time
from typing import Callable

from bleak import BleakClient, BleakScanner

from . import protocol


class BLEState(str, Enum):
    DISCONNECTED = "disconnected"
    SCANNING = "scanning"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    RECONNECTING = "reconnecting"
    ERROR = "error"


PREFERRED_CHAR_UUIDS = (
    "0000fff3-0000-1000-8000-00805f9b34fb",
    "0000ae01-0000-1000-8000-00805f9b34fb",
    "0000ffe1-0000-1000-8000-00805f9b34fb",
)
PREFERRED_SERVICE_HINTS = ("0000fff0", "00002022", "0000ae00", "0000ffe0")
MR_STAR_SERVICE_UUID = "00002022-0000-1000-8000-00805f9b34fb"

STRONG_NAME_TOKENS = (
    "MELK",
    "ELK-",
    "ELK_",
    "LOTUS",
    "GATT--DEMO",
    "MR-",
    "MR_",
    "MR STAR",
    "QHM",
    "TRIONES",
    "BLEDOM",
    "BLEDOB",
)
WEAK_NAME_TOKENS = ("LED",)
LIKELY_NAME_TOKENS = STRONG_NAME_TOKENS + WEAK_NAME_TOKENS


def strip_name_rank(name: str | None) -> int:
    """Return 2 for strong LED controller token, 1 for generic 'LED', 0 otherwise."""
    upper = (name or "").upper()
    if any(tok in upper for tok in STRONG_NAME_TOKENS):
        return 2
    if any(tok in upper for tok in WEAK_NAME_TOKENS):
        return 1
    return 0


def is_likely_strip_name(name: str | None) -> bool:
    return strip_name_rank(name) > 0


def _classify_ble_error(exc: Exception, name: str) -> tuple[str, dict]:
    text = str(exc).lower()
    if "not found" in text or "unreachable" in text or "no device" in text:
        return "ble_err_not_found", {"name": name}
    if "timeout" in text or isinstance(exc, asyncio.TimeoutError):
        return "ble_err_timeout", {"name": name}
    if "radio" in text or "turned off" in text or ("bluetooth" in text and "off" in text):
        return "ble_err_bt_off", {"name": name}
    reason = str(exc) or exc.__class__.__name__
    return "ble_err_generic", {"name": name, "reason": reason}


class BLEController:
    """Thread-safe BLE controller supporting LotusLamp X (ELK/MELK) and MR. Star (GATT--DEMO)."""

    DEFAULT_COLOR_INTERVAL_MS = 40
    MAX_WRITE_FAILS = 3
    RECONNECT_BACKOFFS = (1.5, 2.5, 4.0, 6.0, 8.0, 15.0, 30.0, 60.0)

    def __init__(
        self,
        on_status: Callable[[BLEState, str, dict], None] | None = None,
        on_devices: Callable[[list[dict]], None] | None = None,
        on_error: Callable[[str, dict], None] | None = None,
        on_protocol: Callable[[str], None] | None = None,
        on_event: Callable[[str, str, dict], None] | None = None,
        protocol_mode: str = "auto",
        color_order: str = "RGB",
        gamma_enabled: bool = False,
        gamma_value: float = 2.0,
        color_interval_ms: int = 40,
        master_brightness: int = 100,
    ) -> None:
        self._on_status = on_status
        self._on_devices = on_devices
        self._on_error = on_error
        self._on_protocol = on_protocol
        self._on_event = on_event

        self._protocol_mode: str = protocol_mode if protocol_mode in ("auto", "lotus", "mr_star") else "auto"
        self._active_protocol: str = "mr_star" if self._protocol_mode == "mr_star" else "lotus"
        self._color_order: str = color_order.upper() if color_order and color_order.upper() in protocol.COLOR_ORDERS else "RGB"
        self._gamma_enabled: bool = bool(gamma_enabled)
        self._gamma_value: float = max(1.0, min(3.0, float(gamma_value)))
        self._color_interval: float = max(0.02, min(0.08, int(color_interval_ms) / 1000.0))
        self._master_brightness: int = max(0, min(100, int(master_brightness)))
        self._last_mr_star_br: int | None = None

        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._run_loop, name="BLELoop", daemon=True)
        self._client: BleakClient | None = None
        self._write_uuid: str | None = None
        self._write_with_response: bool = False
        self._target_address: str | None = None
        self._target_name: str = ""
        self._manual_disconnect: bool = False
        self._reconnecting: bool = False
        self._shutting_down: bool = False
        self._state: BLEState = BLEState.DISCONNECTED

        # Serialization & failure tracking
        self._conn_lock: asyncio.Lock | None = None
        self._write_lock: asyncio.Lock | None = None
        self._resume_event: asyncio.Event | None = None
        self._connect_generation: int = 0
        self._write_fail_count: int = 0

        # Coalesced color state with monotonic epoch (prevents stale overwrite of effects)
        self._color_lock = threading.Lock()
        self._pending_color: tuple[int, int, int, bool] | None = None
        self._last_sent_color: tuple[int, int, int, bool] | None = None
        self._color_epoch: int = 0
        self._last_color_ts: float = 0.0
        self._color_event: asyncio.Event | None = None
        self._color_signal_queued: bool = False

        self._thread.start()

    def _run_loop(self) -> None:
        asyncio.set_event_loop(self._loop)
        self._conn_lock = asyncio.Lock()
        self._write_lock = asyncio.Lock()
        self._color_event = asyncio.Event()
        self._resume_event = asyncio.Event()
        self._loop.create_task(self._color_pump())
        self._loop.run_forever()

    def _emit_event(self, level: str, code: str, params: dict | None = None) -> None:
        if self._on_event:
            try:
                self._on_event(level, code, params or {})
            except Exception:
                pass

    def _emit_status(self, state: BLEState, code: str, params: dict | None = None) -> None:
        self._state = state
        p = params or {}
        self._emit_event("info" if state != BLEState.ERROR else "error", code, p)
        if self._on_status:
            try:
                self._on_status(state, code, p)
            except Exception:
                pass

    def _emit_devices(self, devices: list[dict]) -> None:
        if self._on_devices:
            try:
                self._on_devices(devices)
            except Exception:
                pass

    def _emit_error(self, code: str, params: dict | None = None) -> None:
        p = params or {}
        self._emit_event("error", code, p)
        if self._on_error:
            try:
                self._on_error(code, p)
            except Exception:
                pass

    def _emit_protocol(self, proto: str) -> None:
        if self._on_protocol:
            try:
                self._on_protocol(proto)
            except Exception:
                pass

    @property
    def is_connected(self) -> bool:
        return bool(self._client and self._client.is_connected and self._write_uuid)

    @property
    def state(self) -> BLEState:
        return self._state

    @property
    def active_protocol(self) -> str:
        return self._active_protocol

    def set_protocol_mode(self, mode: str) -> None:
        if mode not in ("auto", "lotus", "mr_star"):
            return
        self._protocol_mode = mode
        if mode in ("lotus", "mr_star"):
            self._active_protocol = mode
            self._last_mr_star_br = None
            self._emit_protocol(mode)
        elif self._client is not None and self._client.is_connected:
            detected = self._detect_protocol(self._client, self._target_name)
            self._active_protocol = detected
            self._last_mr_star_br = None
            self._emit_protocol(detected)

    def set_color_order(self, order: str) -> None:
        key = (order or "RGB").upper()
        if key not in protocol.COLOR_ORDERS:
            return
        self._color_order = key
        with self._color_lock:
            last = self._last_sent_color
        if last is not None and self.is_connected:
            self.set_color(last[0], last[1], last[2], force=True, raw=last[3])

    def set_gamma(self, enabled: bool, gamma: float = 2.0) -> None:
        self._gamma_enabled = bool(enabled)
        self._gamma_value = max(1.0, min(3.0, float(gamma)))
        with self._color_lock:
            last = self._last_sent_color
        if last is not None and not last[3] and self.is_connected:
            self.set_color(last[0], last[1], last[2], force=True, raw=False)

    def set_color_interval_ms(self, ms: int) -> None:
        self._color_interval = max(0.02, min(0.08, int(ms) / 1000.0))

    def _detect_protocol(self, client: BleakClient, name: str) -> str:
        if self._protocol_mode in ("lotus", "mr_star"):
            return self._protocol_mode
        try:
            for svc in client.services:
                if svc.uuid.lower() == MR_STAR_SERVICE_UUID:
                    return "mr_star"
        except Exception:
            pass
        upper = (name or "").upper()
        if "GATT--DEMO" in upper or "MR STAR" in upper or upper.startswith("MR-") or upper.startswith("MR_"):
            return "mr_star"
        return "lotus"

    def scan(self, timeout: float = 5.0) -> None:
        asyncio.run_coroutine_threadsafe(self._scan_async(timeout), self._loop)

    def connect(self, address: str, name: str = "") -> None:
        self._manual_disconnect = False
        self._target_address = address
        self._target_name = name or address
        self._connect_generation += 1
        gen = self._connect_generation
        asyncio.run_coroutine_threadsafe(
            self._connect_async(address, self._target_name, is_retry=False, generation=gen),
            self._loop,
        )

    def disconnect(self) -> None:
        self._manual_disconnect = True
        self._target_address = None
        self._connect_generation += 1
        if self._resume_event is not None:
            self._loop.call_soon_threadsafe(self._resume_event.set)
        asyncio.run_coroutine_threadsafe(self._disconnect_locked(), self._loop)

    def on_system_resume(self) -> None:
        """Called on Windows WM_POWERBROADCAST resume to wake reconnect immediately."""
        if self._shutting_down or self._manual_disconnect or not self._target_address:
            return
        self._emit_event("info", "ble_system_resume", {})
        if self._loop.is_running():
            asyncio.run_coroutine_threadsafe(self._on_system_resume_async(), self._loop)

    async def _on_system_resume_async(self) -> None:
        if self._resume_event is not None:
            self._resume_event.set()
        if not self.is_connected and self._target_address and not self._manual_disconnect:
            self._trigger_reconnect()

    def send_command(self, data: bytes) -> None:
        asyncio.run_coroutine_threadsafe(self._write_raw(data), self._loop)

    def set_power(self, on: bool, variant: str = "standard") -> None:
        if self._active_protocol == "mr_star":
            self.send_command(protocol.mr_star_power(on))
        else:
            self.send_command(protocol.cmd_power(on, variant))

    def set_brightness(self, percent: int) -> None:
        pct = max(0, min(100, int(percent)))
        self._master_brightness = pct
        if self._active_protocol == "mr_star":
            with self._color_lock:
                last = self._last_sent_color
            if last is not None:
                _, eff_pct = protocol.mr_star_color(last[0], last[1], last[2], master_brightness=pct)
            else:
                eff_pct = pct
            self._last_mr_star_br = eff_pct
            self.send_command(protocol.mr_star_brightness(eff_pct))
        else:
            self.send_command(protocol.cmd_brightness(pct))

    def set_effect(self, mode_id: int) -> None:
        with self._color_lock:
            self._color_epoch += 1
            self._pending_color = None
            self._last_sent_color = None
        if self._active_protocol == "mr_star":
            self.send_command(protocol.mr_star_effect(mode_id))
        else:
            self.send_command(protocol.cmd_effect(mode_id))

    def set_speed(self, percent: int) -> None:
        if self._active_protocol == "mr_star":
            self.send_command(protocol.mr_star_speed(percent))
        else:
            self.send_command(protocol.cmd_speed(percent))

    def set_color(self, r: int, g: int, b: int, force: bool = False, raw: bool = False) -> None:
        item = (max(0, min(255, int(r))), max(0, min(255, int(g))), max(0, min(255, int(b))), bool(raw))
        should_signal = False
        with self._color_lock:
            if not force and item == self._last_sent_color and self._pending_color is None:
                return
            self._pending_color = item
            if force:
                self._last_sent_color = None
            if not self._color_signal_queued and self._color_event is not None:
                self._color_signal_queued = True
                should_signal = True
        if should_signal and self._color_event is not None:
            self._loop.call_soon_threadsafe(self._color_event.set)

    def shutdown(self) -> None:
        if self._shutting_down:
            return
        self._shutting_down = True
        self._manual_disconnect = True
        self._connect_generation += 1
        if self._loop.is_running():
            if self._color_event is not None:
                self._loop.call_soon_threadsafe(self._color_event.set)
            if self._resume_event is not None:
                self._loop.call_soon_threadsafe(self._resume_event.set)
            fut = asyncio.run_coroutine_threadsafe(self._shutdown_async(), self._loop)
            try:
                fut.result(timeout=2.0)
            except Exception:
                pass
            self._loop.call_soon_threadsafe(self._loop.stop)

    async def _shutdown_async(self) -> None:
        await self._disconnect_async(silent=True)
        current = asyncio.current_task()
        pending = [t for t in asyncio.all_tasks(self._loop) if t is not current and not t.done()]
        for task in pending:
            task.cancel()
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)

    async def _ensure_lock(self) -> asyncio.Lock:
        if self._conn_lock is None:
            self._conn_lock = asyncio.Lock()
        return self._conn_lock

    async def _ensure_write_lock(self) -> asyncio.Lock:
        if self._write_lock is None:
            self._write_lock = asyncio.Lock()
        return self._write_lock

    async def _scan_async(self, timeout: float) -> None:
        lock = await self._ensure_lock()
        async with lock:
            self._emit_status(BLEState.SCANNING, "ble_scanning")
            try:
                discovered = await BleakScanner.discover(timeout=timeout, return_adv=True)
                devices: list[dict] = []
                for addr, (dev, adv) in discovered.items():
                    name = (dev.name or (adv.local_name if adv else "") or "").strip()
                    rssi = adv.rssi if adv and adv.rssi is not None else -100
                    adv_uuids = [u.lower() for u in (adv.service_uuids or [])] if adv else []
                    rank = 2 if (strip_name_rank(name) == 2 or MR_STAR_SERVICE_UUID in adv_uuids) else strip_name_rank(name)
                    likely = rank > 0
                    if name or likely:
                        devices.append({
                            "address": addr,
                            "name": name or addr,
                            "rssi": rssi,
                            "likely": likely,
                            "likely_rank": rank,
                        })
                devices.sort(key=lambda d: (-d["likely_rank"], -d["rssi"], d["name"]))
                self._emit_devices(devices)
                if self.is_connected:
                    proto_tag = "MR. Star" if self._active_protocol == "mr_star" else "Lotus"
                    self._emit_status(BLEState.CONNECTED, "ble_connected", {"name": self._target_name, "proto": proto_tag})
                else:
                    self._emit_status(BLEState.DISCONNECTED, "ble_found", {"count": len(devices)})
            except Exception as exc:
                self._emit_error("ble_scan_error", {"error": str(exc)})
                self._emit_status(
                    BLEState.CONNECTED if self.is_connected else BLEState.ERROR,
                    "ble_scan_failed",
                )

    def _pick_write_characteristic(self, client: BleakClient) -> tuple[str | None, bool]:
        all_chars = []
        for svc in client.services:
            svc_uuid = svc.uuid.lower()
            for char in svc.characteristics:
                props = {p.lower() for p in char.properties}
                if "write-without-response" in props or "write" in props:
                    all_chars.append((svc_uuid, char.uuid.lower(), props))

        for pref in PREFERRED_CHAR_UUIDS:
            for _, cuuid, props in all_chars:
                if cuuid == pref:
                    use_resp = "write-without-response" not in props
                    return cuuid, use_resp

        for hint in PREFERRED_SERVICE_HINTS:
            for suuid, cuuid, props in all_chars:
                if suuid.startswith(hint):
                    use_resp = "write-without-response" not in props
                    return cuuid, use_resp

        if all_chars:
            _, cuuid, props = all_chars[0]
            use_resp = "write-without-response" not in props
            return cuuid, use_resp

        return None, False

    def _handle_disconnected(self, client: BleakClient) -> None:
        if client is not self._client:
            return
        self._client = None
        self._write_uuid = None
        if self._shutting_down or self._manual_disconnect:
            return
        self._emit_status(BLEState.RECONNECTING, "ble_lost")
        self._trigger_reconnect()

    def _trigger_reconnect(self) -> None:
        if self._target_address and not self._reconnecting and not self._manual_disconnect and not self._shutting_down:
            self._loop.create_task(self._auto_reconnect())

    async def _sleep_or_resume(self, delay: float) -> None:
        if self._resume_event is None:
            await asyncio.sleep(delay)
            return
        self._resume_event.clear()
        try:
            await asyncio.wait_for(self._resume_event.wait(), timeout=delay)
        except asyncio.TimeoutError:
            pass

    async def _auto_reconnect(self) -> None:
        self._reconnecting = True
        try:
            gen = self._connect_generation
            attempt = 0
            while not self._manual_disconnect and not self._shutting_down and self._target_address:
                if gen != self._connect_generation or self.is_connected:
                    return
                delay = self.RECONNECT_BACKOFFS[min(attempt, len(self.RECONNECT_BACKOFFS) - 1)]
                attempt += 1
                await self._sleep_or_resume(delay)
                if self._manual_disconnect or self._shutting_down or not self._target_address:
                    return
                if gen != self._connect_generation or self.is_connected:
                    return
                self._emit_status(
                    BLEState.RECONNECTING,
                    "ble_reconnecting",
                    {"name": self._target_name, "attempt": attempt},
                )
                ok = await self._connect_async(
                    self._target_address,
                    self._target_name,
                    is_retry=True,
                    generation=gen,
                )
                if ok:
                    return
        finally:
            self._reconnecting = False

    async def _resolve_device(self, address: str, name: str):
        """Resolve a fresh BLEDevice on Windows WinRT to avoid stale GATT/address cache errors."""
        try:
            dev = await BleakScanner.find_device_by_address(address, timeout=4.5)
            if dev is not None:
                return dev
        except Exception:
            pass

        if name and name != address:
            try:
                dev = await BleakScanner.find_device_by_name(name, timeout=3.5)
                if dev is not None:
                    return dev
            except Exception:
                pass

        return address

    async def _connect_async(
        self,
        address: str,
        name: str,
        is_retry: bool = False,
        generation: int | None = None,
    ) -> bool:
        lock = await self._ensure_lock()
        async with lock:
            if self._shutting_down or self._manual_disconnect:
                return False
            if generation is not None and generation != self._connect_generation:
                return False

            had_client = self._client is not None
            await self._disconnect_async(silent=True)
            if had_client:
                await asyncio.sleep(0.45)

            max_attempts = 1 if is_retry else 3
            last_exc: Exception | None = None

            for attempt in range(1, max_attempts + 1):
                if self._shutting_down or self._manual_disconnect:
                    return False
                if generation is not None and generation != self._connect_generation:
                    return False

                if not is_retry:
                    if attempt == 1:
                        self._emit_status(BLEState.CONNECTING, "ble_connecting", {"name": name})
                    else:
                        self._emit_status(
                            BLEState.CONNECTING,
                            "ble_retrying",
                            {"name": name, "attempt": attempt, "max_attempts": max_attempts},
                        )

                client: BleakClient | None = None
                try:
                    target = await self._resolve_device(address, name)
                    if self._shutting_down or self._manual_disconnect:
                        return False
                    if generation is not None and generation != self._connect_generation:
                        return False

                    client = BleakClient(
                        target,
                        timeout=12.0,
                        disconnected_callback=self._handle_disconnected,
                    )
                    await client.connect()
                    char_uuid, use_resp = self._pick_write_characteristic(client)
                    if not char_uuid:
                        await client.disconnect()
                        self._emit_error("ble_no_write_char", {})
                        self._emit_status(BLEState.ERROR, "ble_incompatible")
                        return False

                    self._client = client
                    self._write_uuid = char_uuid
                    self._write_with_response = use_resp
                    self._write_fail_count = 0
                    self._last_sent_color = None
                    self._last_mr_star_br = None

                    detected = self._detect_protocol(client, name)
                    self._active_protocol = detected
                    self._emit_protocol(detected)

                    proto_tag = "MR. Star" if detected == "mr_star" else "Lotus"
                    self._emit_status(BLEState.CONNECTED, "ble_connected", {"name": name, "proto": proto_tag})
                    return True
                except Exception as exc:
                    last_exc = exc
                    if client is not None:
                        try:
                            if client.is_connected:
                                await client.disconnect()
                        except Exception:
                            pass
                    if attempt < max_attempts:
                        await asyncio.sleep(0.8 * attempt)

            if not is_retry and last_exc is not None:
                code, params = _classify_ble_error(last_exc, name)
                self._emit_status(BLEState.ERROR, code, params)
                self._emit_error(code, params)
            return False

    async def _disconnect_locked(self) -> None:
        lock = await self._ensure_lock()
        async with lock:
            await self._disconnect_async(silent=False)

    async def _disconnect_async(self, silent: bool = False) -> None:
        client = self._client
        self._client = None
        self._write_uuid = None
        self._write_fail_count = 0
        self._last_mr_star_br = None
        if client is not None:
            try:
                if client.is_connected:
                    await client.disconnect()
            except Exception:
                pass
        if not silent:
            self._emit_status(BLEState.DISCONNECTED, "ble_disconnected")

    async def _write_raw(self, data: bytes) -> None:
        if not self.is_connected or self._client is None or self._write_uuid is None:
            return
        wlock = await self._ensure_write_lock()
        async with wlock:
            if not self.is_connected or self._client is None or self._write_uuid is None:
                return
            try:
                await self._client.write_gatt_char(
                    self._write_uuid,
                    data,
                    response=self._write_with_response,
                )
                self._write_fail_count = 0
            except Exception as exc:
                self._write_fail_count += 1
                self._emit_event("warn", "ble_write_fail", {"error": str(exc), "count": self._write_fail_count})
                if self._write_fail_count >= 2:
                    self._emit_error("ble_write_fail", {"error": str(exc)})
                if self._write_fail_count >= self.MAX_WRITE_FAILS and not self._manual_disconnect and not self._shutting_down:
                    self._write_fail_count = 0
                    await self._disconnect_async(silent=True)
                    self._emit_status(BLEState.RECONNECTING, "ble_stalled")
                    self._trigger_reconnect()

    async def _color_pump(self) -> None:
        while not self._shutting_down:
            if self._color_event is None:
                await asyncio.sleep(0.05)
                continue
            await self._color_event.wait()
            self._color_event.clear()
            with self._color_lock:
                self._color_signal_queued = False

            while not self._shutting_down:
                with self._color_lock:
                    item = self._pending_color
                    self._pending_color = None
                    epoch = self._color_epoch
                if item is None:
                    break
                if item == self._last_sent_color:
                    continue

                interval = self._color_interval
                elapsed = time.monotonic() - self._last_color_ts
                if elapsed < interval:
                    await asyncio.sleep(interval - elapsed)
                    with self._color_lock:
                        if self._color_epoch != epoch:
                            # set_effect() was invoked while sleeping; discard stale color
                            continue
                        if self._pending_color is not None:
                            item = self._pending_color
                            self._pending_color = None

                with self._color_lock:
                    if self._color_epoch != epoch:
                        continue

                if self.is_connected:
                    r, g, b, raw = item
                    if not raw and self._gamma_enabled:
                        r, g, b = protocol.apply_gamma(r, g, b, self._gamma_value)
                    out_rgb = protocol.remap_rgb(r, g, b, self._color_order)
                    if self._active_protocol == "mr_star":
                        color_pkt, val_pct = protocol.mr_star_color(
                            *out_rgb,
                            master_brightness=self._master_brightness,
                        )
                        await self._write_raw(color_pkt)
                        if self._last_mr_star_br is None or abs(val_pct - self._last_mr_star_br) >= 2:
                            await asyncio.sleep(0.015)
                            await self._write_raw(protocol.mr_star_brightness(val_pct))
                            self._last_mr_star_br = val_pct
                    else:
                        await self._write_raw(protocol.cmd_color(*out_rgb))
                    with self._color_lock:
                        if self._color_epoch == epoch:
                            self._last_sent_color = item
                    self._last_color_ts = time.monotonic()
