#!/usr/bin/env python3
"""BLE UART Chat Interface

This module provides a bidirectional chat interface with ESP32/Arduino devices
using Nordic UART Service (NUS) over Bluetooth Low Energy. It supports sending
commands and receiving state information from the connected device.

The module includes:
- Fuzzy matching for corrupted state messages
- Levenshtein distance algorithm for error correction
- Known state token recognition (RUN_FWD, RUN_BWD, STOP_FWD, STOP_BWD)

Usage:
    python -m src.bluetooth.utils.ble_uart_chat

Configuration:
    Modify TARGET_NAME to match your ESP32 device name
    Modify UUIDs if using custom NUS implementation

Author: EE149 Project
License: Apache 2.0
"""

import asyncio
import re
import sys
from bleak import BleakScanner, BleakClient
from typing import Optional

# ===== CONFIG (Matches ESP32 Code) =====
TARGET_NAME = "ESP32_BLE_UnoRelay"
NUS_RX_UUID = "6E400002-B5A3-F393-E0A9-E50E24DCCA9E"  # Write (to ESP32)
NUS_TX_UUID = "6E400003-B5A3-F393-E0A9-E50E24DCCA9E"  # Notify (from ESP32)
# ============================================

# Known ESP32 state tokens (after 'STATE:')
_KNOWN_STATES = [
    "RUN_FWD",
    "RUN_BWD",
    "STOP_FWD",
    "STOP_BWD",
]


def _levenshtein(a: str, b: str) -> int:
    """Calculate Levenshtein distance between two strings.
    
    The Levenshtein distance is the minimum number of single-character edits
    (insertions, deletions, or substitutions) required to change one string
    into another.
    
    Args:
        a: First string
        b: Second string
        
    Returns:
        Minimum edit distance between the two strings
    """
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


def _normalize_state_token(raw: str) -> Optional[str]:
    """Attempt to correct minor typos in state tokens using fuzzy matching.
    
    Args:
        raw: Raw state token string from the device
        
    Returns:
        Corrected state token if within distance threshold, None otherwise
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

    # Only accept small corrections (distance <= 2)
    if best is not None and best_dist is not None and best_dist <= 2:
        return best
    return None


def on_notify(sender: int, data: bytearray) -> None:
    """Handle incoming notifications from the Arduino/ESP32.

    This callback processes incoming data from the BLE device. It filters out
    binary/noisy data and extracts ASCII state tokens. The function:
    - Decodes as ASCII (ignoring non-ASCII bytes)
    - Finds 'STATE:' prefixes
    - Applies fuzzy matching to correct transmission errors
    - Displays recognized states to the console
    
    Args:
        sender: Characteristic handle that sent the notification
        data: Byte array received from the device
    """
    if not data:
        return

    # Decode as ASCII, ignoring bytes outside 0–127
    text = data.decode("ascii", errors="ignore")
    if not text:
        return

    # Fast path: ignore packets that clearly don't contain a state
    if "STATE:" not in text:
        return

    # Find the first 'STATE:' prefix
    idx = text.find("STATE:")
    if idx == -1:
        return

    # Extract the state token after 'STATE:'
    after = text[idx + len("STATE:"):]
    m = re.match(r"([A-Z_]+)", after)
    if not m:
        return

    raw_state = m.group(1)
    norm = _normalize_state_token(raw_state)
    if not norm:
        # Fall back to raw token if we can't confidently normalize
        state = f"STATE:{raw_state}"
    else:
        state = f"STATE:{norm}"

    print(f"\r[ESP32]: {state}")
    print("> ", end="", flush=True)


async def run_chat(client: BleakClient) -> None:
    """Run the interactive chat loop.
    
    Args:
        client: Connected BleakClient instance
    """
    print(f"\n[ble] Connected to {TARGET_NAME}")
    await client.start_notify(NUS_TX_UUID, on_notify)
    print("[ble] Notifications enabled. Ready for commands (1, 0, PAUSE, etc.)")
    print("--- Type and press Enter (Ctrl+C to quit) ---")

    loop = asyncio.get_running_loop()
    while True:
        # Read input from terminal without blocking the async loop
        line = await loop.run_in_executor(None, sys.stdin.readline)
        if not line:
            break

        msg = line.strip()
        if msg:
            # Send message to ESP32
            # response=True ensures it waits for GATT layer acknowledgment
            await client.write_gatt_char(NUS_RX_UUID, msg.encode(), response=True)


async def main():
    """Main entry point for BLE UART chat interface."""
    print(f"[ble] Scanning for {TARGET_NAME}...")

    # Auto-find device by name
    device = await BleakScanner.find_device_by_filter(
        lambda d, ad: d.name == TARGET_NAME
    )

    if not device:
        print(f"[error] Could not find '{TARGET_NAME}'. Is it powered on and advertising?")
        return

    print(f"[ble] Found device: {device.address}")

    try:
        async with BleakClient(device) as client:
            await run_chat(client)
    except KeyboardInterrupt:
        print("\n[chat] User exited.")
    except Exception as e:
        print(f"\n[ble] Connection error: {e}")


if __name__ == "__main__":
    asyncio.run(main())

