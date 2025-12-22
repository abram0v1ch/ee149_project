# Bluetooth Motion Control System

**Location:** `demos/bluetooth/`

## ✨ New Design (Reorganized!)

The Bluetooth control system has been redesigned with:
- **New FSM**: Forward/backward motion with CV and ultrasonic stops
- **Enum-based signals**: Type-safe FSMSignal and FSMState enums
- **Clean folder structure**: Organized by core, hardware, and docs
- **Better state machine**: STP_FOR → FOR → STP_BACK → BACK → repeat

## 📂 Structure

```
bluetooth/
├── core/                    # Core FSM and BT modules
├── hardware_examples/       # Arduino/ESP32/HC-05 examples
├── docs/                    # Complete documentation
├── motion_fsm_demo.py       # Main demo (VM)
├── motion_client.py         # Control client (Mac)
└── README.md                # Start here!
```

## 🚀 Quick Start

### On VM:
```bash
cd demos/bluetooth
python3 motion_fsm_demo.py
```

### On Mac:
```bash
python3 motion_client.py
# Commands: fwd, back, us_fwd, us_back
```

## 📖 Documentation

See `bluetooth/README.md` for complete information!

**States:** STP_FOR, FOR, STP_BACK, BACK  
**Signals:** START_FORWARD, START_BACK, US_STOP_FOR, US_STOP_BACK, CV_STOP
