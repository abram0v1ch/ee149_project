# Quick Start Guide

## 🎯 What Runs Where

```
┌─────────────────────────────────────────────────────────────────┐
│                           VM (Linux)                            │
│                                                                 │
│  Runs: motion_fsm_demo.py                                       │
│  Does: Camera + FSM + BT Server                                 │
│  Listens on: Port 8888                                          │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
                              ▲ │
                              │ │ TCP/IP Network
                              │ ▼
┌─────────────────────────────────────────────────────────────────┐
│                          Mac                                    │
│                                                                 │
│  Runs: motion_client.py                                         │
│  Does: Send control signals to VM                               │
│  Connects to: VM_IP:8888                                        │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
                              ▲ │
                              │ │ Bluetooth
                              │ ▼
┌─────────────────────────────────────────────────────────────────┐
│                  BT Hardware (Optional)                         │
│                                                                 │
│  ESP32/Arduino with buttons                                     │
│  Sends: BTN1 → Mac translates → START_FORWARD → VM             │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

---

## 📋 Step-by-Step Setup

### STEP 1: Get VM IP Address

On your VM:
```bash
hostname -I
# Example output: 192.168.1.100
```
**Note this IP address!**

---

### STEP 2: Run FSM on VM

```bash
cd /home/ee149/ee149_project/demos/bluetooth

# Start with default threshold (28.0 cm)
python3 motion_fsm_demo.py

# OR with custom threshold
python3 motion_fsm_demo.py --threshold 30.0

# OR without BT (for testing with camera only)
python3 motion_fsm_demo.py --no-bt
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

**The VM is now:**
- ✅ Running camera
- ✅ Waiting for BT client connection
- ✅ Ready to receive START_FORWARD signal

---

### STEP 3: Copy Client to Mac

On your Mac:
```bash
# Copy the control client
scp ee149@192.168.1.100:/home/ee149/ee149_project/demos/bluetooth/motion_client.py ~/

# Copy core modules (needed for enums)
scp -r ee149@192.168.1.100:/home/ee149/ee149_project/demos/bluetooth/core ~/bluetooth_core
```

---

### STEP 4: Run Client on Mac

```bash
cd ~
python3 motion_client.py
```

**You'll be prompted:**
```
==================================================
MOTION CONTROL CLIENT
==================================================

Enter VM IP address: 
```

**Type your VM IP** (e.g., `192.168.1.100`) and press Enter.

**What you'll see:**
```
[Client] Connecting to 192.168.1.100:8888...
[BT Client] Connected to server
[BT Client] Device verified! Connection established.
[Client] ✓ Connected!

============================================================
MOTION CONTROL COMMANDS
============================================================
  'fwd' or '1'    - START_FORWARD
  'back' or '2'   - START_BACK
  'us_fwd'        - US_STOP_FOR (ultrasonic stop forward)
  'us_back'       - US_STOP_BACK (ultrasonic stop backward)
  'reset'         - RESET
  'estop'         - EMERGENCY_STOP
  'status'        - Show connection status
  'help'          - Show this help
  'quit'          - Disconnect and exit
============================================================

Control> 
```

---

## 🎮 Control the FSM

### Basic Cycle

1. **Start forward motion:**
   ```
   Control> fwd
   ```
   - VM starts measuring object length
   - Camera measures in real-time

2. **Object extends to threshold (28cm):**
   - VM automatically sends `CV_STOP` to Mac
   - Mac displays: `>>> RECEIVED FROM VM: CV_STOP`
   - FSM transitions: `FOR → STP_BACK`

3. **Start return motion:**
   ```
   Control> back
   ```
   - Object moves backward

4. **Object returns to start:**
   ```
   Control> us_back
   ```
   - FSM transitions: `BACK → STP_FOR`
   - Ready for next cycle!

### Emergency Stop

```
Control> us_fwd
```
- Stops forward motion immediately
- Transitions: `FOR → STP_BACK`

---

## ⚙️ Configuration Options

### Change Threshold

**Option 1: Command Line (VM)**
```bash
python3 motion_fsm_demo.py --threshold 30.0
```

**Option 2: Edit Code (VM)**
Edit `motion_fsm_demo.py`:
```python
# Line ~15
parser.add_argument('--threshold', type=float, default=28.0, help='Length threshold in cm')
#                                           Change ^^^^ this value
```

**Option 3: In FSM Initialization (VM)**
Edit `motion_fsm_demo.py`:
```python
# Around line ~120
demo = MotionFSMDemo(
    threshold_cm=30.0,  # Change this
    bt_server=bt_server
)
```

### Change HSV Color Detection (VM)

Edit `motion_fsm_demo.py`:
```python
# Around line ~40
def __init__(self,
             lower_object_hsv=(10, 50, 50),    # Change for different colors
             upper_object_hsv=(30, 255, 255),  # Change for different colors
```

**Common colors:**
- Orange: `(10, 50, 50)` to `(30, 255, 255)`
- Blue: `(100, 50, 50)` to `(130, 255, 255)`
- Green: `(40, 50, 50)` to `(80, 255, 255)`
- Red: `(0, 50, 50)` to `(10, 255, 255)` or `(170, 50, 50)` to `(180, 255, 255)`

### Change BT Port

**On VM** in `motion_fsm_demo.py`:
```python
# Around line ~525
bt_server = BTServer(host='0.0.0.0', port=8888, device_id="VM_FSM_002")
#                                         Change ^^^^ this
```

**On Mac** in `motion_client.py`:
```python
# Around line ~70
if not client.connect(host, port=8888):
#                              Change ^^^^ this
```

---

## 🔌 BT Hardware Device (Optional)

### If Using ESP32/Arduino Buttons

**Mac needs to run a bridge script instead:**

1. **Copy bridge script:**
   ```bash
   scp ee149@VM_IP:/home/ee149/ee149_project/demos/bluetooth/hardware_examples/bt_hardware_bridge.py ~/
   ```

2. **Run bridge instead of client:**
   ```bash
   python3 bt_hardware_bridge.py
   ```

3. **Select device type:**
   - Option 1: BT Serial Module (HC-05/HC-06)
   - Option 2: BT Keyboard
   - Option 3: Manual keyboard input

4. **For Serial BT (HC-05):**
   - Pair HC-05 with Mac first (System Preferences → Bluetooth)
   - Find serial port: `ls /dev/tty.*HC*`
   - Enter port when prompted: `/dev/tty.HC-05-DevB`

5. **For BLE (ESP32):**
   ```bash
   scp ee149@VM_IP:/home/ee149/ee149_project/demos/bluetooth/hardware_examples/bt_ble_bridge.py ~/
   python3 bt_ble_bridge.py
   ```

### What BT Device Mac Listens To

**The bridge script will:**
1. Scan for BLE devices (if using BLE)
2. Show you a list
3. You select which one to connect to

**Example:**
```
[BLE Bridge] Scanning for BLE devices (5s)...

[BLE Bridge] Found 3 devices:
  1. FSM_Controller (12:34:56:78:9A:BC)
  2. iPhone (AA:BB:CC:DD:EE:FF)
  3. Unknown (11:22:33:44:55:66)

Select device (1-3): 1    ← You choose here
```

**For Serial BT (HC-05):**
```
Available Serial Ports:
  1. /dev/tty.HC-05-DevB
  2. /dev/tty.Bluetooth-Incoming-Port

Select port (1-2): 1    ← You choose here
```

---

## 📊 Example Full Session

**Terminal 1 (VM):**
```bash
cd /home/ee149/ee149_project/demos/bluetooth
python3 motion_fsm_demo.py --threshold 25.0

# Output:
# [BT Server] Waiting for client connection...
# [Setup] ✓ Camera started
# READY!
```

**Terminal 2 (Mac):**
```bash
python3 motion_client.py

Enter VM IP address: 192.168.1.100

# Output:
# [Client] ✓ Connected!

Control> fwd
# [Client] Sending: START_FORWARD

# ... VM measures object ...

# Output when threshold reached:
# ============================================================
# >>> RECEIVED FROM VM: CV_STOP
#     Computer vision threshold reached!
#     FSM is now in STP_BACK state
#     Send 'back' to start return motion
# ============================================================

Control> back
# [Client] Sending: START_BACK

# ... Object returns to start ...

Control> us_back
# [Client] Sending: US_STOP_BACK

Control> fwd
# Ready for next cycle!
```

---

## 🔍 Troubleshooting

### Mac can't connect to VM

**Check:**
```bash
# On Mac - test connectivity
ping 192.168.1.100

# On Mac - test if port is open
nc -zv 192.168.1.100 8888
```

**Fix:**
```bash
# On VM - check firewall
sudo ufw allow 8888/tcp

# On VM - check if port in use
netstat -tuln | grep 8888
```

### VM not responding to signals

**Check VM terminal** for:
```
[BT Server] Received signal: START_FORWARD
[FSM] Received signal: START_FORWARD
[FSM] Current state: STP_FOR
[FSM] → Starting forward motion and measurement
[FSM] New state: FOR
```

If you don't see this, the signal isn't reaching the FSM.

### Camera not working

```bash
# Test camera separately
python3 /home/ee149/ee149_project/demos/fsm_length_demo.py
```

### Wrong object detected

**Adjust HSV values** in `motion_fsm_demo.py` or use:
```bash
# Run OpenCV trackbar tool to find HSV values
python3 -c "import cv2; print(cv2.__version__)"
```

---

## 💡 Quick Commands Reference

| What | Where | Command |
|------|-------|---------|
| Start FSM | VM | `python3 motion_fsm_demo.py` |
| Custom threshold | VM | `python3 motion_fsm_demo.py --threshold 30.0` |
| No BT mode | VM | `python3 motion_fsm_demo.py --no-bt` |
| Control FSM | Mac | `python3 motion_client.py` |
| Hardware bridge | Mac | `python3 bt_hardware_bridge.py` |
| BLE bridge | Mac | `python3 bt_ble_bridge.py` |

**Client Commands:**
- `fwd` / `1` - Start forward
- `back` / `2` - Start backward
- `us_fwd` - Ultrasonic stop forward
- `us_back` - Ultrasonic stop backward
- `reset` - Reset FSM
- `estop` - Emergency stop

---

## 📖 Need More Help?

- **Full README:** `bluetooth/README.md`
- **Hardware setup:** `bluetooth/hardware_examples/arduino_examples/README.md`
- **BLE protocol:** `bluetooth/BLE_PROTOCOL.md`
- **All docs:** `bluetooth/docs/`

**Still stuck?** Check the console output on both VM and Mac for error messages!
