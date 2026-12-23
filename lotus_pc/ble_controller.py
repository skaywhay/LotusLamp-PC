from __future__ import annotations

import asyncio
import threading
import time
from typing import Callable

from bleak import BleakClient, BleakScanner

from . import protocol

PREFERRED_CHAR_UUIDS = (
    "0000fff3-0000-1000-8000-00805f9b34fb",
    "0000ae01-0000-1000-8000-00805f9b34fb",
    "0000ffe1-0000-1000-8000-00805f9b34fb",
)
PREFERRED_SERVICE_HINTS = ("0000fff0", "00002022", "0000ae00", "0000ffe0")
MR_STAR_SERVICE_UUID = "00002022-0000-1000-8000-00805f9b34fb"
LIKELY_NAME_TOKENS = (
    "MELK",
    "ELK-",
    "ELK_",
    "LOTUS",
    "GATT--DEMO",
    "MR-",
    "MR_",
    "MR STAR",
    "LED",
    "QHM",
    "TRIONES",
    "BLEDOM",
    "BLEDOB",
)


def is_likely_strip_name(name: str) -> bool:
    upper = (name or "").upper()
    return any(tok in upper for tok in LIKELY_NAME_TOKENS)


def _format_ble_error(exc: Exception, name: str) -> str:
    text = str(exc).lower()
    if "not found" in text or "unreachable" in text or "no device" in text:
        reason = "лента не найдена в эфире (проверьте питание или закройте приложение на телефоне)"
    elif "timeout" in text or isinstance(exc, asyncio.TimeoutError):
        reason = "таймаут ответа Bluetooth (возможно, лента занята телефоном)"
    elif "radio" in text or "turned off" in text or ("bluetooth" in text and "off" in text):
        reason = "Bluetooth на ПК выключен или недоступен"
    else:
        reason = str(exc) or exc.__class__.__name__
    return f"Не удалось подключиться к {name}: {reason}"


class BLEController:
    """Thread-safe BLE controller supporting LotusLamp X (ELK/MELK) and MR. Star (GATT--DEMO)."""

    MIN_COLOR_INTERVAL = 0.04  # 40 ms throttle (25 Hz)
    MAX_WRITE_FAILS = 3

    def __init__(
        self,
        on_status: Callable[[bool, str], None] | None = None,
        on_devices: Callable[[list[dict]], None] | None = None,
        on_error: Callable[[str], None] | None = None,
        on_protocol: Callable[[str], None] | None = None,
        protocol_mode: str = "auto",
        color_order: str = "RGB",
    ) -> None:
        self._on_status = on_status
        self._on_devices = on_devices
        self._on_error = on_error
        self._on_protocol = on_protocol

        self._protocol_mode: str = protocol_mode if protocol_mode in ("auto", "lotus", "mr_star") else "auto"
        self._active_protocol: str = "mr_star" if self._protocol_mode == "mr_star" else "lotus"
        self._color_order: str = color_order.upper() if color_order and color_order.upper() in protocol.COLOR_ORDERS else "RGB"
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

        # Serialization & failure tracking
        self._conn_lock: asyncio.Lock | None = None
        self._connect_generation: int = 0
        self._write_fail_count: int = 0

        # Coalesced color state
        self._color_lock = threading.Lock()
        self._pending_color: tuple[int, int, int] | None = None
        self._last_sent_color: tuple[int, int, int] | None = None
        self._last_color_ts: float = 0.0
        self._color_event: asyncio.Event | None = None

        self._thread.start()

    def _run_loop(self) -> None:
        asyncio.set_event_loop(self._loop)
        self._conn_lock = asyncio.Lock()
        self._color_event = asyncio.Event()
        self._loop.create_task(self._color_pump())
        self._loop.run_forever()

    def _emit_status(self, connected: bool, message: str) -> None:
        if self._on_status:
            try:
                self._on_status(connected, message)
            except Exception:
                pass

    def _emit_devices(self, devices: list[dict]) -> None:
        if self._on_devices:
            try:
                self._on_devices(devices)
            except Exception:
                pass

    def _emit_error(self, message: str) -> None:
        if self._on_error:
            try:
                self._on_error(message)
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
            self.set_color(*last, force=True)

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
        asyncio.run_coroutine_threadsafe(self._disconnect_locked(), self._loop)

    def send_command(self, data: bytes) -> None:
        asyncio.run_coroutine_threadsafe(self._write_raw(data), self._loop)

    def set_power(self, on: bool, variant: str = "standard") -> None:
        if self._active_protocol == "mr_star":
            self.send_command(protocol.mr_star_power(on))
        else:
            self.send_command(protocol.cmd_power(on, variant))

    def set_brightness(self, percent: int) -> None:
        if self._active_protocol == "mr_star":
            self._last_mr_star_br = max(0, min(100, int(percent)))
            self.send_command(protocol.mr_star_brightness(percent))
        else:
            self.send_command(protocol.cmd_brightness(percent))

    def set_effect(self, mode_id: int) -> None:
        with self._color_lock:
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

    def set_color(self, r: int, g: int, b: int, force: bool = False) -> None:
        rgb = (max(0, min(255, int(r))), max(0, min(255, int(g))), max(0, min(255, int(b))))
        with self._color_lock:
            if not force and rgb == self._last_sent_color and self._pending_color is None:
                return
            self._pending_color = rgb
            if force:
                self._last_sent_color = None
        if self._color_event is not None:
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

    async def _scan_async(self, timeout: float) -> None:
        lock = await self._ensure_lock()
        async with lock:
            self._emit_status(self.is_connected, "Сканирование Bluetooth LE...")
            try:
                discovered = await BleakScanner.discover(timeout=timeout, return_adv=True)
                devices: list[dict] = []
                for addr, (dev, adv) in discovered.items():
                    name = (dev.name or (adv.local_name if adv else "") or "").strip()
                    rssi = adv.rssi if adv and adv.rssi is not None else -100
                    adv_uuids = [u.lower() for u in (adv.service_uuids or [])] if adv else []
                    likely = is_likely_strip_name(name) or (MR_STAR_SERVICE_UUID in adv_uuids)
                    if name or likely:
                        devices.append({
                            "address": addr,
                            "name": name or addr,
                            "rssi": rssi,
                            "likely": likely,
                        })
                devices.sort(key=lambda d: (not d["likely"], -d["rssi"], d["name"]))
                self._emit_devices(devices)
                if self.is_connected:
                    proto_tag = "MR. Star" if self._active_protocol == "mr_star" else "Lotus"
                    self._emit_status(True, f"Подключено: {self._target_name} ({proto_tag})")
                else:
                    self._emit_status(False, f"Найдено устройств: {len(devices)}")
            except Exception as exc:
                self._emit_error(f"Ошибка сканирования BLE: {exc}")
                self._emit_status(self.is_connected, "Ошибка сканирования")

    def _pick_write_characteristic(self, client: BleakClient) -> tuple[str | None, bool]:
        all_chars = []
        for svc in client.services:
            svc_uuid = svc.uuid.lower()
            for char in svc.characteristics:
                props = {p.lower() for p in char.properties}
                if "write-without-response" in props or "write" in props:
                    all_chars.append((svc_uuid, char.uuid.lower(), props))

        # 1. Exact preferred UUIDs
        for pref in PREFERRED_CHAR_UUIDS:
            for _, cuuid, props in all_chars:
                if cuuid == pref:
                    use_resp = "write-without-response" not in props
                    return cuuid, use_resp

        # 2. Any writable characteristic in preferred services
        for hint in PREFERRED_SERVICE_HINTS:
            for suuid, cuuid, props in all_chars:
                if suuid.startswith(hint):
                    use_resp = "write-without-response" not in props
                    return cuuid, use_resp

        # 3. Fallback to first writable characteristic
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
        self._emit_status(False, "Соединение потеряно, переподключение...")
        self._trigger_reconnect()

    def _trigger_reconnect(self) -> None:
        if self._target_address and not self._reconnecting and not self._manual_disconnect and not self._shutting_down:
            self._loop.create_task(self._auto_reconnect())

    async def _auto_reconnect(self) -> None:
        self._reconnecting = True
        backoffs = (1.5, 2.5, 4.0, 6.0, 8.0)
        try:
            gen = self._connect_generation
            for idx, delay in enumerate(backoffs, start=1):
                if self._manual_disconnect or self._shutting_down or not self._target_address:
                    return
                if gen != self._connect_generation:
                    return
                await asyncio.sleep(delay)
                if self._manual_disconnect or self._shutting_down or not self._target_address:
                    return
                if gen != self._connect_generation or self.is_connected:
                    return
                self._emit_status(False, f"Переподключение к {self._target_name} ({idx}/{len(backoffs)})...")
                ok = await self._connect_async(
                    self._target_address,
                    self._target_name,
                    is_retry=True,
                    generation=gen,
                )
                if ok:
                    return
            if not self._manual_disconnect and not self._shutting_down and gen == self._connect_generation:
                self._emit_status(False, "Отключено (не удалось переподключиться)")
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
                        self._emit_status(False, f"Подключение к {name}...")
                    else:
                        self._emit_status(False, f"Повтор подключения к {name} ({attempt}/{max_attempts})...")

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
                        self._emit_error("У устройства не найдена характеристика для записи команд.")
                        self._emit_status(False, "Несовместимое устройство")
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
                    self._emit_status(True, f"Подключено: {name} ({proto_tag})")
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
                friendly = _format_ble_error(last_exc, name)
                self._emit_status(False, friendly)
                self._emit_error(friendly)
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
            self._emit_status(False, "Отключено")

    async def _write_raw(self, data: bytes) -> None:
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
            if self._write_fail_count == 1:
                self._emit_error(f"Сбой отправки команды: {exc}")
            if self._write_fail_count >= self.MAX_WRITE_FAILS and not self._manual_disconnect and not self._shutting_down:
                self._write_fail_count = 0
                await self._disconnect_async(silent=True)
                self._emit_status(False, "Связь с лентой зависла, переподключение...")
                self._trigger_reconnect()

    async def _color_pump(self) -> None:
        while not self._shutting_down:
            if self._color_event is None:
                await asyncio.sleep(0.05)
                continue
            await self._color_event.wait()
            self._color_event.clear()

            while not self._shutting_down:
                with self._color_lock:
                    rgb = self._pending_color
                    self._pending_color = None
                if rgb is None:
                    break
                if rgb == self._last_sent_color:
                    continue

                elapsed = time.monotonic() - self._last_color_ts
                if elapsed < self.MIN_COLOR_INTERVAL:
                    await asyncio.sleep(self.MIN_COLOR_INTERVAL - elapsed)
                    with self._color_lock:
                        if self._pending_color is not None:
                            rgb = self._pending_color
                            self._pending_color = None

                if self.is_connected:
                    out_rgb = protocol.remap_rgb(*rgb, self._color_order)
                    if self._active_protocol == "mr_star":
                        color_pkt, val_pct = protocol.mr_star_color(*out_rgb)
                        await self._write_raw(color_pkt)
                        if self._last_mr_star_br is None or abs(val_pct - self._last_mr_star_br) >= 2:
                            await asyncio.sleep(0.015)
                            await self._write_raw(protocol.mr_star_brightness(val_pct))
                            self._last_mr_star_br = val_pct
                    else:
                        await self._write_raw(protocol.cmd_color(*out_rgb))
                    self._last_sent_color = rgb
                    self._last_color_ts = time.monotonic()
