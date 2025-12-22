# Quick Start Guide

Get up and running with the EE149 project in 5 minutes.

## 🚀 Installation

### 1. Clone and Setup Virtual Environment

```bash
cd ee149_project
python3 -m venv rsenv
source rsenv/bin/activate  # On Windows: rsenv\Scripts\activate
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Connect Hardware

- Plug in Intel RealSense D435 camera via USB
- Verify detection: `lsusb | grep Intel` (Linux/Mac)

## 📹 Camera Measurement Tools

### Basic Depth Viewer

```bash
python -m src.camera.measure_distance
```

**Controls:**
- Click on image to measure distance at that point
- Press 'q' to quit, 's' to save screenshot

### Measure Object Length

```bash
python -m src.camera.measure_object_length
```

Measures length of objects using color segmentation.

### FSM Length Demo (Automated)

```bash
python -m src.camera.fsm_length_demo
```

Automated measurement with threshold detection.

**See it in action:**

<video width="600" controls>
  <source src="../assets/length_fsm_demo.mp4" type="video/mp4">
  Your browser does not support the video tag. [Download video](../assets/length_fsm_demo.mp4)
</video>

*FSM-controlled measurement system demonstration*

## 🔵 Bluetooth Control System

### Quick Test (No Camera)

```bash
# Test BT connection
python -m tests.test_bt_connection
```

### Full FSM Demo

#### On VM (Server with Camera):
```bash
python -m src.bluetooth.motion_fsm_demo
```

#### On Mac (Control Client):
```bash
python -m src.bluetooth.motion_client
# Enter VM IP address when prompted
```

**Commands:**
- `fwd` or `1` - Start forward motion
- `back` or `2` - Start backward motion
- `us_fwd` - Emergency stop forward
- `us_back` - Stop backward
- `estop` - Emergency stop all

## 🔍 BLE Utilities

### Scan for BLE Devices

```bash
# General scan
python -m src.bluetooth.utils.ble_scanner

# Find Nordic UART Service devices
python -m src.bluetooth.utils.ble_nus_finder

# Interactive chat with ESP32
python -m src.bluetooth.utils.ble_uart_chat
```

## 🔧 Hardware Integration

### With Arduino/ESP32

1. Upload sketch from `examples/arduino/`
2. Run hardware bridge:

```bash
python -m hardware.bt_hardware_bridge
```

See [Hardware Guide](bluetooth/BT_HARDWARE_GUIDE.md) for details.

## 📊 Common Use Cases

### 1. Measure Distance to Object
```bash
python -m src.camera.measure_distance
```
Click on object to see distance.

### 2. Measure Object Length
```bash
python -m src.camera.measure_object_length
```
Place object on contrasting background.

### 3. Check Surface Quality
```bash
python -m src.camera.check_surface_uniformity
```
Detects bumps, defects, and non-uniform surfaces.

### 4. Remote Motion Control
```bash
# On VM:
python -m src.bluetooth.motion_fsm_demo

# On Mac:
python -m src.bluetooth.motion_client
```

## 🐛 Troubleshooting

### Camera not detected
```bash
# Linux: Add user to plugdev group
sudo usermod -a -G plugdev $USER
# Then log out and back in
```

### Import errors
```bash
# Make sure virtual environment is activated
source rsenv/bin/activate
```

### BLE not working
```bash
# Install bleak
pip install bleak
```

### Bluetooth connection fails
- Check firewall settings
- Verify VM IP address is correct
- Ensure both machines on same network

## 📚 Next Steps

- Read [Full Documentation](INDEX.md)
- Check [Bluetooth System Guide](bluetooth/BT_INDEX.md)
- Explore [Camera Measurement Guide](camera/CAMERA_GUIDE.md)
- Try [Hardware Examples](../examples/arduino/)

## 💡 Tips

1. **Better Measurements**: Use good lighting and clear backgrounds
2. **Stable Camera**: Mount camera securely for consistent results
3. **Color Tuning**: Press 't' in camera tools to tune HSV thresholds
4. **Network Issues**: Use static IP for VM to avoid reconnections

---

**Quick Help:**
- 📖 [Full Documentation](INDEX.md)
- 🔧 [Troubleshooting](INDEX.md#troubleshooting)
- 💬 Issues? Check the docs folder for detailed guides

