#!/usr/bin/env python3
"""
BLE-FSM Bridge for Mac
Connects ESP32 (via BLE Nordic UART) to VM FSM (via TCP).

ESP32 → BLE → Mac → TCP → VM FSM
VM FSM → TCP → Mac → BLE → ESP32
"""

import asyncio
import sys
import os

from bleak import BleakClient, BleakScanner

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.fsm_signals import FSMSignal
from core.bt_client import BTClient

# ===== CONFIG =====
# Change these to match your ESP32
ESP32_ADDRESS = "377D2673-A9D4-4C59-E9CD-33C4434D2D7D"
ESP32_NAME = "FSM_Controller"  # Optional: used for scanning

# Nordic UART Service UUIDs
NUS_SERVICE_UUID = "6e400001-b5a3-f393-e0a9-e50e24dcca9e"
NUS_RX_UUID = "6e400002-b5a3-f393-e0a9-e50e24dcca9e"  # Write to ESP32
NUS_TX_UUID = "6e400003-b5a3-f393-e0a9-e50e24dcca9e"  # Notify from ESP32

RECONNECT_DELAY = 2.0
# ==================


class BLEFSMBridge:
    """Bridge between ESP32 BLE and VM FSM."""
    
    def __init__(self, vm_host: str, vm_port: int = 8888):
        """
        Initialize BLE-FSM bridge.
        
        Args:
            vm_host: VM IP address
            vm_port: VM server port
        """
        self.vm_host = vm_host
        self.vm_port = vm_port
        self.vm_client = BTClient()
        self.vm_connected = False
        
        self.ble_client = None
        self.ble_connected = False
        
        # Button mapping: ESP32 strings → FSMSignal
        self.button_map = {
            'BTN1': FSMSignal.START_FORWARD,
            'BTN2': FSMSignal.START_BACK,
            'BTN3': FSMSignal.US_STOP_FOR,
            'BTN4': FSMSignal.US_STOP_BACK,
            'FORWARD': FSMSignal.START_FORWARD,
            'BACKWARD': FSMSignal.START_BACK,
            'STOP_FWD': FSMSignal.US_STOP_FOR,
            'STOP_BACK': FSMSignal.US_STOP_BACK,
            'RESET': FSMSignal.RESET,
            'ESTOP': FSMSignal.EMERGENCY_STOP,
        }
        
        # VM signal → ESP32 command
        self.vm_to_esp32_map = {
            FSMSignal.CV_STOP: "LED_ON",
            FSMSignal.START_FORWARD: "LED_BLINK",
            FSMSignal.START_BACK: "LED_PULSE",
        }
    
    def connect_to_vm(self) -> bool:
        """
        Connect to VM FSM server (blocking).
        
        Returns:
            True if connected
        """
        print(f"[Bridge] Connecting to VM at {self.vm_host}:{self.vm_port}...")
        
        if self.vm_client.connect(self.vm_host, self.vm_port):
            print("[Bridge] ✓ Connected to VM FSM")
            self.vm_client.set_signal_callback(self._handle_vm_signal)
            self.vm_connected = True
            return True
        else:
            print("[Bridge] ✗ Failed to connect to VM")
            return False
    
    def _handle_vm_signal(self, signal: FSMSignal):
        """
        Handle signals from VM.
        
        Args:
            signal: Signal from VM
        """
        print(f"\n[Bridge] <<<< VM Signal: {signal.value}")
        
        # Map to ESP32 command
        esp32_cmd = self.vm_to_esp32_map.get(signal)
        
        if esp32_cmd:
            print(f"[Bridge] Sending to ESP32: {esp32_cmd}")
            # Queue the command to be sent to ESP32
            if self.ble_connected and self.ble_client:
                asyncio.create_task(self._send_to_esp32(esp32_cmd))
        
        # Special handling
        if signal == FSMSignal.CV_STOP:
            print("[Bridge] 🔴 THRESHOLD REACHED!")
            print("[Bridge]    FSM detected 28cm threshold")
            print("[Bridge]    LED should turn ON on ESP32")
    
    async def _send_to_esp32(self, message: str):
        """
        Send message to ESP32 via BLE.
        
        Args:
            message: Message string to send
        """
        if not self.ble_connected or not self.ble_client:
            return
        
        try:
            data = (message + "\n").encode('utf-8')
            
            # BLE-safe chunking (max 180 bytes per write)
            for i in range(0, len(data), 180):
                await self.ble_client.write_gatt_char(
                    NUS_RX_UUID,
                    data[i:i+180],
                    response=False
                )
            
            print(f"[Bridge] BLE TX → ESP32: {message}")
        
        except Exception as e:
            print(f"[Bridge] Error sending to ESP32: {e}")
    
    def _on_ble_notify(self, sender: int, data: bytearray):
        """
        Handle BLE notifications from ESP32.
        
        Args:
            sender: Characteristic handle
            data: Data from ESP32
        """
        try:
            text = data.decode("utf-8", errors="replace").strip()
        except Exception:
            text = repr(data)
        
        if not text:
            return
        
        print(f"\n[Bridge] BLE RX ← ESP32: {text}")
        
        # Map to FSM signal
        signal = self.button_map.get(text.upper())
        
        if signal:
            print(f"[Bridge] Mapped to: {signal.value}")
            
            # Send to VM
            if self.vm_connected:
                print(f"[Bridge] >>>> Sending to VM: {signal.value}")
                self.vm_client.send_signal(signal)
            else:
                print(f"[Bridge] ⚠️  Not connected to VM")
        else:
            print(f"[Bridge] Unknown command from ESP32: {text}")
    
    async def run(self):
        """Main run loop with auto-reconnect."""
        while True:
            try:
                print(f"\n[Bridge] Connecting to ESP32 at {ESP32_ADDRESS}...")
                
                async with BleakClient(ESP32_ADDRESS) as client:
                    self.ble_client = client
                    self.ble_connected = True
                    
                    print("[Bridge] ✓ Connected to ESP32 via BLE")
                    
                    # Enable notifications
                    await client.start_notify(NUS_TX_UUID, self._on_ble_notify)
                    print("[Bridge] ✓ BLE notifications enabled")
                    
                    print("\n" + "="*60)
                    print("BRIDGE ACTIVE")
                    print("="*60)
                    print("ESP32 ←BLE→ Mac ←TCP→ VM FSM")
                    print("="*60)
                    print("\nPress Ctrl+C to quit\n")
                    
                    # Keep connection alive
                    while client.is_connected:
                        await asyncio.sleep(1)
            
            except KeyboardInterrupt:
                print("\n[Bridge] Shutting down...")
                break
            
            except Exception as e:
                print(f"[Bridge] Disconnected / error: {e}")
                self.ble_connected = False
                self.ble_client = None
                
                print(f"[Bridge] Reconnecting in {RECONNECT_DELAY} seconds...")
                await asyncio.sleep(RECONNECT_DELAY)
        
        # Cleanup
        if self.vm_connected:
            self.vm_client.disconnect()
        
        print("[Bridge] Goodbye!")


async def scan_for_esp32():
    """Scan for BLE devices to find ESP32."""
    print("\n[Scan] Scanning for BLE devices (5 seconds)...")
    
    devices = await BleakScanner.discover(timeout=5.0)
    
    if not devices:
        print("[Scan] No devices found")
        return None
    
    print(f"\n[Scan] Found {len(devices)} devices:")
    for i, device in enumerate(devices):
        name = device.name or "Unknown"
        print(f"  {i+1}. {name} ({device.address})")
    
    # Look for FSM_Controller
    for device in devices:
        if device.name and "FSM" in device.name.upper():
            print(f"\n[Scan] Found FSM device: {device.name} ({device.address})")
            return device.address
    
    return None


async def main():
    """Main entry point."""
    print("="*70)
    print("BLE-FSM BRIDGE")
    print("="*70)
    print("\nConnects ESP32 (BLE) ↔ Mac ↔ VM FSM (TCP)\n")
    
    # Get VM address
    print("[Setup] VM Configuration")
    vm_host = input("Enter VM IP address: ").strip()
    
    if not vm_host:
        print("No VM address provided")
        return
    
    # Ask if we should scan for ESP32
    scan = input("\nScan for ESP32? (y/n): ").strip().lower()
    
    esp32_address = ESP32_ADDRESS
    
    if scan == 'y':
        found = await scan_for_esp32()
        if found:
            use_found = input(f"Use found device {found}? (y/n): ").strip().lower()
            if use_found == 'y':
                esp32_address = found
                # Update global
                global ESP32_ADDRESS
                ESP32_ADDRESS = esp32_address
    
    print(f"\n[Setup] Using ESP32 address: {esp32_address}")
    print(f"[Setup] VM address: {vm_host}:8888")
    
    # Create bridge
    bridge = BLEFSMBridge(vm_host, vm_port=8888)
    
    # Connect to VM (blocking)
    if not bridge.connect_to_vm():
        print("\n[Error] Could not connect to VM. Make sure VM FSM is running.")
        print("[Error] Run on VM: python3 motion_fsm_demo.py")
        return
    
    print("\n[Setup] ✓ Connected to VM FSM")
    print(f"[Setup] Now connecting to ESP32 via BLE...")
    
    # Run BLE loop
    await bridge.run()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\nInterrupted")
