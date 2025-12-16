# BLE Hardware Setup for Motion FSM

## 🎯 Complete System

```
┌──────────────┐         ┌──────────────┐         ┌──────────────┐
│    ESP32     │   BLE   │     Mac      │   TCP   │      VM      │
│  (Buttons)   │ ◄─────► │   Bridge     │ ◄─────► │  FSM Server  │
│              │         │   Script     │         │              │
└──────────────┘         └──────────────┘         └──────────────┘
  Press BTN1         ble_fsm_bridge.py        motion_fsm_demo.py
     ↓
  BLE: "BTN1"
     ↓
  Mac: START_FORWARD
     ↓
  VM: FOR state
```

## 📋 What You Need

### Hardware
- **ESP32 DevKit** (any variant)
- **2 Push buttons**
- **Wires** (or breadboard)

### Software
- **Arduino IDE** with ESP32 support
- **Python 3** on Mac with `bleak` library

## 🔧 Hardware Wiring

```
ESP32 Board
├── GPIO 4 ─┬─[Button 1]─ GND  (START_FORWARD)
├── GPIO 5 ─┬─[Button 2]─ GND  (START_BACK)
├── GPIO 2 ─── LED (built-in, no wiring needed)
└── USB ─── Computer (for programming & power)
```

**Button wiring:**
- One terminal → GPIO pin
- Other terminal → GND
- Internal pull-up resistor used (no external resistor needed)

## 📦 Setup Steps

### Step 1: Install Arduino IDE & ESP32

1. **Download Arduino IDE** from https://www.arduino.cc/en/software

2. **Add ESP32 Board Support:**
   - Open Arduino IDE
   - File → Preferences
   - Additional Board Manager URLs: 
     ```
     https://dl.espressif.com/dl/package_esp32_index.json
     ```
   - Tools → Board → Boards Manager
   - Search "esp32" and install "esp32 by Espressif Systems"

3. **Select Board:**
   - Tools → Board → ESP32 Arduino → ESP32 Dev Module

### Step 2: Upload ESP32 Code

1. **Open the sketch:**
   ```
   arduino_examples/esp32_nus_fsm.ino
   ```

2. **Connect ESP32 via USB**

3. **Select Port:**
   - Tools → Port → /dev/cu.usbserial-XXXX (on Mac)

4. **Upload:**
   - Click Upload button (→)
   - Wait for "Done uploading"

5. **Open Serial Monitor:**
   - Tools → Serial Monitor
   - Set baud rate: 115200
   - You should see:
     ```
     ╔════════════════════════════════════════╗
     ║  ESP32 NUS FSM Controller v2.0        ║
     ╚════════════════════════════════════════╝
     
     ✓ BLE initialized
     Ready! Waiting for connection...
     ```

### Step 3: Get ESP32 BLE Address

**On Mac:**

1. **Open System Preferences → Bluetooth**
2. Look for device named: **FSM_Controller**
3. Note the address (looks like: `377D2673-A9D4-4C59-E9CD-33C4434D2D7D`)

**OR use Python:**

```bash
pip install bleak
python3 -c "
import asyncio
from bleak import BleakScanner

async def scan():
    devices = await BleakScanner.discover()
    for d in devices:
        if 'FSM' in (d.name or ''):
            print(f'{d.name}: {d.address}')

asyncio.run(scan())
"
```

### Step 4: Install Python Dependencies on Mac

```bash
pip install bleak
```

### Step 5: Copy Bridge Script to Mac

```bash
# From VM to Mac
scp ee149@<VM_IP>:/home/ee149/ee149_project/demos/bluetooth/hardware_examples/ble_fsm_bridge.py ~/

# Copy core modules too
scp -r ee149@<VM_IP>:/home/ee149/ee149_project/demos/bluetooth/core ~/bluetooth_core
```

### Step 6: Configure ESP32 Address

Edit `ble_fsm_bridge.py` line 16:

```python
ESP32_ADDRESS = "YOUR-ESP32-ADDRESS-HERE"
```

Replace with your ESP32's BLE address from Step 3.

## 🚀 Running the System

### Terminal 1 (VM) - Start FSM Server

```bash
cd /home/ee149/ee149_project/demos/bluetooth
python3 motion_fsm_demo.py
```

Wait for:
```
[BT Server] Waiting for client connection...
```

### Terminal 2 (Mac) - Start BLE Bridge

```bash
python3 ~/ble_fsm_bridge.py
```

Enter VM IP when prompted.

You should see:
```
[Bridge] ✓ Connected to VM FSM
[Bridge] ✓ Connected to ESP32 via BLE
[Bridge] ✓ BLE notifications enabled

============================================================
BRIDGE ACTIVE
============================================================
ESP32 ←BLE→ Mac ←TCP→ VM FSM
============================================================
```

### Terminal 3 (Optional) - ESP32 Serial Monitor

To see what ESP32 is doing:
```
Arduino IDE → Tools → Serial Monitor (115200 baud)
```

## 🎮 Using the System

### Press Button 1 on ESP32

**ESP32 Serial Monitor:**
```
========== SENT TO MAC ==========
[TX] Message: BTN1
=================================
```

**Mac Bridge:**
```
[Bridge] BLE RX ← ESP32: BTN1
[Bridge] Mapped to: START_FORWARD
[Bridge] >>>> Sending to VM: START_FORWARD
```

**VM:**
```
[FSM] Received signal: START_FORWARD
[FSM] Current state: STP_FOR
[FSM] → Starting forward motion and measurement
[FSM] New state: FOR
```

### When Threshold Reached (VM → ESP32)

**VM detects 28cm:**
```
[FSM] 🎯 THRESHOLD REACHED: 28.50 cm >= 28.00 cm
[FSM] Sending signal: CV_STOP
```

**Mac Bridge:**
```
[Bridge] <<<< VM Signal: CV_STOP
[Bridge] Sending to ESP32: LED_ON
[Bridge] BLE TX → ESP32: LED_ON
```

**ESP32:**
```
========== RECEIVED FROM MAC ==========
[RX] Command: LED_ON
[Action] LED turned ON
=======================================
```
🔴 **LED lights up!**

## 🔍 Troubleshooting

### ESP32 not visible

1. **Check ESP32 is powered on** (USB connected)
2. **Check Serial Monitor** - should show "Ready! Waiting for connection"
3. **Reset ESP32** - press RST button

### Can't connect to ESP32

```bash
# On Mac - scan for devices
python3 -c "
import asyncio
from bleak import BleakScanner

async def scan():
    print('Scanning...')
    devices = await BleakScanner.discover(timeout=10.0)
    for d in devices:
        print(f'{d.name or \"Unknown\"}: {d.address}')

asyncio.run(scan())
"
```

### Bridge shows "Unknown command"

Check button mapping in `ble_fsm_bridge.py` line 34:
```python
self.button_map = {
    'BTN1': FSMSignal.START_FORWARD,  # ← Change if ESP32 sends different string
    'BTN2': FSMSignal.START_BACK,
}
```

### LED doesn't light up

1. **Check ESP32 Serial Monitor** - should show "LED turned ON"
2. **Check bridge** - should show "Sending to ESP32: LED_ON"
3. **Try manual test:**
   ```bash
   # While bridge is running, in another terminal:
   python3 -c "
   import asyncio
   from bleak import BleakClient
   
   async def test():
       async with BleakClient('YOUR-ESP32-ADDRESS') as client:
           await client.write_gatt_char(
               '6e400002-b5a3-f393-e0a9-e50e24dcca9e',
               b'LED_ON\n',
               response=False
           )
   
   asyncio.run(test())
   "
   ```

## 📊 Command Reference

### ESP32 → Mac → VM

| Button | ESP32 Sends | Mac Translates | VM FSM Action |
|--------|-------------|----------------|---------------|
| Button 1 | `BTN1` | `START_FORWARD` | Start forward motion |
| Button 2 | `BTN2` | `START_BACK` | Start return motion |

### VM → Mac → ESP32

| VM Event | Mac Sends | ESP32 Action |
|----------|-----------|--------------|
| `CV_STOP` | `LED_ON` | Turn on LED |
| `START_FORWARD` | `LED_BLINK` | Blink LED 3x |
| `START_BACK` | `LED_PULSE` | Pulse LED |

## 🎨 Customization

### Add More Buttons

**In ESP32 code:**
```cpp
#define BUTTON3_PIN 18

if (btn3 == LOW && btn3_last == HIGH) {
    sendBLE("BTN3");
}
```

**In bridge code:**
```python
self.button_map = {
    'BTN1': FSMSignal.START_FORWARD,
    'BTN2': FSMSignal.START_BACK,
    'BTN3': FSMSignal.US_STOP_FOR,  # ← Add new mapping
}
```

### Change LED Patterns

**In ESP32 code (RxCallbacks):**
```cpp
else if (command == "CUSTOM_PATTERN") {
    // Your custom LED pattern here
    for (int i = 0; i < 5; i++) {
        digitalWrite(LED_PIN, HIGH);
        delay(50);
        digitalWrite(LED_PIN, LOW);
        delay(50);
    }
}
```

## 🎓 Next Steps

1. ✅ Upload ESP32 code
2. ✅ Get ESP32 BLE address
3. ✅ Configure bridge script
4. ✅ Test connection
5. ✅ Control FSM with buttons!

---

**Issues?** Check the Serial Monitor on all three terminals (ESP32, Mac, VM) to see where the communication is breaking down.
