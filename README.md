# EE149 Project - RealSense D435 & Bluetooth Control System

<div align="center">

![Python](https://img.shields.io/badge/Python-3.8%2B-blue)
![License](https://img.shields.io/badge/License-Apache%202.0-green)
![RealSense](https://img.shields.io/badge/Intel-RealSense%20D435-00C7FD)
![Status](https://img.shields.io/badge/Status-Archived-lightgrey)

**Advanced depth camera measurement and Bluetooth-controlled motion system**

[Quick Start](docs/QUICKSTART.md) • [Documentation](docs/INDEX.md) • [Examples](examples/) • [Hardware Guide](docs/bluetooth/BT_HARDWARE_GUIDE.md)

> **Note:** This project is archived and no longer actively maintained. The code and documentation remain available for reference and educational purposes.

</div>

---

## 📋 Overview

This project combines **Intel RealSense D435** depth camera measurement capabilities with a **Bluetooth/BLE controlled FSM** for automated motion control. Designed for precision measurement, quality control, and automated manufacturing workflows.

> **Project Status:** This project is **archived** and no longer actively maintained. All code, documentation, and resources remain available for reference, educational purposes, and as a foundation for similar projects.

### Key Features

✅ **Real-time Depth Measurement** - Interactive distance measurement with click-to-measure  
✅ **Object Length & Thickness** - Automated measurement using color segmentation  
✅ **Surface Quality Analysis** - Defect detection and uniformity checking  
✅ **Coil Chip Detection** - Automated quality control for wooden coils  
✅ **FSM Motion Control** - State-based automation with Bluetooth control  
✅ **BLE Communication** - Nordic UART Service support for ESP32/Arduino  
✅ **Hardware Integration** - Arduino and ESP32 examples included  
✅ **Modular Architecture** - Clean separation of concerns, reusable components

---

## 🚀 Quick Start

### Installation

```bash
# Clone repository
cd ee149_project

# Create virtual environment
python3 -m venv rsenv
source rsenv/bin/activate  # Windows: rsenv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### Run Your First Demo

```bash
# Real-time depth viewer
python -m src.camera.measure_distance

# Measure object length
python -m src.camera.measure_object_length

# FSM-based automated measurement
python -m src.camera.fsm_length_demo
```

📖 **Full guide:** [Quick Start Documentation](docs/QUICKSTART.md)

---

## 📂 Project Structure

```
ee149_project/
├── src/                          # Source code
│   ├── bluetooth/                # Bluetooth/BLE control system
│   │   ├── core/                 # FSM, BT server/client, signal definitions
│   │   ├── utils/                # BLE scanner, NUS finder, UART chat
│   │   ├── motion_fsm_demo.py    # Main FSM demo with camera
│   │   └── motion_client.py      # Control client for Mac
│   └── camera/                   # RealSense D435 measurement tools
│       ├── measure_distance.py         # Interactive depth viewer
│       ├── measure_object_length.py    # Object length measurement
│       ├── measure_object_thickness.py # Thickness measurement
│       ├── check_surface_uniformity.py # Surface quality analysis
│       ├── detect_coil_chips.py        # Coil defect detection
│       └── fsm_length_demo.py          # FSM-based length demo
├── hardware/                     # Hardware bridge scripts
│   ├── bt_hardware_bridge.py     # Serial/keyboard bridge
│   ├── bt_ble_bridge.py          # BLE bridge for ESP32
│   └── ble_fsm_bridge.py         # FSM-specific BLE bridge
├── examples/                     # Example code and sketches
│   └── arduino/                  # Arduino/ESP32 sketches
│       ├── arduino_hc05_fsm_controller.ino
│       ├── esp32_ble_fsm_controller.ino
│       └── esp32_nus_fsm.ino
├── tests/                        # Test scripts
│   └── test_bt_connection.py     # BT connectivity test
├── docs/                         # Documentation
│   ├── INDEX.md                  # Documentation index
│   ├── QUICKSTART.md             # Quick start guide
│   ├── bluetooth/                # Bluetooth system docs
│   └── camera/                   # Camera measurement docs
├── assets/                       # Images and resources
├── requirements.txt              # Python dependencies
├── .gitignore                    # Git ignore rules
└── README.md                     # This file
```

---

## 🎯 Core Components

### 1. 📹 Camera Measurement Tools

| Tool | Purpose | Use Case |
|------|---------|----------|
| **measure_distance** | Interactive depth viewer | Quick distance checks, exploration |
| **measure_object_length** | Object length measurement | Measuring rods, planks, objects |
| **measure_object_thickness** | Height/thickness measurement | Quality control, stacking |
| **check_surface_uniformity** | Surface defect detection | Quality assurance, flatness checks |
| **detect_coil_chips** | Coil chip detection | Wooden coil inspection, defects |
| **fsm_length_demo** | FSM-based automated measurement | Automated workflows, cutting control |

### 2. 🔵 Bluetooth Control System

**Architecture:** VM-to-Mac TCP Bridge
- **Why:** RealSense camera runs on Linux VM, control from Mac laptop
- **Solution:** TCP-based "Bluetooth" bridge (not actual BT, network-based)
- **Port:** 8888 (configurable)
- **Protocol:** JSON messages over TCP/IP

**FSM States:**
```
STP_FOR → FOR → STP_BACK → BACK → (repeat)
```

**Control Signals:**
- `START_FORWARD` - Begin forward motion
- `START_BACK` - Begin return motion
- `US_STOP_FOR` - Emergency stop forward (ultrasonic)
- `US_STOP_BACK` - Stop backward at start position
- `CV_STOP` - Computer vision threshold reached
- `EMERGENCY_STOP` - Emergency stop all

**Components:**
- `motion_fsm.py` - Core finite state machine
- `bt_server.py` - TCP server (runs on VM with camera)
- `bt_client.py` - TCP client (runs on Mac for remote control)
- `motion_fsm_demo.py` - Integrated demo with camera (VM side)
- `motion_client.py` - Control interface (Mac side)

**Note:** Despite the "BT" naming, this uses TCP/IP networking, not actual Bluetooth. The name is historical from the project's original Bluetooth-based design.

### 3. 🔌 BLE Utilities

- **ble_scanner** - Scan for nearby BLE devices
- **ble_nus_finder** - Find Nordic UART Service devices (ESP32)
- **ble_uart_chat** - Interactive chat with BLE UART devices

### 4. 🔧 Hardware Integration

- **Arduino/ESP32 examples** - Ready-to-use sketches
- **Bridge scripts** - Interface between BT and hardware
- **Serial communication** - HC-05, ESP32 BLE support

---

## 💡 Usage Examples

### Camera Measurements

#### Basic Distance Measurement
```bash
python -m src.camera.measure_distance
# Click on image to measure distance at any point
# Press 'q' to quit, 's' to save screenshot
```

#### Measure Object Length
```bash
python -m src.camera.measure_object_length
# Place object on contrasting background
# Press 't' to tune HSV color ranges
# Measurements shown in cm/m
```

#### Surface Quality Check
```bash
python -m src.camera.check_surface_uniformity
# Detects bumps, defects, non-uniformities
# Threshold: ±2mm for flat objects, ±10mm for circular
```

### Bluetooth FSM Control

**Setup:** The system uses a **TCP bridge** because:
1. **RealSense camera** requires USB connection to Linux VM
2. **Control** happens from Mac laptop (separate machine)
3. **Solution:** TCP/IP network communication between machines
4. **Not actual Bluetooth** - uses network sockets (historical naming)

#### On VM (Server with Camera)
```bash
python -m src.bluetooth.motion_fsm_demo
# Runs on Linux VM connected to RealSense camera
# Starts TCP server listening on 0.0.0.0:8888
# Processes camera data and runs FSM
```

#### On Mac (Control Client)
```bash
python -m src.bluetooth.motion_client
# Runs on Mac laptop for remote control
# Connects to VM via TCP (enter VM IP address)
# Sends control commands: fwd, back, us_fwd, us_back, estop
```

**Why This Architecture:**
- RealSense USB drivers work best on Linux
- Mac laptop provides convenient control interface
- TCP allows control over local network
- Same machine could run both, but VM setup is typical in labs

### BLE Device Discovery

```bash
# Scan for all BLE devices
python -m src.bluetooth.utils.ble_scanner

# Find Nordic UART Service devices
python -m src.bluetooth.utils.ble_nus_finder

# Interactive chat with ESP32
python -m src.bluetooth.utils.ble_uart_chat
```

---

## 🔬 Technical Specifications

### Hardware Requirements

- **Camera**: Intel RealSense D435
- **Interface**: USB 3.0 (blue port recommended)
- **Python**: 3.8 or higher
- **OS**: Linux (Ubuntu 20.04+), macOS, Windows 10+
- **Optional**: Arduino/ESP32 for hardware control

### Software Stack

- **pyrealsense2**: Intel RealSense SDK Python bindings
- **OpenCV**: Computer vision and image processing
- **NumPy**: Numerical computing
- **Bleak**: Bluetooth Low Energy communication
- **SciPy**: Scientific computing for FSM

### Camera Configuration

- **Resolution**: 640x480 to 1280x720
- **Frame Rate**: 15-90 FPS (30 FPS default)
- **Depth Range**: 0.3m to 3m (optimal: 0.5m-1.5m)
- **Depth Accuracy**: ±2-4mm at 1m

### Measurement Accuracy

| Distance | Depth Error | Length Measurement Error |
|----------|-------------|--------------------------|
| 0.5m | ±1-2mm | ±2-3mm |
| 1.0m | ±2-4mm | ±4-6mm |
| 1.5m | ±4-8mm | ±8-12mm |

### ⚠️ Hardware Limitations

**Important:** The RealSense D435 has inherent limitations that may affect certain applications:

#### 1. Resolution vs Frame Rate Trade-off
- **Full HD (1920x1080)**: ~6-8 FPS (extremely limited)
- **HD (1280x720)**: ~15-30 FPS
- **VGA (640x480)**: ~30 FPS (typical working resolution)
- **High Frame Rate (60-90 FPS)**: Only at very low resolutions (424x240 or lower)
- **Cannot achieve both** high resolution and high frame rate simultaneously
- **Reality**: The trade-off is quite severe - usable detail OR reasonable frame rate, not both
- Impact: For real-time applications requiring both detail and speed, significant compromises are necessary

*Note: Frame rates are approximate based on camera specifications. Actual performance may vary with configuration and processing load.*

#### 2. Depth Sensing Precision
- **Best case accuracy**: ±1mm at 0.5m distance under ideal conditions
- **Practical accuracy**: ±2-5mm due to environmental factors
- **Minimum measurable thickness**: ~5-10mm reliably
- **Fine detail limitation**: Cannot accurately measure very thin objects (<3-5mm)

#### 3. Project-Specific Limitations
- **Thin rod measurement**: The rod in our demo was not thick enough for reliable depth-based detection
- **Workaround required**: Had to use hybrid approach (geometric calculations + depth confirmation)
- **Surface texture**: Smooth, reflective surfaces reduce depth quality
- **Ambient light**: IR-based depth sensing affected by bright sunlight

#### 4. When NOT to Use This Camera
- ❌ Measuring objects <5mm thick
- ❌ High-speed motion tracking (>30 FPS with detail)
- ❌ Outdoor applications in direct sunlight
- ❌ Reflective or transparent surfaces
- ❌ Sub-millimeter precision requirements
- ❌ Distances >3m or <0.3m

#### 5. Recommended Alternatives
- **For thin objects (<5mm)**: Use 2D computer vision with calibrated camera
- **For high FPS**: Use dedicated 2D camera (can achieve 120+ FPS)
- **For sub-mm precision**: Use laser scanners or structured light systems
- **For long range (>3m)**: Use LiDAR or time-of-flight cameras

---

## 📚 Documentation

### Getting Started
- 📖 [Quick Start Guide](docs/QUICKSTART.md) - Get running in 5 minutes
- 📋 [Documentation Index](docs/INDEX.md) - Complete documentation hub

### System Design
- 🏗️ [Hardware Design](docs/HARDWARE_DESIGN.md) - Linear motion system mechanical design
- 🎯 [CV FSM Design](docs/CV_FSM_DESIGN.md) - Computer Vision state machine design
- 🏗️ [System Architecture](docs/ARCHITECTURE.md) - VM/Mac TCP bridge architecture

### System Guides
- 📹 [Camera Measurement Guide](docs/camera/CAMERA_GUIDE.md) - RealSense D435 usage
- 🔵 [Bluetooth System Guide](docs/bluetooth/BT_INDEX.md) - BT/BLE control system
- 🔧 [Hardware Integration Guide](docs/bluetooth/BT_HARDWARE_GUIDE.md) - Arduino/ESP32

### Advanced Topics
- 🎯 [FSM Demo Guide](docs/camera/FSM_DEMO_GUIDE.md) - FSM-based measurement
- 📡 [BLE Protocol](docs/bluetooth/BLE_PROTOCOL.md) - Communication protocol
- 🔌 [Hardware Quick Reference](docs/bluetooth/HARDWARE_QUICKREF.md) - Pinouts and config

### Demonstrations

#### Hardware Design
![Linear Motion System](assets/mech.png)
*3D-printed linear motion system with NEMA 17 stepper motors, lead screw, and carriage assembly*

#### FSM State Machine
![CV FSM State Diagram](assets/cv_fsm.png)
*Computer Vision Finite State Machine - Complete state diagram with all transitions*

#### Demo Video
<video width="800" controls>
  <source src="assets/length_fsm_demo.mp4" type="video/mp4">
  Your browser does not support the video tag. [Download video](assets/length_fsm_demo.mp4)
</video>
*First attempt demonstration of FSM-controlled rod length measurement*

**Direct links:**
- [Demo Video](assets/length_fsm_demo.mp4)
- [Hardware Photo](assets/mech.png)
- [FSM Diagram](assets/cv_fsm.png)

---

## 🛠️ Development

### Adding New Features

1. **Camera Tool**: Add to `src/camera/`
2. **Bluetooth Module**: Add to `src/bluetooth/core/` or `utils/`
3. **Hardware Bridge**: Add to `hardware/`
4. **Documentation**: Update relevant docs in `docs/`

### Testing

```bash
# Test BT connection
python -m tests.test_bt_connection

# Run camera tool (interactive test)
python -m src.camera.measure_distance
```

### Code Style

- Follow PEP 8 guidelines
- Add docstrings to all modules, classes, and functions
- Use type hints where applicable
- Keep modules focused and reusable

---

## 🐛 Troubleshooting

### Camera Issues

**Camera not detected:**
```bash
# Check USB connection
lsusb | grep Intel

# Add user to plugdev group (Linux)
sudo usermod -a -G plugdev $USER
# Log out and back in
```

**Poor depth quality:**
- Check lighting (avoid direct sunlight)
- Clean camera lenses
- Ensure object has texture (not reflective)

### Bluetooth Issues

**Connection failed:**
- Check firewall settings
- Verify VM IP address is correct
- Ensure both machines on same network

**BLE device not found:**
- Verify device is powered on and advertising
- Check BLE is enabled on your system
- Try `python -m src.bluetooth.utils.ble_scanner`

### Import Errors

```bash
# Ensure virtual environment is activated
source rsenv/bin/activate

# Reinstall dependencies
pip install -r requirements.txt
```

📖 **Full troubleshooting:** [Documentation Index](docs/INDEX.md#troubleshooting)

---

## 🤝 Contributing

Contributions are welcome! Please:
1. Fork the repository
2. Create a feature branch
3. Add tests and documentation
4. Submit a pull request

---

## 📄 License

Apache 2.0 License - See LICENSE file in root directory.

```
Copyright(c) 2024 Intel Corporation. All Rights Reserved.
```

---

## 📞 Support

> **Note:** This project is archived and no longer actively maintained. Support requests may not be addressed.

- 📖 [Documentation](docs/INDEX.md)
- 📋 [Project Status](PROJECT_STATUS.md) - Archive information
- 🐛 [Report Issues](../../issues) - May not be actively monitored
- 💬 [Discussions](../../discussions) - May not be actively monitored

---

## 🙏 Acknowledgments

- Intel RealSense SDK Team
- OpenCV Community
- Bleak BLE Library
- EE149 Course Staff and Students

---

<div align="center">

**Made with ❤️ for EE149**

[⬆ Back to Top](#ee149-project---realsense-d435--bluetooth-control-system)

</div>
