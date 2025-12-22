# EE149 Project Documentation Index

Complete documentation for the RealSense D435 Depth Camera and Bluetooth Control System.

## 📚 Quick Navigation

### Getting Started
- [Main README](../README.md) - Project overview and setup
- [Quick Start Guide](QUICKSTART.md) - Get running in 5 minutes
- [System Architecture](ARCHITECTURE.md) - VM/Mac TCP bridge explained 🏗️
- [Known Issues & Limitations](KNOWN_ISSUES.md) - Critical hardware constraints ⚠️

### Camera Measurement System
- [Camera Measurement Guide](camera/CAMERA_GUIDE.md) - RealSense D435 usage
- [Performance Specifications](camera/PERFORMANCE_SPECS.md) - Actual vs advertised performance
- [FSM Demo Guide](camera/FSM_DEMO_GUIDE.md) - Length measurement with FSM

### System Design
- [Hardware Design](HARDWARE_DESIGN.md) - Linear motion system mechanical design 🏗️
  - 📸 [Hardware Photo](assets/mech.png) - Physical system
- [CV FSM Design](CV_FSM_DESIGN.md) - Computer Vision state machine design 🎯
  - 📸 [FSM Diagram](assets/cv_fsm.png) - State machine visualization
- [System Architecture](ARCHITECTURE.md) - VM/Mac TCP bridge explained
- 🎬 [Demo Video](assets/length_fsm_demo.mp4) - FSM-controlled measurement demonstration

### Bluetooth Control System
- [Bluetooth Overview](bluetooth/BT_INDEX.md) - Complete BT system documentation
- [BT Quick Start](bluetooth/QUICKSTART.md) - Setup and basic usage
- [BT Setup Guide](bluetooth/BT_SETUP_README.md) - Detailed setup instructions
- [Hardware Integration](bluetooth/BT_HARDWARE_GUIDE.md) - Arduino/ESP32 integration
- [Hardware Quick Reference](bluetooth/HARDWARE_QUICKREF.md) - Hardware pinouts and config
- [BLE Protocol](bluetooth/BLE_PROTOCOL.md) - Communication protocol details
- [Main Bluetooth Doc](BLUETOOTH.md) - System overview

## 📂 Project Structure

```
ee149_project/
├── src/                          # Source code
│   ├── bluetooth/                # Bluetooth control system
│   │   ├── core/                 # FSM and BT server/client
│   │   └── utils/                # BLE scanning utilities
│   └── camera/                   # RealSense camera tools
│       ├── measure_distance.py
│       ├── measure_object_length.py
│       ├── measure_object_thickness.py
│       ├── check_surface_uniformity.py
│       ├── detect_coil_chips.py
│       └── fsm_length_demo.py
├── hardware/                     # Hardware bridge scripts
│   ├── bt_hardware_bridge.py
│   ├── bt_ble_bridge.py
│   └── ble_fsm_bridge.py
├── examples/                     # Example code
│   └── arduino/                  # Arduino/ESP32 sketches
├── tests/                        # Test scripts
│   └── test_bt_connection.py
├── docs/                         # Documentation (you are here!)
│   ├── bluetooth/                # BT system docs
│   └── camera/                   # Camera system docs
└── assets/                       # Images and resources
```

## 🔧 Core Components

### 1. Camera Measurement Tools (`src/camera/`)
- **measure_distance.py** - Real-time depth viewer with interactive measurement
- **measure_object_length.py** - Object length measurement using color segmentation
- **measure_object_thickness.py** - Object thickness/height measurement
- **check_surface_uniformity.py** - Surface quality analysis
- **detect_coil_chips.py** - Defect detection for wooden coils
- **fsm_length_demo.py** - FSM-based automated length measurement

### 2. Bluetooth Control System (`src/bluetooth/`)

**Architecture Note:** Despite the "Bluetooth" naming, this system uses **TCP/IP networking** to bridge between:
- **VM (Linux)**: Runs camera and FSM (needs USB connection to RealSense)
- **Mac**: Remote control interface
- **Why:** RealSense camera on VM, control from separate Mac laptop
- **Protocol:** JSON messages over TCP port 8888
- **core/motion_fsm.py** - Finite State Machine for motion control
- **core/bt_server.py** - Bluetooth server (VM side)
- **core/bt_client.py** - Bluetooth client (Mac side)
- **core/fsm_signals.py** - Signal and state definitions
- **utils/ble_scanner.py** - BLE device scanner
- **utils/ble_nus_finder.py** - Nordic UART Service finder
- **utils/ble_uart_chat.py** - Interactive BLE chat interface
- **motion_fsm_demo.py** - Main demo with camera integration
- **motion_client.py** - Control client for Mac

### 3. Hardware Integration (`hardware/`)
- **bt_hardware_bridge.py** - Serial/keyboard bridge for hardware
- **bt_ble_bridge.py** - BLE bridge for ESP32
- **ble_fsm_bridge.py** - FSM-specific BLE bridge

### 4. Examples (`examples/arduino/`)
- **arduino_hc05_fsm_controller.ino** - Arduino + HC-05 Bluetooth
- **esp32_ble_fsm_controller.ino** - ESP32 BLE controller
- **esp32_nus_fsm.ino** - ESP32 Nordic UART Service

## 🎯 Common Tasks

### Run Camera Measurement
```bash
# Activate virtual environment
source rsenv/bin/activate

# Run any camera tool
python -m src.camera.measure_distance
python -m src.camera.measure_object_length
python -m src.camera.fsm_length_demo
```

### Run Bluetooth FSM Demo
```bash
# On VM (with camera)
python -m src.bluetooth.motion_fsm_demo

# On Mac (control client)
python -m src.bluetooth.motion_client
```

### Scan for BLE Devices
```bash
# General BLE scan
python -m src.bluetooth.utils.ble_scanner

# Find Nordic UART Service devices
python -m src.bluetooth.utils.ble_nus_finder

# Interactive chat
python -m src.bluetooth.utils.ble_uart_chat
```

### Test Bluetooth Connection
```bash
python -m tests.test_bt_connection
```

## 📖 API Documentation

### FSM States
```python
class FSMState(Enum):
    STP_FOR   # Stopped forward (ready)
    FOR       # Moving forward (measuring)
    STP_BACK  # Stopped backward (ready to return)
    BACK      # Moving backward (returning)
```

### FSM Signals
```python
class FSMSignal(Enum):
    START_FORWARD   # Start forward motion
    START_BACK      # Start backward motion
    US_STOP_FOR     # Ultrasonic stop forward
    US_STOP_BACK    # Ultrasonic stop backward
    CV_STOP         # Computer vision threshold
    RESET           # Reset to initial state
    EMERGENCY_STOP  # Emergency stop all
```

## 🔍 Troubleshooting

### Camera Issues
- **Camera not detected**: Check USB connection, try `lsusb | grep Intel`
- **Permission denied**: Add user to `plugdev` group
- **Display issues**: Ensure X11 forwarding or local display

### Bluetooth Issues
- **Connection failed**: Check firewall, ensure correct IP address
- **Device not found**: Verify BLE device is powered on and advertising
- **Import errors**: Ensure virtual environment is activated

## 📝 Contributing

When adding new features:
1. Add source code to appropriate `src/` directory
2. Update relevant documentation
3. Add examples if applicable
4. Update this index

## 📄 License

Apache 2.0 License - See LICENSE file in root directory.
Copyright(c) 2024 Intel Corporation. All Rights Reserved.

---

**Need Help?** Start with the [Main README](../README.md) or [Quick Start Guide](QUICKSTART.md)

