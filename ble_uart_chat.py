import asyncio
import re
import sys
from bleak import BleakScanner, BleakClient

# ===== CONFIG (Matches your ESP32 Code) =====
TARGET_NAME  = "ESP32_BLE_UnoRelay"
NUS_RX_UUID  = "6E400002-B5A3-F393-E0A9-E50E24DCCA9E"  # Write (to ESP32)
NUS_TX_UUID  = "6E400003-B5A3-F393-E0A9-E50E24DCCA9E"  # Notify (from ESP32)
# ============================================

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
    """Try to correct minor typos after 'STATE:' to the closest known state."""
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


def on_notify(sender: int, data: bytearray):
    """Handles incoming messages from the Arduino/ESP32.

    We only care about ASCII state tokens like 'STATE:RUN_FWD'.
    The ESP32 is also sending binary/noisy or slightly corrupted data, so we:
      - Decode as ASCII (ignore non-ASCII)
      - Find the first 'STATE:' occurrence
      - Fuzzily match the following token to the closest known state
      - Ignore everything else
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

    print(f"\r[ESP32]: {state}")
    print("> ", end="", flush=True)


async def run_chat(client: BleakClient):
    """Loop to read user input and send to ESP32"""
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
            # response=True ensures it waits for GATT layer ack
            await client.write_gatt_char(NUS_RX_UUID, msg.encode(), response=True)


async def main():
    print(f"[ble] Scanning for {TARGET_NAME}...")

    # Auto-find device by name
    device = await BleakScanner.find_device_by_filter(
        lambda d, ad: d.name == TARGET_NAME
    )

    if not device:
        print(f"[error] Could not find {TARGET_NAME}. Is it turned on?")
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
