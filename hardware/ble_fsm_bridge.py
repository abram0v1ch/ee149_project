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
# If you leave ESP32_ADDRESS as an empty string, the bridge will
# automatically scan for a device whose advertised name matches
# ESP32_NAME (same behaviour as ble_uart_chat.py).
ESP32_ADDRESS = "BE552378-D29A-A1FD-2956-F65C497468DA"  # e.g. "377D2673-A9D4-4C59-E9CD-33C4434D2D7D"
ESP32_NAME = "ESP32_BLE_UnoRelay"  # Name used by your chat script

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

    def __init__(self, vm_host: str, vm_port: int = 8888, esp32_address: str | None = None):
        """Initialize BLE-FSM bridge.

        Args:
            vm_host: VM IP address
            vm_port: VM server port
        """
        self.vm_host = vm_host
        self.vm_port = vm_port
        self.vm_client = BTClient()
        self.vm_connected = False

        # BLE connection state
        self.ble_client = None
        self.ble_connected = False
        # Use provided address, fall back to global default
        self.esp32_address = esp32_address or ESP32_ADDRESS

        # Queue for messages to send to ESP32 (bridge between sync and async)
        self.esp32_tx_queue = asyncio.Queue()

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
            # Queue the command to be sent to ESP32 (thread-safe)
            if self.ble_connected and self.ble_client:
                # Put message in queue - this is thread-safe with asyncio.Queue
                self.esp32_tx_queue.put_nowait(esp32_cmd)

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

        This mirrors the receive/parse logic in ``ble_uart_chat.on_notify``:
          - Decode as ASCII, ignoring non-ASCII bytes.
          - Fast-ignore packets with no "STATE:" substring.
          - Extract the first token after "STATE:" and normalize it.
          - Print the interpreted state exactly as ble_uart_chat does.
          - Additionally, map normalized states to FSMSignals and forward to VM.
        """
        if not data:
            return

        # Decode as ASCII, ignoring bytes outside 0–127
        text = data.decode("ascii", errors="ignore")
        if not text:
            return

        # Ignore packets that clearly do not contain a state token
        if "STATE:" not in text:
            return

        # Find the first 'STATE:' prefix
        idx = text.find("STATE:")
        if idx == -1:
            return

        # Take everything after 'STATE:' up to whitespace/newline
        after = text[idx + len("STATE:") :]
        m = re.match(r"([A-Z_]+)", after)
        if not m:
            return

        raw_state = m.group(1)
        norm = _normalize_state_token(raw_state)
        if not norm:
            # Fall back to the raw token if we can't confidently normalize
            state = f"STATE:{raw_state}"
        else:
            state = f"STATE:{norm}"

        # Print exactly like ble_uart_chat
        print(f"\r[ESP32]: {state}")
        print("> ", end="", flush=True)

        # Only forward to VM when we have a normalized, known state
        if not norm:
            return

        signal = self._map_state_to_signal(norm)
        if not signal:
            return

        if self.vm_connected:
            print(f"\n[Bridge] >>>> Sending to VM: {signal.value}")
            self.vm_client.send_signal(signal)
        else:
            print("\n[Bridge] ⚠️  Not connected to VM")

    async def _process_tx_queue(self):
        """Process messages to send to ESP32 from the queue."""
        while True:
            try:
                # Wait for message in queue
                message = await self.esp32_tx_queue.get()
                
                # Send to ESP32
                await self._send_to_esp32(message)
                
                # Mark task as done
                self.esp32_tx_queue.task_done()
                
            except Exception as e:
                print(f"[Bridge] Error processing TX queue: {e}")

    async def run(self):
        """Main run loop with auto-reconnect."""
        # Start the TX queue processor as a background task
        tx_task = asyncio.create_task(self._process_tx_queue())
        
        try:
            while True:
                try:
                    print(f"\n[Bridge] Connecting to ESP32 at {self.esp32_address}...")

                    async with BleakClient(self.esp32_address) as client:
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

        finally:
            # Cancel TX task
            tx_task.cancel()
            try:
                await tx_task
            except asyncio.CancelledError:
                pass
            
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

    # 1) Prefer exact name match (same as ble_uart_chat.py)
    if ESP32_NAME:
        for device in devices:
            if device.name and device.name == ESP32_NAME:
                print(f"\n[Scan] Found ESP32 by name: {device.name} ({device.address})")
                return device.address

    # 2) Fallback: look for devices with 'FSM' in the name
    for device in devices:
        if device.name and "FSM" in device.name.upper():
            print(f"\n[Scan] Found FSM device: {device.name} ({device.address})")
            return device.address

    print("[Scan] No matching ESP32 device found")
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
                # Update global default for logs and future runs
                ESP32_ADDRESS = esp32_address

    print(f"\n[Setup] Using ESP32 address: {esp32_address}")
    print(f"[Setup] VM address: {vm_host}:8888")

    # Create bridge, passing the resolved ESP32 BLE address
    bridge = BLEFSMBridge(vm_host, vm_port=8888, esp32_address=esp32_address)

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
