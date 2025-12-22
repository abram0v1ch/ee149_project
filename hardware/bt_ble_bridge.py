#!/usr/bin/env python3
"""
BLE (Bluetooth Low Energy) Bridge for Mac
Connects BLE buttons/devices to VM FSM control system.

Works with:
- BLE buttons (like Flic, Bttn, etc.)
- Arduino BLE devices
- ESP32 BLE devices
- Generic BLE peripherals

Requires: bleak library (pip install bleak)
"""

import sys
import asyncio
from typing import Optional
import time

try:
    from bleak import BleakClient, BleakScanner
except ImportError:
    print("ERROR: bleak library not installed")
    print("Install with: pip install bleak")
    sys.exit(1)

# Import the BT client (same directory)
from bt_client import BTClient


class BLEBridge:
    """Bridge for BLE devices to VM FSM."""
    
    def __init__(self, vm_host: str, vm_port: int = 8888):
        """
        Initialize BLE bridge.
        
        Args:
            vm_host: VM IP address
            vm_port: VM server port
        """
        self.vm_host = vm_host
        self.vm_port = vm_port
        self.client = BTClient()
        self.ble_client: Optional[BleakClient] = None
        self.running = False
        
        # BLE characteristics (will be configured per device)
        self.notify_char_uuid = None
        
    def connect_to_vm(self) -> bool:
        """Connect to VM FSM server."""
        print(f"[BLE Bridge] Connecting to VM at {self.vm_host}:{self.vm_port}...")
        
        if self.client.connect(self.vm_host, self.vm_port):
            print("[BLE Bridge] ✓ Connected to VM FSM")
            self.client.set_signal_callback(self._handle_vm_signal)
            self.running = True
            return True
        else:
            print("[BLE Bridge] ✗ Failed to connect to VM")
            return False
    
    def _handle_vm_signal(self, signal: str):
        """Handle signals from VM."""
        print(f"\n[BLE Bridge] <<<< VM Signal: {signal}")
        
        if signal == "THRESHOLD_REACHED":
            print("[BLE Bridge] 🔴 THRESHOLD REACHED!")
            # Could trigger BLE device feedback here
    
    def send_to_vm(self, signal: str):
        """Send signal to VM."""
        print(f"[BLE Bridge] >>>> Sending to VM: {signal}")
        self.client.send_signal(signal)
    
    async def scan_devices(self, duration: float = 5.0):
        """
        Scan for BLE devices.
        
        Args:
            duration: Scan duration in seconds
        """
        print(f"\n[BLE Bridge] Scanning for BLE devices ({duration}s)...")
        devices = await BleakScanner.discover(timeout=duration)
        
        if not devices:
            print("[BLE Bridge] No BLE devices found")
            return []
        
        print(f"\n[BLE Bridge] Found {len(devices)} devices:")
        for i, device in enumerate(devices):
            print(f"  {i+1}. {device.name or 'Unknown'} ({device.address})")
            print(f"     RSSI: {device.rssi} dBm")
        
        return devices
    
    async def connect_ble_device(self, address: str):
        """
        Connect to BLE device.
        
        Args:
            address: BLE device MAC address
        """
        try:
            print(f"\n[BLE Bridge] Connecting to BLE device: {address}")
            self.ble_client = BleakClient(address)
            await self.ble_client.connect()
            
            print("[BLE Bridge] ✓ Connected to BLE device")
            
            # List services and characteristics
            print("\n[BLE Bridge] Available services:")
            for service in self.ble_client.services:
                print(f"  Service: {service.uuid}")
                for char in service.characteristics:
                    print(f"    Characteristic: {char.uuid}")
                    print(f"      Properties: {char.properties}")
            
            return True
            
        except Exception as e:
            print(f"[BLE Bridge] ✗ Failed to connect to BLE device: {e}")
            return False
    
    async def start_notifications(self, char_uuid: str):
        """
        Start notifications from BLE characteristic.
        
        Args:
            char_uuid: Characteristic UUID to subscribe to
        """
        try:
            await self.ble_client.start_notify(char_uuid, self._ble_notification_handler)
            print(f"[BLE Bridge] ✓ Subscribed to notifications: {char_uuid}")
            self.notify_char_uuid = char_uuid
        except Exception as e:
            print(f"[BLE Bridge] ✗ Failed to start notifications: {e}")
    
    def _ble_notification_handler(self, sender, data: bytearray):
        """
        Handle notifications from BLE device.
        
        Args:
            sender: Characteristic handle
            data: Notification data
        """
        print(f"\n[BLE Bridge] BLE Notification: {data.hex()}")
        
        # Parse button press
        signal = self._parse_ble_data(data)
        if signal:
            self.send_to_vm(signal)
    
    def _parse_ble_data(self, data: bytearray) -> Optional[str]:
        """
        Parse BLE data to FSM signal.
        
        Args:
            data: Raw BLE data
            
        Returns:
            FSM signal or None
        """
        # Try to decode as string
        try:
            text = data.decode('utf-8').strip()
            if text:
                print(f"[BLE Bridge] Decoded: '{text}'")
                
                # Button mappings
                mapping = {
                    'BTN1': 'START',
                    'BTN2': 'CUT_TO_RETURN',
                    'BUTTON1': 'START',
                    'BUTTON2': 'CUT_TO_RETURN',
                    '1': 'START',
                    '2': 'CUT_TO_RETURN',
                    'START': 'START',
                    'CUT': 'CUT_TO_RETURN',
                }
                
                return mapping.get(text.upper())
        except:
            pass
        
        # Try to parse as button press (common format: first byte is button ID)
        if len(data) > 0:
            button_id = data[0]
            
            if button_id == 0x01:  # Button 1
                return 'START'
            elif button_id == 0x02:  # Button 2
                return 'CUT_TO_RETURN'
        
        return None
    
    async def disconnect_ble(self):
        """Disconnect from BLE device."""
        if self.ble_client and self.ble_client.is_connected:
            await self.ble_client.disconnect()
            print("[BLE Bridge] Disconnected from BLE device")
    
    def disconnect_vm(self):
        """Disconnect from VM."""
        self.running = False
        self.client.disconnect()


async def main_async():
    """Main async function for BLE bridge."""
    print("=" * 70)
    print("BLE Bridge - Mac to VM FSM")
    print("=" * 70)
    
    # Get VM address
    print("\n[Step 1] VM Connection")
    vm_host = input("Enter VM IP address: ").strip()
    if not vm_host:
        print("No VM address provided")
        return
    
    # Create bridge
    bridge = BLEBridge(vm_host)
    
    # Connect to VM
    if not bridge.connect_to_vm():
        return
    
    # Scan for BLE devices
    print("\n[Step 2] BLE Device Discovery")
    devices = await bridge.scan_devices(duration=5.0)
    
    if not devices:
        print("\nNo BLE devices found. Make sure your device is:")
        print("  1. Powered on")
        print("  2. In pairing/advertising mode")
        print("  3. Within range of your Mac")
        return
    
    # Select device
    device_num = input(f"\nSelect device (1-{len(devices)}): ").strip()
    try:
        selected_device = devices[int(device_num) - 1]
    except:
        print("Invalid selection")
        return
    
    # Connect to BLE device
    if not await bridge.connect_ble_device(selected_device.address):
        return
    
    # Get characteristic UUID for notifications
    print("\n[Step 3] Characteristic Selection")
    print("Enter the characteristic UUID to receive button presses from.")
    print("(Common UUIDs: 0000ffe1-0000-1000-8000-00805f9b34fb for HM-10)")
    char_uuid = input("Characteristic UUID (or press Enter for common default): ").strip()
    
    if not char_uuid:
        # Try common UUIDs
        char_uuid = "0000ffe1-0000-1000-8000-00805f9b34fb"
        print(f"Using default: {char_uuid}")
    
    # Start notifications
    await bridge.start_notifications(char_uuid)
    
    print("\n" + "=" * 70)
    print("✓ Bridge Active - BLE Device ↔ VM FSM")
    print("=" * 70)
    print("\nListening for button presses from BLE device...")
    print("Press Ctrl+C to stop\n")
    
    try:
        # Keep running
        while bridge.running:
            await asyncio.sleep(1)
    
    except KeyboardInterrupt:
        print("\n\nStopping bridge...")
    
    finally:
        await bridge.disconnect_ble()
        bridge.disconnect_vm()
        print("Bridge stopped.")


def main():
    """Main entry point."""
    try:
        asyncio.run(main_async())
    except KeyboardInterrupt:
        print("\nInterrupted")


if __name__ == "__main__":
    main()
