#!/usr/bin/env python3
"""BLE Scanner Utility

This module provides functionality to scan for nearby Bluetooth Low Energy (BLE) devices.
It displays device information including name, MAC address, and signal strength (RSSI).

Usage:
    python -m src.bluetooth.utils.ble_scanner

Author: EE149 Project
License: Apache 2.0
"""

import asyncio
from bleak import BleakScanner


async def scan_ble_devices(timeout: float = 8.0) -> None:
    """Scan for BLE devices and display their information.
    
    Args:
        timeout: Scan duration in seconds (default: 8.0)
    """
    print(f"Scanning for {timeout}s...")
    devices = await BleakScanner.discover(timeout=timeout)
    
    if not devices:
        print("No BLE devices found.")
        return
    
    print(f"\nFound {len(devices)} device(s):\n")
    for device in devices:
        rssi = getattr(device, 'rssi', 'N/A')
        print(f"Name: {device.name or 'Unknown':30}  Address: {device.address}  RSSI: {rssi}")


async def main():
    """Main entry point for BLE scanner."""
    await scan_ble_devices()


if __name__ == "__main__":
    asyncio.run(main())

