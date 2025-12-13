# Hardware BT Quick Reference Card

## 🎛️ Choose Your Hardware

| Hardware | Connection | Script | Difficulty |
|----------|------------|--------|------------|
| **HC-05/HC-06** | Serial | `bt_hardware_bridge.py` | ⭐ Easy |
| **ESP32 BLE** | BLE | `bt_ble_bridge.py` | ⭐⭐ Medium |
| **BT Keyboard** | HID | `bt_hardware_bridge.py` | ⭐ Easy |
| **Flic Button** | BLE | `bt_ble_bridge.py` | ⭐⭐ Medium |

---

## 🚀 Quick Start (HC-05 - Easiest)

### 1. Pair HC-05
```
Mac → System Preferences → Bluetooth → HC-05 → Connect
PIN: 1234
```

### 2. Find Port
```bash
ls /dev/tty.*HC*
# Result: /dev/tty.HC-05-DevB
```

### 3. Run
```bash
python3 bt_hardware_bridge.py
# Enter VM IP
# Choose: 1 (Serial)
# Port: /dev/tty.HC-05-DevB
# Baud: 9600
```

### 4. Send Commands
Arduino sends:
- `BTN1` → START FSM
- `BTN2` → CUT_TO_RETURN

---

## 🔌 Wiring Diagrams

### HC-05 + Arduino

```
┌──────────────┐              ┌──────────────┐
│   Arduino    │              │    HC-05     │
│              │              │              │
│   Pin 10 ────┼─────────────▶│ TXD          │
│   Pin 11 ────┼──────────────│ RXD          │
│   5V ────────┼─────────────▶│ VCC          │
│   GND ───────┼─────────────▶│ GND          │
│              │              │              │
│   Pin 2 ─┬───┤              │              │
│         [BTN1]              │              │
│   Pin 3 ─┬───┤              │              │
│         [BTN2]              │              │
└──────────────┘              └──────────────┘
                                     │
                                     │ Bluetooth
                                     │
                              ┌──────▼──────┐
                              │     Mac     │
                              └─────────────┘
```

### ESP32 BLE + Buttons

```
┌────────────────────────┐
│        ESP32           │
│                        │
│  GPIO 4 ─┬─── [BTN1]  │         Bluetooth LE
│         GND            │         ◄──────────►  Mac
│  GPIO 5 ─┬─── [BTN2]  │
│         GND            │
│                        │
└────────────────────────┘
```

---

## 📡 System Flow

```
Physical Button Press
        │
        ▼
  BT Hardware (HC-05/ESP32)
        │ Serial/BLE
        ▼
   Mac Bridge Script
        │ TCP/IP
        ▼
    VM FSM Server
        │
        ▼
  Camera + State Machine
        │
        ▼
   (Threshold Reached)
        │
        ▼
    VM → Mac → LED
```

---

## 💻 Commands at a Glance

### From Mac Terminal
```bash
# Copy files from VM
scp ee149@192.168.1.100:/home/ee149/ee149_project/demos/bt_*.py ~/

# Install (if needed)
pip install pyserial bleak

# Run bridge
python3 bt_hardware_bridge.py
```

### From Arduino Serial Monitor
Test by typing:
```
BTN1    → Sends START to VM
BTN2    → Sends CUT to VM
```

### From VM
```bash
# Start FSM
python3 fsm_bt_integrated.py
# Choose: y (enable BT)
```

---

## 🎯 Button Mappings

| Physical | Serial/BLE | FSM Action |
|----------|------------|------------|
| Button 1 | `BTN1` / `1` | START |
| Button 2 | `BTN2` / `2` | CUT_TO_RETURN |
| Long Press 1 | `PAUSE` | (custom) |
| Long Press 2 | `RESET` | (custom) |

---

## 🔴 LED Feedback

Bridge sends back to hardware:

| Event | Command | Hardware Response |
|-------|---------|-------------------|
| Threshold | `LED_ON` | Light up red LED |
| Measuring | `LED_BLINK` | Blink green LED |
| Error | `LED_FAST_BLINK` | Fast red blink |

---

## 📝 Minimal Arduino Code

```cpp
// HC-05 Serial
#include <SoftwareSerial.h>
SoftwareSerial BT(10, 11);

void setup() {
  pinMode(2, INPUT_PULLUP);  // BTN1
  pinMode(3, INPUT_PULLUP);  // BTN2
  pinMode(13, OUTPUT);       // LED
  BT.begin(9600);
}

void loop() {
  if (!digitalRead(2)) {
    BT.println("BTN1");
    delay(500);
  }
  if (!digitalRead(3)) {
    BT.println("BTN2");
    delay(500);
  }
  if (BT.available()) {
    String cmd = BT.readStringUntil('\n');
    if (cmd == "LED_ON") digitalWrite(13, HIGH);
  }
}
```

---

## 🔧 Troubleshooting Checklist

- [ ] BT device paired with Mac?
- [ ] Serial port found? (`ls /dev/tty.*`)
- [ ] Bridge script running?
- [ ] VM FSM server started with BT enabled?
- [ ] Arduino code uploaded and running?
- [ ] Buttons wired with pull-ups?
- [ ] Correct baudrate (9600)?

---

## 📞 Device-Specific Notes

### HC-05/HC-06
- Default baud: 9600
- Default PIN: 1234
- Red LED blinks when not paired
- Appears as: `/dev/tty.HC-05-DevB`

### HM-10/HM-11 (BLE)
- Uses BLE bridge script
- Characteristic: `0000ffe1-...`
- No PIN needed
- Lower power

### ESP32
- Can do BLE or BLE-HID
- Programmable via Arduino IDE
- 3.3V logic (be careful!)

---

## 🎓 Learning Path

1. **Start**: Test with keyboard bridge (no hardware)
2. **Next**: Connect HC-05 + Arduino
3. **Advanced**: Build ESP32 BLE controller
4. **Expert**: Add custom signals and feedback

---

## 📚 Files Reference

| File | Purpose |
|------|---------|
| `bt_hardware_bridge.py` | Serial & Keyboard bridge |
| `bt_ble_bridge.py` | BLE device bridge |
| `BT_HARDWARE_GUIDE.md` | Full hardware guide |
| `QUICKSTART.md` | Software quick start |

---

**Need detailed instructions?** → See `BT_HARDWARE_GUIDE.md`

**Just want to test?** → Run `bt_hardware_bridge.py` and choose keyboard mode!
