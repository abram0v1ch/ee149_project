## Bluetooth Motion Control System

Complete Bluetooth-controlled FSM for forward-backward motion with computer vision and ultrasonic feedback.

## 📁 New Folder Structure

```
bluetooth/
├── core/                          # Core modules
│   ├── __init__.py
│   ├── fsm_signals.py            # FSMSignal and FSMState enums
│   ├── motion_fsm.py             # Motion control FSM
│   ├── bt_server.py              # BT server (VM)
│   ├── bt_client.py              # BT client (Mac)
│   └── test_bt_connection.py     # Connection test
│
├── hardware_examples/             # Hardware integration
│   ├── arduino_examples/         # Arduino sketches
│   ├── bt_hardware_bridge.py     # Serial/keyboard bridge
│   └── bt_ble_bridge.py          # BLE bridge
│
├── docs/                          # Documentation
│   ├── BT_INDEX.md
│   ├── QUICKSTART.md
│   ├── BT_SETUP_README.md
│   ├── BT_HARDWARE_GUIDE.md
│   └── HARDWARE_QUICKREF.md
│
├── motion_fsm_demo.py             # Main FSM demo with camera
├── motion_client.py               # Control client for Mac
└── README.md                      # This file
```

## 🎯 New FSM States & Signals

### States
```python
class FSMState(Enum):
    STP_FOR  = "STP_FOR"   # Stopped forward (ready)
    FOR      = "FOR"       # Moving forward (measuring)
    STP_BACK = "STP_BACK"  # Stopped backward (ready to return)
    BACK     = "BACK"      # Moving backward (returning)
```

### Signals
```python
class FSMSignal(Enum):
    START_FORWARD = "START_FORWARD"   # Start forward motion
    START_BACK    = "START_BACK"      # Start backward motion
    US_STOP_FOR   = "US_STOP_FOR"     # Ultrasonic stop forward
    US_STOP_BACK  = "US_STOP_BACK"    # Ultrasonic stop backward  
    CV_STOP       = "CV_STOP"         # Computer vision threshold
    RESET         = "RESET"           # Reset to initial state
    EMERGENCY_STOP = "EMERGENCY_STOP" # Emergency stop
```

## 🔄 State Machine

```
  ┌──────────┐  START_FORWARD   ┌──────────┐
  │ STP_FOR  │ ───────────────► │   FOR    │
  │ (Ready)  │                  │(Measure) │
  └──────────┘                  └──────────┘
       ▲                             │
       │                             │ US_STOP_FOR or
       │                             │ CV_STOP (≥28cm)
       │                             ▼
       │                        ┌──────────┐  START_BACK   ┌──────────┐
       │                        │STP_BACK  │ ────────────► │   BACK   │
       │                        │(Stopped) │               │(Return)  │
       │                        └──────────┘               └──────────┘
       │                                                         │
       │                             US_STOP_BACK               │
       └─────────────────────────────────────────────────────────┘
```

## 🚀 Quick Start

### 1. Run FSM on VM

```bash
cd /home/ee149/ee149_project/demos/bluetooth

# With BT control (default)
python3 motion_fsm_demo.py

# Without BT (manual test)
python3 motion_fsm_demo.py --no-bt

# Custom threshold
python3 motion_fsm_demo.py --threshold 30.0
```

### 2. Control from Mac

```bash
# Copy client to Mac
scp ee149@<VM_IP>:/home/ee149/ee149_project/demos/bluetooth/motion_client.py ~/
scp -r ee149@<VM_IP>:/home/ee149/ee149_project/demos/bluetooth/core ~/bluetooth_core

# Run client
cd ~
python3 motion_client.py
# Enter VM IP, then use commands:
> fwd       # Start forward
> back      # Start backward
> us_fwd    # Ultrasonic stop forward
> us_back   # Ultrasonic stop backward
```

## 📡 Signal Flow Examples

### Normal Cycle

```
Mac: START_FORWARD → VM: STP_FOR → FOR
VM: Measures... reaches 28cm
VM: CV_STOP → Mac: "Threshold reached!"
VM: FOR → STP_BACK
Mac: START_BACK → VM: STP_BACK → BACK
Mac: US_STOP_BACK → VM: BACK → STP_FOR
Ready for next cycle!
```

### Emergency Stop

```
Mac: START_FORWARD → VM: STP_FOR → FOR
Ultrasonic detects obstacle!
Mac: US_STOP_FOR → VM: FOR → STP_BACK
Mac: START_BACK → VM: Returns to start
```

## 🎮 Client Commands

| Command | Signal | Action |
|---------|--------|--------|
| `fwd` or `1` | START_FORWARD | Start forward motion |
| `back` or `2` | START_BACK | Start return motion |
| `us_fwd` | US_STOP_FOR | Emergency stop forward |
| `us_back` | US_STOP_BACK | Stop at start position |
| `reset` | RESET | Reset FSM |
| `estop` | EMERGENCY_STOP | Emergency stop all |

## 📖 Documentation

- **Core Modules**: See `core/` folder
- **Hardware Integration**: See `hardware_examples/`
- **Complete Guides**: See `docs/` folder

## 🔍 Testing

### Test Connection
```bash
cd core
python3 test_bt_connection.py
```

### Test FSM (No Camera)
```python
from core import MotionFSM, FSMSignal

fsm = MotionFSM(threshold_cm=28.0)
fsm.handle_signal(FSMSignal.START_FORWARD)
fsm.update_length(10.0)
fsm.check_threshold()  # False
fsm.update_length(28.5)
fsm.check_threshold()  # True, sends CV_STOP
```

## 💡 Key Features

✅ Enum-based signal system (type-safe)  
✅ Separate forward/backward states  
✅ Computer vision threshold detection  
✅ Ultrasonic fallback stops  
✅ Clean folder organization  
✅ Color-coded console output  
✅ State diagram visualization  
✅ Cycle counting  

## 🔧 Development

### Add New Signal

1. Add to `core/fsm_signals.py`:
```python
class FSMSignal(Enum):
    MY_SIGNAL = "MY_SIGNAL"
```

2. Handle in `core/motion_fsm.py`:
```python
if signal == FSMSignal.MY_SIGNAL:
    # Handle signal
    pass
```

3. Add to `motion_client.py` command map

### Add New State

1. Add to `core/fsm_signals.py`
2. Implement transitions in `core/motion_fsm.py`
3. Update state diagram
4. Add visualization color

---

**Need help?** Check `docs/BT_INDEX.md` for complete documentation!
