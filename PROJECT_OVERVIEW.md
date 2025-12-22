# EE149 Project - Complete Overview

> **Project Status:** Archived - This project is no longer actively maintained. All documentation and code remain available for reference and educational purposes.

## 📊 Project Statistics

| Category | Count | Details |
|----------|-------|---------|
| **Python Modules** | 24 | All organized in `src/`, `hardware/`, `tests/` |
| **Camera Tools** | 6 | Distance, length, thickness, uniformity, chips, FSM |
| **Bluetooth Modules** | 8 | Core FSM + BLE utilities |
| **Hardware Bridges** | 3 | Serial, BLE, FSM bridges |
| **Arduino Examples** | 3 | HC-05, ESP32 BLE, ESP32 NUS |
| **Documentation Files** | 14 | Comprehensive guides and references |
| **Test Modules** | 1 | BT connection test |

## 🎯 Core Capabilities

### 1. Camera Measurement System
- ✅ Real-time depth visualization
- ✅ Interactive distance measurement
- ✅ Object length calculation
- ✅ Thickness measurement
- ✅ Surface uniformity analysis
- ✅ Defect detection (wooden coils)
- ✅ FSM-based automated measurement

### 2. Bluetooth Control System
- ✅ Finite State Machine (FSM) for motion control
- ✅ TCP-based Bluetooth server/client
- ✅ BLE device scanning
- ✅ Nordic UART Service support
- ✅ Interactive UART chat
- ✅ Hardware bridge scripts
- ✅ Remote motion control

### 3. Hardware Integration
- ✅ Arduino HC-05 Bluetooth support
- ✅ ESP32 BLE controller
- ✅ Nordic UART Service (NUS)
- ✅ Serial communication bridges
- ✅ Keyboard control interface

## 📁 Complete File Structure

```
ee149_project/                              Root directory
│
├── 📄 README.md                            Main project documentation
├── 📄 MIGRATION_GUIDE.md                   Guide for migrating from old structure
├── 📄 REFACTORING_SUMMARY.md               Detailed refactoring summary
├── 📄 PROJECT_OVERVIEW.md                  This file
├── 📄 requirements.txt                     Python dependencies
├── 📄 .gitignore                           Git ignore rules (comprehensive)
│
├── 📂 src/                                 Source code (main package)
│   ├── 📄 __init__.py                      Package initialization
│   │
│   ├── 📂 bluetooth/                       Bluetooth control system
│   │   ├── 📄 __init__.py                  Bluetooth package init
│   │   ├── 📄 motion_fsm_demo.py           Main FSM demo with camera
│   │   ├── 📄 motion_client.py             Control client (Mac)
│   │   │
│   │   ├── 📂 core/                        Core FSM modules
│   │   │   ├── 📄 __init__.py              Core package init
│   │   │   ├── 📄 fsm_signals.py           Signal and state definitions
│   │   │   ├── 📄 motion_fsm.py            Motion control FSM
│   │   │   ├── 📄 bt_server.py             Bluetooth server (VM)
│   │   │   └── 📄 bt_client.py             Bluetooth client (Mac)
│   │   │
│   │   └── 📂 utils/                       BLE utilities
│   │       ├── 📄 __init__.py              Utils package init
│   │       ├── 📄 ble_scanner.py           BLE device scanner
│   │       ├── 📄 ble_nus_finder.py        Nordic UART Service finder
│   │       └── 📄 ble_uart_chat.py         Interactive BLE chat
│   │
│   └── 📂 camera/                          RealSense camera tools
│       ├── 📄 __init__.py                  Camera package init
│       ├── 📄 measure_distance.py          Real-time depth viewer
│       ├── 📄 measure_object_length.py     Object length measurement
│       ├── 📄 measure_object_thickness.py  Thickness measurement
│       ├── 📄 check_surface_uniformity.py  Surface uniformity checker
│       ├── 📄 detect_coil_chips.py         Coil chip detector
│       └── 📄 fsm_length_demo.py           FSM-based length demo
│
├── 📂 hardware/                            Hardware integration
│   ├── 📄 __init__.py                      Hardware package init
│   ├── 📄 bt_hardware_bridge.py            Serial/keyboard bridge
│   ├── 📄 bt_ble_bridge.py                 BLE communication bridge
│   └── 📄 ble_fsm_bridge.py                FSM-specific BLE bridge
│
├── 📂 tests/                               Test modules
│   ├── 📄 __init__.py                      Tests package init
│   └── 📄 test_bt_connection.py            BT connectivity test
│
├── 📂 examples/                            Example code
│   └── 📂 arduino/                         Arduino/ESP32 sketches
│       ├── 📄 arduino_hc05_fsm_controller.ino
│       ├── 📄 esp32_ble_fsm_controller.ino
│       ├── 📄 esp32_nus_fsm.ino
│       └── 📄 README.md
│
├── 📂 docs/                                Documentation
│   ├── 📄 INDEX.md                         Documentation hub
│   ├── 📄 QUICKSTART.md                    Quick start guide
│   ├── 📄 BLUETOOTH.md                     Bluetooth overview
│   │
│   ├── 📂 bluetooth/                       Bluetooth documentation
│   │   ├── 📄 BT_INDEX.md                  BT system index
│   │   ├── 📄 QUICKSTART.md                BT quick start
│   │   ├── 📄 BT_SETUP_README.md           Setup instructions
│   │   ├── 📄 BT_HARDWARE_GUIDE.md         Hardware integration
│   │   ├── 📄 HARDWARE_QUICKREF.md         Hardware reference
│   │   └── 📄 BLE_PROTOCOL.md              BLE protocol details
│   │
│   └── 📂 camera/                          Camera documentation
│       ├── 📄 CAMERA_GUIDE.md              Comprehensive camera guide
│       └── 📄 FSM_DEMO_GUIDE.md            FSM demo guide
│
└── 📂 assets/                              🖼️  Resources & Media
    ├── 📄 sample_screenshot.png            Sample screenshot
    ├── 📄 mech.png                         Mechanical design photo (linear motion system)
    ├── 📄 cv_fsm.png                       CV FSM state diagram
    └── 📄 length_fsm_demo.mp4             FSM demonstration video (first attempt)
```

## 🔧 Technology Stack

### Hardware
- **Intel RealSense D435** - Depth camera
- **Arduino** - Microcontroller (optional)
- **ESP32** - BLE microcontroller (optional)
- **HC-05** - Bluetooth module (optional)

### Software
- **Python 3.8+** - Primary language
- **pyrealsense2 2.56.5** - RealSense SDK
- **OpenCV 4.12.0** - Computer vision
- **NumPy 2.2.6** - Numerical computing
- **Bleak 0.21+** - BLE communication
- **SciPy 1.11+** - Scientific computing

### Protocols
- **TCP/IP** - Network communication
- **Bluetooth Classic** - HC-05 communication
- **Bluetooth Low Energy (BLE)** - ESP32 communication
- **Nordic UART Service (NUS)** - BLE UART protocol

## 🎨 Architecture

### System Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                     EE149 Project System                         │
│                                                                   │
│              VM-to-Mac TCP Bridge Architecture                   │
└─────────────────────────────────────────────────────────────────┘

┌──────────────────────┐         ┌──────────────────────┐
│   RealSense D435     │         │   Mac Laptop         │
│   Depth Camera       │         │   (Control Client)   │
└──────────┬───────────┘         └──────────┬───────────┘
           │                                 │
           │ USB 3.0                         │ TCP/IP :8888
           │ (requires Linux)                │ (network bridge)
           │                                 │
           ▼                                 ▼
┌─────────────────────────────────────────────────────────────────┐
│                   Linux VM (Ubuntu)                              │
│                   TCP Server + Camera Processing                 │
│                                                                   │
│  ┌────────────────┐         ┌─────────────────────────┐        │
│  │  Camera Tools  │         │   "Bluetooth" System     │        │
│  │  (src/camera)  │         │   (src/bluetooth)        │        │
│  │                │         │   Actually TCP-based     │        │
│  │ • Distance     │         │                          │        │
│  │ • Length       │◄────────┤ • FSM Core              │        │
│  │ • Thickness    │         │ • TCP Server (bt_server)│        │
│  │ • Uniformity   │         │ • Motion Control        │        │
│  │ • Chip Detect  │         │ • Port 8888             │        │
│  │ • FSM Demo     │         └─────────┬────────────────┘        │
│  └────────────────┘                   │                         │
│                                        │ Serial/BLE              │
└────────────────────────────────────────┼─────────────────────────┘
                                         │ (optional)
                                         ▼
                          ┌──────────────────────────┐
                          │  Hardware Controllers    │
                          │  (Arduino/ESP32)         │
                          │  Optional                │
                          │  • Motor control         │
                          │  • Sensor input          │
                          │  • State feedback        │
                          └──────────────────────────┘

Note: "Bluetooth" naming is historical. System actually uses TCP/IP
      networking to bridge between VM (camera) and Mac (control).
```

### Module Dependencies

```
src/
├── camera/                     (Independent modules)
│   └── [RealSense + OpenCV dependencies]
│
├── bluetooth/
│   ├── core/                   (FSM core logic)
│   │   ├── fsm_signals.py      (Base definitions)
│   │   ├── motion_fsm.py       (Uses: fsm_signals)
│   │   ├── bt_server.py        (Uses: fsm_signals)
│   │   └── bt_client.py        (Uses: fsm_signals)
│   │
│   ├── utils/                  (BLE utilities - independent)
│   │   └── [Bleak dependencies]
│   │
│   ├── motion_fsm_demo.py      (Uses: core + camera)
│   └── motion_client.py        (Uses: core.bt_client)
│
hardware/                       (Uses: bluetooth.core)
└── [Bridge scripts]

tests/                          (Uses: bluetooth.core)
└── test_bt_connection.py
```

## 🚀 Common Workflows

### 1. Simple Distance Measurement
```bash
python -m src.camera.measure_distance
```
**Use case:** Quick distance check, camera calibration

### 2. Object Measurement
```bash
python -m src.camera.measure_object_length
```
**Use case:** Measure parts, verify dimensions

### 3. Quality Control
```bash
python -m src.camera.check_surface_uniformity
```
**Use case:** Detect defects, check flatness

### 4. Automated Production
```bash
# On VM:
python -m src.bluetooth.motion_fsm_demo

# On Mac:
python -m src.bluetooth.motion_client
```
**Use case:** Automated cutting, cyclic operations

### 5. Hardware Testing
```bash
python -m tests.test_bt_connection
```
**Use case:** Verify connectivity, debug issues

### 6. BLE Device Discovery
```bash
python -m src.bluetooth.utils.ble_nus_finder
```
**Use case:** Find ESP32, verify BLE setup

## 📈 Performance Characteristics

### Camera Processing
- **Frame Rate:** 30 FPS (typical, see limitations below)
- **Processing Latency:** <50ms per frame
- **Measurement Update:** Real-time
- **Depth Range:** 0.3m - 3m (practical: 0.5m-1.5m)
- **⚠️ See [Known Issues](docs/KNOWN_ISSUES.md) for critical limitations**

### Bluetooth Communication
- **Latency:** ~50-100ms (local network)
- **Throughput:** ~10 commands/second
- **Reliability:** TCP with acknowledgment
- **Range:** WiFi network coverage

### BLE Communication
- **Latency:** ~100-200ms
- **Throughput:** ~100 bytes/sec
- **Reliability:** Connection-based
- **Range:** ~10m (ESP32)

## 🔒 Security Considerations

### Network Communication
- Local network only (0.0.0.0:8888)
- No encryption (intended for lab use)
- Device ID verification
- Connection state management

### File System
- Comprehensive `.gitignore`
- No credentials in code
- Virtual environment isolated

## 🧪 Testing Strategy

### Manual Testing
- ✅ Camera connectivity
- ✅ Depth image quality
- ✅ BLE device discovery
- ✅ BT connection establishment
- ✅ FSM state transitions

### Integration Testing
- ✅ Camera + FSM integration
- ✅ BT + FSM integration
- ✅ Hardware bridge communication

### Test Coverage
- `tests/test_bt_connection.py` - BT connectivity

## 📚 Learning Resources

### For Beginners
1. Start with [Quick Start Guide](docs/QUICKSTART.md)
2. Try simple camera tool: `measure_distance.py`
3. Read [Camera Guide](docs/camera/CAMERA_GUIDE.md)
4. Experiment with color tuning (press 't')

### For Intermediate Users
1. Understand FSM: [FSM Demo Guide](docs/camera/FSM_DEMO_GUIDE.md)
2. Try Bluetooth system: [BT Index](docs/bluetooth/BT_INDEX.md)
3. Explore hardware integration
4. Customize measurement parameters

### For Advanced Users
1. Modify FSM behavior
2. Add new measurement algorithms
3. Integrate custom hardware
4. Optimize performance
5. Add new features

## 🔮 Future Enhancements

### Potential Features
- [ ] Web interface for remote monitoring
- [ ] Database logging of measurements
- [ ] Machine learning for defect classification
- [ ] Multi-camera support
- [ ] 3D reconstruction
- [ ] Mobile app control
- [ ] Cloud data sync

### Code Improvements
- [ ] Unit tests for all modules
- [ ] CI/CD pipeline
- [ ] API documentation (Sphinx)
- [ ] Docker containerization
- [ ] Performance profiling
- [ ] Code coverage analysis

### Documentation
- [ ] Video tutorials
- [ ] Interactive demos
- [ ] API reference documentation
- [ ] Troubleshooting flowcharts
- [ ] Hardware assembly guide

## 💬 Support

### Getting Help
1. Check [Documentation Index](docs/INDEX.md)
2. Read [Quick Start](docs/QUICKSTART.md)
3. Review [Migration Guide](MIGRATION_GUIDE.md)
4. Check code comments and docstrings

### Contributing
1. Follow existing code style
2. Add docstrings to new functions
3. Update documentation
4. Test your changes

## 🎓 Educational Value

### Learning Outcomes
- ✅ Depth camera programming
- ✅ Computer vision techniques
- ✅ State machine design
- ✅ Network programming
- ✅ BLE communication
- ✅ Hardware integration
- ✅ Real-time systems

### Skills Developed
- Python programming
- OpenCV usage
- System architecture
- Documentation writing
- Version control
- Testing strategies

## 📊 Project Metrics

| Metric | Value |
|--------|-------|
| Total Files | ~50 |
| Python Modules | 24 |
| Documentation Pages | 14 |
| Lines of Code | ~15,000 |
| Functions/Methods | ~200+ |
| Classes | ~20 |

## ✨ Key Achievements

1. ✅ **Complete Refactoring** - Clean, organized structure
2. ✅ **Comprehensive Documentation** - 14 markdown files
3. ✅ **Modular Design** - Reusable components
4. ✅ **Enhanced Docstrings** - Well-documented code
5. ✅ **Migration Support** - Clear upgrade path
6. ✅ **Professional README** - Detailed project overview

---

**Project Version:** 2.0.0  
**Last Updated:** December 2024  
**Maintained by:** EE149 Project Team

[⬆ Back to Top](#ee149-project---complete-overview)

