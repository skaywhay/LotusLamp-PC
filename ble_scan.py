import asyncio
import sys
from bleak import BleakClient, BleakScanner

from lotus_pc.ble_controller import MR_STAR_SERVICE_UUID, is_likely_strip_name


def is_likely_strip(name: str | None, adv_uuids: list[str] | None = None) -> bool:
    if adv_uuids and any(u.lower() == MR_STAR_SERVICE_UUID for u in adv_uuids):
        return True
    return is_likely_strip_name(name)


async def main() -> None:
    print("Scanning BLE devices for 5 seconds...", flush=True)
    discovered = await BleakScanner.discover(timeout=5.0, return_adv=True)

    rows = []
    for addr, (dev, adv) in discovered.items():
        name = dev.name or (adv.local_name if adv else "") or ""
        rssi = adv.rssi if adv and adv.rssi is not None else -999
        uuids = list(adv.service_uuids or []) if adv else []
        rows.append((rssi, addr, name, uuids, dev))

    rows.sort(key=lambda x: x[0], reverse=True)
    print(f"Found {len(rows)} BLE device(s):", flush=True)
    likely = []
    for rssi, addr, name, uuids, dev in rows:
        tag = " <-- LIKELY STRIP" if is_likely_strip(name, uuids) else ""
        print(f"  {addr}  RSSI={rssi:4d}  Name={name!r}{tag}", flush=True)
        if tag:
            likely.append((addr, name, dev))

    if not likely:
        print("\nNo likely LotusLamp X / MELK / ELK / MR. Star strip detected during scan.", flush=True)
        print("Make sure the strip is powered on and the mobile app is closed on your phone.", flush=True)
        return

    for addr, name, _ in likely:
        print(f"\nInspecting GATT services for {name!r} ({addr})...", flush=True)
        try:
            async with BleakClient(addr, timeout=10.0) as client:
                print(f"  Connected: {client.is_connected}", flush=True)
                for svc in client.services:
                    print(f"  Service: {svc.uuid} ({svc.description})", flush=True)
                    for char in svc.characteristics:
                        props = ",".join(char.properties)
                        print(f"    Char: {char.uuid}  props=[{props}]  ({char.description})", flush=True)
        except Exception as exc:
            print(f"  Failed to inspect {addr}: {exc}", flush=True)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        sys.exit(0)
