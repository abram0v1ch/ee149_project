# How to Run the Complete System

## 🎯 System Overview

```
┌──────────────┐         ┌──────────────┐         ┌──────────────┐
│    ESP32     │   BLE   │     Mac      │   TCP   │      VM      │
│  (Buttons)   │ ◄─────► │   Bridge     │ ◄─────► │  FSM Server  │
│              │         │   Script     │         │              │
└──────────────┘         └──────────────┘         └──────────────┘
  Address:                ble_fsm_bridge.py      motion_fsm_demo.py
  377D2673-...            (Mac terminal)          (VM terminal)
```

---

## 📋 Prerequisites

### ✅ ESP32
- Code already uploaded
- BLE address: `377D2673-A9D4-4C59-E9CD-33C4434D2D7D`
- Powered on and advertising

### ✅ Mac
- Python 3 installed
- `bleak` library installed: `pip install bleak`

### ✅ VM
- Python 3 installed
- RealSense camera connected
- Network accessible from Mac

---

## 🚀 Step-by-Step Instructions

### STEP 1: Get VM IP Address

**On VM terminal:**
```bash
hostname -I
```

**Example output:**
```
192.168.1.100
```

**Write this down!** You'll need it for the Mac.

---

### STEP 2: Start FSM Server on VM

**On VM terminal:**
```bash
cd /home/ee149/ee149_project/demos/bluetooth
python3 motion_fsm_demo.py
```

**What you'll see:**
```
==================================================
MOTION CONTROL FSM DEMO
==================================================

[Setup] Starting BT server...
[BT Server] Started on 0.0.0.0:8888
[BT Server] Device ID: VM_FSM_002
[BT Server] Waiting for client connection...

[Setup] Starting camera...
[Setup] ✓ Camera started

READY!
==================================================

Waiting for BT client to send START_FORWARD signal...
```

**✅ VM is now:**
- Running camera
- FSM ready
- BT server listening on port 8888
- Waiting for Mac to connect

**Keep this terminal open!**

---

### STEP 3: Copy Bridge Script to Mac

**On Mac terminal:**
```bash
# Replace 192.168.1.100 with YOUR VM IP from Step 1
scp ee149@192.168.1.100:/home/ee149/ee149_project/demos/bluetooth/hardware_examples/ble_fsm_bridge.py ~/

# Copy core modules (needed for FSMSignal enums)
scp -r ee149@192.168.1.100:/home/ee149/ee149_project/demos/bluetooth/core ~/bluetooth_core
```

**What you'll see:**
```
ble_fsm_bridge.py                   100%  XXKB  ...
core/                               100%  XXKB  ...
```

---

### STEP 4: Configure ESP32 Address (One-Time Setup)

**On Mac:**
```bash
# Edit the bridge script
nano ~/ble_fsm_bridge.py
```

**Find line 16 and make sure it says:**
```python
ESP32_ADDRESS = "377D2673-A9D4-4C59-E9CD-33C4434D2D7D"
```

**If it's different, change it to your ESP32 address.**

**Save and exit:**
- Press `Ctrl+X`
- Press `Y` to confirm
- Press `Enter`

**OR use sed (faster):**
```bash
# This line is already correct, but if you need to change it:
sed -i '' 's/ESP32_ADDRESS = ".*"/ESP32_ADDRESS = "377D2673-A9D4-4C59-E9CD-33C4434D2D7D"/' ~/ble_fsm_bridge.py
```

---

### STEP 5: Run Bridge on Mac

**On Mac terminal (new terminal window):**
```bash
cd ~
python3 ble_fsm_bridge.py
```

**You'll be prompted:**
```
==================================================
BLE-FSM BRIDGE
==================================================

Connects ESP32 (BLE) ↔ Mac ↔ VM FSM (TCP)

[Setup] VM Configuration
Enter VM IP address: 
```

**Type your VM IP** (from Step 1, e.g., `192.168.1.100`) and press Enter.

**Next prompt:**
```
Scan for ESP32? (y/n): 
```

**Type `n`** (since you already know the address).

**What you'll see:**
```
[Setup] Using ESP32 address: 377D2673-A9D4-4C59-E9CD-33C4434D2D7D
[Setup] VM address: 192.168.1.100:8888

[Bridge] Connecting to VM at 192.168.1.100:8888...
[BT Client] Connected to server
[BT Client] Device verified! Connection established.
[Bridge] ✓ Connected to VM FSM

[Setup] ✓ Connected to VM FSM
[Setup] Now connecting to ESP32 via BLE...

[Bridge] Connecting to ESP32 at 377D2673-A9D4-4C59-E9CD-33C4434D2D7D ...
[Bridge] ✓ Connected to ESP32 via BLE
[Bridge] ✓ BLE notifications enabled

============================================================
BRIDGE ACTIVE
============================================================
ESP32 ←BLE→ Mac ←TCP→ VM FSM
============================================================

Press Ctrl+C to quit
```

**✅ Mac bridge is now:**
- Connected to ESP32 via BLE
- Connected to VM via TCP
- Ready to relay messages

**Keep this terminal open!**

---

### STEP 6: Test the System

**Press Button 1 on ESP32**

**What happens:**

1. **ESP32** sends `"BTN1"` via BLE

2. **Mac bridge** receives it:
   ```
   [Bridge] BLE RX ← ESP32: BTN1
   [Bridge] Mapped to: START_FORWARD
   [Bridge] >>>> Sending to VM: START_FORWARD
   ```

3. **VM** receives signal:
   ```
   [BT Server] Received signal: START_FORWARD
   [FSM] Received signal: START_FORWARD
   [FSM] Current state: STP_FOR
   [FSM] → Starting forward motion and measurement
   [FSM] New state: FOR
   ```

4. **VM camera** starts measuring object length

5. **When object reaches 28cm:**
   ```
   [FSM] 🎯 THRESHOLD REACHED: 28.50 cm >= 28.00 cm
   [FSM] Sending signal: CV_STOP
   [BT Server] Sent signal: CV_STOP
   ```

6. **Mac bridge** receives CV_STOP:
   ```
   [Bridge] <<<< VM Signal: CV_STOP
   [Bridge] 🔴 THRESHOLD REACHED!
   [Bridge] Sending to ESP32: LED_ON
   [Bridge] BLE TX → ESP32: LED_ON
   ```

7. **ESP32** receives `LED_ON` and **LED lights up!** 🔴

---

## 🎮 Complete Control Flow

### Forward Motion Cycle

```
1. Press Button 1 on ESP32
   → ESP32: "BTN1" (BLE)
   → Mac: START_FORWARD (TCP)
   → VM: STP_FOR → FOR
   → Camera measures object

2. Object extends to 28cm
   → VM: CV_STOP (TCP)
   → Mac: "LED_ON" (BLE)
   → ESP32: LED turns ON 🔴
   → VM: FOR → STP_BACK

3. Press Button 2 on ESP32
   → ESP32: "BTN2" (BLE)
   → Mac: START_BACK (TCP)
   → VM: STP_BACK → BACK
   → Object returns to start

4. When back at start:
   → (You send US_STOP_BACK via Mac client, or wait for ultrasonic)
   → VM: BACK → STP_FOR
   → Ready for next cycle!
```

---

## 🔍 Troubleshooting

### Mac can't connect to VM

**Check:**
```bash
# On Mac - test connectivity
ping 192.168.1.100

# Test if port is open
nc -zv 192.168.1.100 8888
```

**Fix:**
```bash
# On VM - allow firewall
sudo ufw allow 8888/tcp
```

### Mac can't connect to ESP32

**Check ESP32:**
- Is it powered on?
- Is it advertising? (Check Serial Monitor)
- Is the address correct?

**Scan for ESP32:**
```bash
# On Mac
python3 -c "
import asyncio
from bleak import BleakScanner

async def scan():
    devices = await BleakScanner.discover(timeout=10.0)
    for d in devices:
        if 'FSM' in (d.name or ''):
            print(f'{d.name}: {d.address}')

asyncio.run(scan())
"
```

### No response when pressing buttons

**Check all three terminals:**

1. **ESP32 Serial Monitor** (Arduino IDE):
   - Should show: `[TX] Message: BTN1`

2. **Mac bridge terminal**:
   - Should show: `[Bridge] BLE RX ← ESP32: BTN1`

3. **VM terminal**:
   - Should show: `[FSM] Received signal: START_FORWARD`

**If one is missing, that's where the problem is!**

### LED doesn't light up

**Check:**
1. ESP32 Serial Monitor - should show `[RX] Command: LED_ON`
2. Mac bridge - should show `[Bridge] BLE TX → ESP32: LED_ON`
3. VM - should show `[FSM] Sending signal: CV_STOP`

---

## 📊 Terminal Summary

**You need 3 terminals running:**

| Terminal | Location | Command | What it does |
|----------|----------|---------|--------------|
| **Terminal 1** | VM | `python3 motion_fsm_demo.py` | FSM server + camera |
| **Terminal 2** | Mac | `python3 ble_fsm_bridge.py` | BLE ↔ TCP bridge |
| **Terminal 3** | Mac (optional) | Arduino Serial Monitor | See ESP32 debug |

---

## 🎯 Quick Reference

### Start Everything

**VM:**
```bash
cd /home/ee149/ee149_project/demos/bluetooth
python3 motion_fsm_demo.py
```

**Mac:**
```bash
python3 ~/ble_fsm_bridge.py
# Enter VM IP: 192.168.1.100
# Scan? n
```

### Stop Everything

- Press `Ctrl+C` in each terminal
- VM will stop camera and BT server
- Mac will disconnect from ESP32 and VM

### Restart

1. Start VM first (wait for "READY!")
2. Then start Mac bridge
3. Press buttons on ESP32

---

## ✅ Checklist

Before starting:
- [ ] ESP32 code uploaded and running
- [ ] ESP32 address confirmed: `377D2673-A9D4-4C59-E9CD-33C4434D2D7D`
- [ ] VM IP address known
- [ ] Mac has `bleak` installed: `pip install bleak`
- [ ] Bridge script copied to Mac
- [ ] ESP32 address configured in bridge script

To run:
- [ ] VM: `python3 motion_fsm_demo.py` (Terminal 1)
- [ ] Mac: `python3 ble_fsm_bridge.py` (Terminal 2)
- [ ] Press Button 1 on ESP32
- [ ] Watch VM measure object
- [ ] LED lights when threshold reached!

---

**That's it!** The system is now running. Press buttons on ESP32 to control the FSM! 🎉
