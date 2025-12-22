#!/usr/bin/env python3
"""BLE Nordic UART Service (NUS) Finder

This module scans for BLE devices advertising the Nordic UART Service (NUS).
The NUS service is commonly used by ESP32 and other microcontrollers for
wireless serial communication over BLE.

Usage:
    python -m src.bluetooth.utils.ble_nus_finder

Author: EE149 Project
License: Apache 2.0
"""

import asyncio
from bleak import BleakScanner
from typing import Dict, Tuple, List

# Nordic UART Service UUID
NUS_SERVICE_UUID = "6e400001-b5a3-f393-e0a9-e50e24dcca9e"


async def find_nus_devices(timeout: float = 10.0) -> Dict[str, Tuple[str, str, int, List[str]]]:
    """Scan for BLE devices advertising Nordic UART Service.
    
    Args:
        timeout: Scan duration in seconds (default: 10.0)
        
    Returns:
        Dictionary mapping device addresses to (name, address, rssi, service_uuids)
    """
    found = {}
    
    def detection_callback(device, advertisement_data):
        """Callback invoked when a BLE device is detected."""
        uuids = [u.lower() for u in (advertisement_data.service_uuids or [])]
        if NUS_SERVICE_UUID in uuids:
            found[device.address] = (
                device.name,
                device.address,
                advertisement_data.rssi,
                advertisement_data.service_uuids
            )
            print(f"[NUS] Found: {device.name or 'Unknown'} "
                  f"({device.address}) RSSI: {advertisement_data.rssi}")
    
    scanner = BleakScanner(detection_callback=detection_callback)
    print(f"Scanning for NUS UART advertisers ({timeout}s)...")
    await scanner.start()
    await asyncio.sleep(timeout)
    await scanner.stop()
    
    return found


async def main():
    """Main entry point for NUS finder."""
    devices = await find_nus_devices()
    
    if not devices:
        print("\n❌ No NUS advertisers found.")
        print("Note: If you expected to find an ESP32:")
        print("  - Ensure it's powered on and advertising")
        print("  - Check that it's advertising the NUS UUID")
        print("  - Make sure it's not already connected to another device")
    else:
        print(f"\n✅ Found {len(devices)} NUS device(s):")
        print("\nCandidates (copy an address for connection):")
        for name, addr, rssi, _ in devices.values():
            print(f"  Address: {addr}")
            print(f"    Name: {name or 'Unknown'}")
            print(f"    RSSI: {rssi}")
            print()


if __name__ == "__main__":
    asyncio.run(main())

