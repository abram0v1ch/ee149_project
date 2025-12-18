#!/usr/bin/env python3
"""
BLE-FSM Bridge for Mac
Connects ESP32 (via BLE Nordic UART) to VM FSM (via TCP).

ESP32 → BLE → Mac → TCP → VM FSM
VM FSM → TCP → Mac → BLE → ESP32

ESP32 contract (this bridge expects from BLE):
  - State-style messages:  "STATE:RUN_FWD", "STATE:RUN_BWD",
    "STATE:STOP_FWD", "STATE:STOP_BWD" (possibly with 1-char glitches
    like "STO_BWD", "RUL_BWD" etc.)
  - Optionally, legacy button tokens: BTN1/BTN2/BTN3/BTN4, FORWARD/BACKWARD,
    STOP_FWD/STOP_BACK, RESET, ESTOP

These are mapped to FSMSignals and forwarded to the VM.

VM/CV contract (from VM to ESP32 via BT):
  - Signals: RESUME and PAUSE
  - This bridge forwards them as plain strings "RESUME" / "PAUSE" over BLE.
"""

import asyncio
import sys
import os
import re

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

# Known ESP32 state tokens (after 'STATE:')
_KNOWN_STATES = [
    "RUN_FWD",
    "RUN_BWD",
    "STOP_FWD",
    "STOP_BWD",
]


def _levenshtein(a: str, b: str) -> int:
    """Small Levenshtein distance helper for fuzzy matching."""
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)

    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        curr = [i]
        for j, cb in enumerate(b, start=1):
            cost = 0 if ca == cb else 1
            curr.append(
                min(
                    prev[j] + 1,         # deletion
                    curr[j - 1] + 1,     # insertion
                    prev[j - 1] + cost,  # substitution
                )
            )
        prev = curr
    return prev[-1]


def _normalize_state_token(raw: str):
    """Normalize the token after STATE: to one of the known states.

    Accepts small typos (edit distance <= 2) like "STO_BWD" or "RUL_BWD".
    """
    raw = raw.strip().upper()
    if not raw:
        return None

    best = None
    best_dist = None
    for target in _KNOWN_STATES:
        d = _levenshtein(raw, target)
        if best_dist is None or d < best_dist:
            best_dist = d
            best = target

    if best is not None and best_dist is not None and best_dist <= 2:
        return best
    return None


class BLEFSMBridge:
    """Bridge between ESP32 BLE and VM FSM."""

    def __init__(self, vm_host: str, vm_port: int = 8888):
        """Initialize BLE-FSM bridge.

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

        # Legacy button mapping: ESP32 strings → FSMSignal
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
        # CV-side FSM is restricted to RESUME / PAUSE. Map those cleanly
        # through to the ESP32; you can interpret these on the microcontroller
        # as "start/continue" and "stop/hold" respectively.
        self.vm_to_esp32_map = {
            FSMSignal.RESUME: "RESUME",
            FSMSignal.PAUSE: "PAUSE",
        }

    def connect_to_vm(self) -> bool:
        """Connect to VM FSM server (blocking)."""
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
        """Handle signals from VM (RESUME / PAUSE)."""
        print(f"\n[Bridge] <<<< VM Signal: {signal.value}")

        # Map to ESP32 command
        esp32_cmd = self.vm_to_esp32_map.get(signal)

        if esp32_cmd:
            print(f"[Bridge] Sending to ESP32: {esp32_cmd}")
            # Queue the command to be sent to ESP32
            if self.ble_connected and self.ble_client:
                asyncio.create_task(self._send_to_esp32(esp32_cmd))

        # Special handling / debug logs
        if signal == FSMSignal.PAUSE:
            print("[Bridge] 🔴 PAUSE from VM (rod at threshold)")
            print("[Bridge]    CV FSM reports target length reached.")
        elif signal == FSMSignal.RESUME:
            print("[Bridge] 🟢 RESUME from VM (continue motion)")

    async def _send_to_esp32(self, message: str):
        """Send message to ESP32 via BLE."""
        if not self.ble_connected or not self.ble_client:
            return

        try:
            data = (message + "\n").encode('utf-8')

            # BLE-safe chunking (max 180 bytes per write)
            for i in range(0, len(data), 180):
                await self.ble_client.write_gatt_char(
                    NUS_RX_UUID,
                    data[i:i+180],
                    response=False,
                )

            print(f"[Bridge] BLE TX → ESP32: {message}")

        except Exception as e:
            print(f"[Bridge] Error sending to ESP32: {e}")

    def _map_state_to_signal(self, state_token: str):
        """Map a normalized STATE:* token to an FSMSignal.

        RUN_FWD  → START_FORWARD
        RUN_BWD  → START_BACK
        STOP_FWD → US_STOP_FOR
        STOP_BWD → US_STOP_BACK
        """
        mapping = {
            "RUN_FWD": FSMSignal.START_FORWARD,
            "RUN_BWD": FSMSignal.START_BACK,
            "STOP_FWD": FSMSignal.US_STOP_FOR,
            "STOP_BWD": FSMSignal.US_STOP_BACK,
        }
        return mapping.get(state_token)

    def _on_ble_notify(self, sender: int, data: bytearray):
        """Handle BLE notifications from ESP32.

        This function first tries to interpret messages of the form
        "STATE:<TOKEN>", tolerating small typos in <TOKEN>, and mapping
        them to FSMSignals. If that fails, it falls back to the legacy
        button_map.
        """
        try:
            text = data.decode("utf-8", errors="replace").strip()
        except Exception:
            text = repr(data)

        if not text:
            return

        print(f"\n[Bridge] BLE RX ← ESP32: {text}")

        signal = None

        # 1) Try STATE:... parsing (preferred for your ESP32 firmware)
        if "STATE:" in text.upper():
            upper = text.upper()
            idx = upper.find("STATE:")
            after = upper[idx + len("STATE:") :]
            m = re.match(r"([A-Z_]+)", after)
            if m:
                raw_state = m.group(1)
                norm = _normalize_state_token(raw_state)
                if norm:
                    print(f"[Bridge] Parsed BLE state → {norm}")
                    signal = self._map_state_to_signal(norm)

        # 2) Fallback: legacy button tokens
        if signal is None:
            signal = self.button_map.get(text.upper())

        if signal:
            print(f"[Bridge] Mapped to FSMSignal: {signal.value}")

            # Send to VM
            if self.vm_connected:
                print(f"[Bridge] >>>> Sending to VM: {signal.value}")
                self.vm_client.send_signal(signal)
            else:
                print("[Bridge] ⚠️  Not connected to VM")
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

                    print("\n" + "=" * 60)
                    print("BRIDGE ACTIVE")
                    print("=" * 60)
                    print("ESP32 ←BLE→ Mac ←TCP→ VM FSM")
                    print("=" * 60)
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
    global ESP32_ADDRESS

    print("=" * 70)
    print("BLE-FSM BRIDGE")
    print("=" * 70)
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
