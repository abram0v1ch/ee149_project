# Bluetooth Integration - Complete Index

Complete Bluetooth communication system for FSM control with hardware device support.

## 📂 File Structure

```
demos/
├── Core Communication
│   ├── bt_server.py              - BT server for VM (TCP-based)
│   ├── bt_client.py              - BT client for Mac (TCP-based)
│   └── fsm_bt_integrated.py      - FSM with BT integration
│
├── Hardware Integration
│   ├── bt_hardware_bridge.py     - Bridge for BT serial & keyboard devices
│   ├── bt_ble_bridge.py          - Bridge for BLE devices
│   └── test_bt_connection.py     - Connection testing tool
│
├── Documentation
│   ├── BT_INDEX.md               - This file (overview)
│   ├── QUICKSTART.md             - 5-minute software setup
│   ├── BT_SETUP_README.md        - Complete software documentation
│   ├── BT_HARDWARE_GUIDE.md      - Hardware integration guide
│   └── HARDWARE_QUICKREF.md      - Hardware quick reference
│
└── Original
    └── fsm_length_demo.py        - Original FSM (no BT)
```

---

## 🎯 Use Cases & Which Files to Use

### 1. Software-Only Control (No Hardware)
**Goal:** Control VM FSM from Mac terminal

**Files Needed:**
- VM: `fsm_bt_integrated.py`
- Mac: `bt_client.py`

**Start Here:** `QUICKSTART.md`

---

### 2. Hardware Button Control - Serial BT (HC-05/HC-06)
**Goal:** Physical buttons connected to HC-05 → Mac → VM FSM

**Files Needed:**
- VM: `fsm_bt_integrated.py`
- Mac: `bt_hardware_bridge.py` + `bt_client.py`
- Arduino: Code from `BT_HARDWARE_GUIDE.md`

**Start Here:** `HARDWARE_QUICKREF.md` → HC-05 Quick Start

---

### 3. Hardware Button Control - BLE (ESP32/HM-10)
**Goal:** BLE buttons → Mac → VM FSM

**Files Needed:**
- VM: `fsm_bt_integrated.py`
- Mac: `bt_ble_bridge.py` + `bt_client.py`
- Hardware: BLE firmware

**Start Here:** `BT_HARDWARE_GUIDE.md` → Option 2

---

### 4. Testing Connection
**Goal:** Verify VM ↔ Mac communication works

**Files Needed:**
- VM: `test_bt_connection.py`
- Mac: `bt_client.py`

**Start Here:** Just run both scripts!

---

## 🔄 Communication Flow

### Software Control
```
Mac Terminal (bt_client.py)
        │ TCP/IP
        ▼
VM FSM Server (fsm_bt_integrated.py)
        │
        ▼
Camera + FSM Logic
```

### Hardware Control
```
Physical Button
        │ BT Serial/BLE
        ▼
Mac Bridge (bt_hardware_bridge.py)
        │ Uses bt_client.py
        ▼
VM FSM Server (fsm_bt_integrated.py)
        │
        ▼
Camera + FSM Logic
        │
        ▼ (threshold reached)
Mac Bridge
        │ BT Serial/BLE
        ▼
LED/Buzzer on Hardware
```

---

## 📡 Signal Reference

### Mac → VM (Control Signals)
| Signal | Description | When to Use |
|--------|-------------|-------------|
| `START` | Start FSM measurement | Begin cycle |
| `CUT_TO_RETURN` | Transition CUT→RETURN | After threshold |
| `PAUSE` | (Custom) Pause FSM | As needed |
| `RESET` | (Custom) Reset FSM | Error recovery |

### VM → Mac (Status Signals)
| Signal | Description | Hardware Response |
|--------|-------------|-------------------|
| `THRESHOLD_REACHED` | 28cm threshold hit | Turn on LED |
| `CALIBRATING` | FSM calibrating | Blink yellow |
| `MEASURING` | FSM measuring | Solid green |
| `RETURNING` | FSM returning | Blink orange |

---

## 🚀 Quick Start Paths

### Path A: Test Software First (5 minutes)
```bash
# VM
cd /home/ee149/ee149_project/demos
python3 test_bt_connection.py

# Mac (new terminal)
scp ee149@<VM_IP>:/home/ee149/ee149_project/demos/bt_client.py ~/
python3 bt_client.py
# Enter VM IP, then type commands
```

### Path B: Full FSM Software Control (10 minutes)
```bash
# VM
python3 fsm_bt_integrated.py
# Choose 'y' for BT

# Mac
python3 bt_client.py
# Enter VM IP
> start    # Start FSM
> cut      # Transition state
```

### Path C: Add Hardware Buttons (30 minutes)
```bash
# 1. Upload Arduino code (BT_HARDWARE_GUIDE.md)
# 2. Pair HC-05 with Mac
# 3. Find serial port: ls /dev/tty.*HC*
# 4. Start VM FSM
# 5. Run: python3 bt_hardware_bridge.py
# 6. Press physical buttons!
```

---

## 🎓 Learning Progression

1. **Level 1:** Software control
   - Use `bt_client.py` manually
   - Understand signal flow
   - **File:** `QUICKSTART.md`

2. **Level 2:** Test hardware
   - Pair BT device with Mac
   - Test serial communication
   - **File:** `HARDWARE_QUICKREF.md`

3. **Level 3:** Integrate hardware
   - Upload Arduino code
   - Run hardware bridge
   - **File:** `BT_HARDWARE_GUIDE.md`

4. **Level 4:** Customize
   - Add new signals
   - Modify FSM behavior
   - Add LED patterns

---

## 📋 Python Dependencies

### VM (Already installed)
- `pyrealsense2`
- `opencv-python`
- `numpy`

### Mac
```bash
# For all setups
pip install pyserial    # For HC-05/HC-06

# For BLE only
pip install bleak       # For ESP32/HM-10/BLE devices
```

---

## 🔧 Hardware Requirements

### Minimum (Software Only)
- VM with network access
- Mac with Python 3

### With Serial BT
- HC-05 or HC-06 module ($5-10)
- Arduino Uno or compatible ($10-20)
- 2 buttons, 1 LED, wires
- **Total: ~$20**

### With BLE
- ESP32 board ($5-10)
- 2 buttons, 1 LED, wires
- **Total: ~$10**

### With Pre-made BLE Button
- Flic button ($20-30)
- No soldering needed
- **Total: $20-30**

---

## 🎨 Customization Examples

### Add New Signal

**1. In Arduino:**
```cpp
if (button3_pressed) {
  BTSerial.println("BTN3");  // New button
}
```

**2. In bridge (`bt_hardware_bridge.py`):**
```python
def _parse_serial_command(self, cmd: str):
    mapping = {
        # ... existing ...
        'BTN3': 'EMERGENCY_STOP',
    }
```

**3. In FSM (`fsm_bt_integrated.py`):**
```python
def handle_bt_signal(self, signal: str):
    if signal == "EMERGENCY_STOP":
        self.state = FSMState.IDLE
        print("EMERGENCY STOP!")
```

### Add LED Feedback Pattern

**In bridge:**
```python
def _handle_vm_signal(self, signal: str):
    if signal == "MEASURING":
        self.send_to_serial("LED_PULSE")
```

**In Arduino:**
```cpp
if (cmd == "LED_PULSE") {
  // Breathing LED effect
  for (int i = 0; i < 256; i++) {
    analogWrite(LED_PIN, i);
    delay(5);
  }
}
```

---

## 🐛 Troubleshooting Guide

### Issue: Can't connect Mac to VM
→ **Solution:** See `BT_SETUP_README.md` → Troubleshooting → Connection Issues

### Issue: BT device not found
→ **Solution:** See `HARDWARE_QUICKREF.md` → Troubleshooting Checklist

### Issue: FSM not responding to signals
→ **Solution:** Check BT enabled in FSM (`fsm_bt_integrated.py` → choose 'y')

### Issue: Hardware bridge crashes
→ **Solution:** Check serial port permissions and baudrate

---

## 📚 Complete Documentation Map

```
Start Here
    │
    ├─ Just want to test? → QUICKSTART.md
    │
    ├─ Have BT hardware? → HARDWARE_QUICKREF.md
    │       │
    │       └─ Need details? → BT_HARDWARE_GUIDE.md
    │
    ├─ Software setup help? → BT_SETUP_README.md
    │
    └─ Overview? → You're reading it! (BT_INDEX.md)
```

---

## 🎯 Recommended Order

### For Complete Beginners
1. Read `QUICKSTART.md`
2. Test software control
3. Read `HARDWARE_QUICKREF.md`
4. Order HC-05 + Arduino
5. Follow `BT_HARDWARE_GUIDE.md`

### For Experienced Users
1. Skim `BT_INDEX.md` (this file)
2. Copy files to Mac
3. Run `test_bt_connection.py`
4. Connect hardware
5. Customize as needed

---

## 💡 Pro Tips

1. **Always test software first** - Make sure VM ↔ Mac works before adding hardware
2. **Use keyboard bridge for prototyping** - No hardware needed
3. **HC-05 is easiest** - Most reliable for first project
4. **ESP32 is most powerful** - Can do BLE, WiFi, more sensors
5. **Add debouncing** - 200-500ms delay after button press
6. **Serial Monitor is your friend** - Debug Arduino with Serial.print()

---

## 🔐 Security Notes

- Current implementation uses device hash verification
- For production: Add SSL/TLS, authentication tokens
- Don't expose BT server to internet
- Use firewall rules to limit VM access

---

## 🎓 Next Steps

After getting basic setup working:

1. **Add more buttons** - Stop, pause, reset
2. **Add sensors** - Distance sensor, temperature
3. **Add outputs** - Buzzer, servo, display
4. **Make portable** - Battery + enclosure
5. **Add LCD** - Show FSM state on hardware
6. **Web interface** - Control via web browser too

---

## 📞 Support

**Files to check:**
1. Console output (error messages)
2. `test_bt_connection.py` output
3. Arduino Serial Monitor
4. Mac Bluetooth settings

**Common issues → solutions:**
- See `BT_SETUP_README.md` → Troubleshooting
- See `BT_HARDWARE_GUIDE.md` → Troubleshooting

---

## 📄 License & Attribution

Part of the EE149 project.
Feel free to modify and extend for your needs!

---

**Ready to start?** Pick your path above and dive in! 🚀
