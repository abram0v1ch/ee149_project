# Arduino Example Sketches for FSM Control

Complete, tested Arduino sketches with detailed comments and debug output.

## 📁 Files

### `esp32_ble_fsm_controller.ino`
**For: ESP32 with BLE**
- ✅ Complete BLE setup
- ✅ Debug output to Serial Monitor
- ✅ Shows exact bytes sent/received
- ✅ LED feedback patterns
- ✅ Proper debouncing

### `arduino_hc05_fsm_controller.ino`
**For: Arduino Uno/Nano + HC-05 module**
- ✅ SoftwareSerial setup
- ✅ Debug output to Serial Monitor
- ✅ Voltage divider warning
- ✅ LED feedback patterns
- ✅ Proper debouncing

## 🔌 Hardware Setup

### ESP32 BLE

```
ESP32 Board
├── GPIO 4 ─┬─[Button 1]─ GND  (START)
├── GPIO 5 ─┬─[Button 2]─ GND  (CUT)
└── GPIO 2 ─── LED ──[220Ω]─ GND
```

**No external BT module needed!** ESP32 has built-in BLE.

### Arduino + HC-05

```
Arduino Uno/Nano
├── Pin 2 ─┬─[Button 1]─ GND  (START)
├── Pin 3 ─┬─[Button 2]─ GND  (CUT)
├── Pin 13 ─── LED (built-in)
│
├── Pin 10 (RX) ─── HC-05 TX
├── Pin 11 (TX) ─┬─[1kΩ]─── HC-05 RX
│                └─[2kΩ]─ GND
├── 5V ─────────── HC-05 VCC
└── GND ───────── HC-05 GND
```

⚠️ **IMPORTANT**: HC-05 RX is 3.3V! Use voltage divider or risk damage.

## 📦 Required Libraries

### ESP32 BLE
```
Arduino IDE → Tools → Board → ESP32 Arduino → ESP32 Dev Module
```

Libraries included with ESP32 package:
- BLEDevice
- BLEServer
- BLEUtils
- BLE2902

### Arduino HC-05
```
Arduino IDE → Tools → Board → Arduino Uno
```

Libraries (built-in):
- SoftwareSerial

## 🚀 Upload Instructions

### ESP32

1. **Install ESP32 Board Support:**
   - File → Preferences
   - Additional Board Manager URLs: `https://dl.espressif.com/dl/package_esp32_index.json`
   - Tools → Board → Boards Manager → Install "esp32"

2. **Configure:**
   - Tools → Board → ESP32 Dev Module
   - Tools → Upload Speed → 115200
   - Tools → Flash Frequency → 80MHz

3. **Upload:**
   - Connect ESP32 via USB
   - Select correct COM port
   - Click Upload

4. **Monitor:**
   - Tools → Serial Monitor
   - Set baud to 115200
   - Press reset button on ESP32

### Arduino Uno + HC-05

1. **Configure:**
   - Tools → Board → Arduino Uno (or Nano)
   - Tools → Processor → ATmega328P
   - Select correct COM port

2. **Upload:**
   - Connect Arduino via USB
   - Click Upload

3. **Monitor:**
   - Tools → Serial Monitor
   - Set baud to 9600
   - Should see startup messages

4. **Pair HC-05:**
   - Mac → Bluetooth Settings
   - Look for "HC-05" or "FSM_BT"
   - PIN: 1234
   - Click Connect

## 🔍 Debug Output Examples

### Button Press (ESP32)

```
========== BUTTON 1 PRESSED ==========
[DEBUG] TX Bytes: 0x42 0x54 0x4E 0x31
[DEBUG] TX String: BTN1
→ BLE notification sent to Mac
→ Expected FSM action: START
======================================
```

### Receiving Command (ESP32)

```
========== RECEIVED FROM MAC ==========
[DEBUG] RX Bytes: 0x4C 0x45 0x44 0x5F 0x4F 0x4E
[DEBUG] RX String: LED_ON
→ Action: LED turned ON
=======================================
```

### Serial Monitor Output

```
╔════════════════════════════════════════╗
║   ESP32 BLE FSM Controller v1.0        ║
╚════════════════════════════════════════╝

Hardware Configuration:
  Button 1 (START): GPIO 4
  Button 2 (CUT):   GPIO 5
  LED:              GPIO 2

✓ BLE initialized successfully

BLE Configuration:
  Device Name:  FSM_Controller
  Service UUID: 0000ffe0-0000-1000-8000-00805f9b34fb
  Char UUID:    0000ffe1-0000-1000-8000-00805f9b34fb

Protocol:
  TX (to Mac):   BTN1 = Start, BTN2 = Cut
  RX (from Mac): LED_ON, LED_OFF, LED_BLINK, THRESHOLD

╔════════════════════════════════════════╗
║   Ready! Waiting for connection...    ║
╚════════════════════════════════════════╝

[DEBUG] ✓ BLE Device Connected!
```

## 🧪 Testing

### 1. Test Without Mac (Loopback)

Add to setup():
```cpp
// Test mode - send test messages
BTSerial.println("TEST");
```

### 2. Test Buttons

Press buttons and watch Serial Monitor for:
- Button press detection
- Exact bytes being sent
- BLE transmission confirmation

### 3. Test Receiving

From Mac bridge, send:
```
LED_ON
LED_OFF
LED_BLINK
```

Watch Serial Monitor for:
- Received bytes
- Parsed command
- LED action

## 📊 Protocol Reference

### ESP32 → Mac (BLE Notify)

| Button | Bytes | String | FSM Action |
|--------|-------|--------|------------|
| Button 1 | `42 54 4E 31` | `BTN1` | START |
| Button 2 | `42 54 4E 32` | `BTN2` | CUT_TO_RETURN |

### Mac → ESP32 (BLE Write)

| Command | Bytes | Action |
|---------|-------|--------|
| `LED_ON` | `4C 45 44 5F 4F 4E` | Turn on LED |
| `LED_OFF` | `4C 45 44 5F 4F 46 46` | Turn off LED |
| `LED_BLINK` | `4C 45 44 5F 42 4C 49 4E 4B` | Blink 3x |
| `THRESHOLD` | `54 48 52 45 53 48 4F 4C 44` | Pulse LED |

## 🛠️ Troubleshooting

### ESP32 won't upload
- Hold BOOT button while uploading
- Try different USB cable
- Check COM port selection

### HC-05 won't pair
- Check LED blinking (fast = not paired)
- Try PIN 0000 or 1234
- Power cycle HC-05

### No BLE device found
- Restart ESP32
- Check it's advertising (Serial Monitor)
- Move Mac closer

### Buttons not working
- Check pull-up resistors (INPUT_PULLUP)
- Test with multimeter
- Check debounce timing

### Serial Monitor garbled
- Check baud rate matches code
- ESP32: 115200
- Arduino: 9600

## 💡 Customization

### Change Button Pins
```cpp
#define BUTTON1_PIN 4  // Change to your pin
#define BUTTON2_PIN 5
```

### Add More Buttons
```cpp
#define BUTTON3_PIN 6

if (btn3 == LOW && btn3_last == HIGH) {
    pCharacteristic->setValue("BTN3");
    pCharacteristic->notify();
}
```

### Change BLE Name
```cpp
BLEDevice::init("MyCustomName");
```

### Disable Debug
```cpp
#define DEBUG_MODE false
```

## 📚 Next Steps

1. Upload sketch to your hardware
2. Monitor Serial output
3. Test buttons (see debug output)
4. Run Mac bridge script
5. Control FSM!

See `../BLE_PROTOCOL.md` for complete protocol details.
