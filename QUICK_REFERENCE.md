# Quick Reference Card

Quick command reference for EE149 project. Keep this handy!

## 🚀 Setup

```bash
# Activate environment
source rsenv/bin/activate

# Install/update dependencies
pip install -r requirements.txt
```

## 📹 Camera Tools

```bash
# Interactive depth viewer - click to measure
python -m src.camera.measure_distance

# Measure object length
python -m src.camera.measure_object_length

# Measure thickness
python -m src.camera.measure_object_thickness

# Check surface uniformity
python -m src.camera.check_surface_uniformity

# Detect coil chips
python -m src.camera.detect_coil_chips

# FSM-based length demo
python -m src.camera.fsm_length_demo
```

### Camera Tool Controls
| Key | Action |
|-----|--------|
| `q` | Quit |
| `s` | Save screenshot |
| `t` | Toggle HSV tuning |
| `+` | Increase threshold |
| `-` | Decrease threshold |
| Click | Measure at point (distance tool) |

## 🔵 Bluetooth System

**Note:** Despite the name, this uses **TCP/IP networking** (not actual Bluetooth).
- **Why:** Camera on Linux VM, control from Mac laptop
- **Protocol:** TCP port 8888
- **Architecture:** VM-to-Mac bridge

```bash
# FSM demo (VM with camera)
python -m src.bluetooth.motion_fsm_demo
python -m src.bluetooth.motion_fsm_demo --no-bt  # Without BT
python -m src.bluetooth.motion_fsm_demo --threshold 30.0  # Custom

# Control client (Mac)
python -m src.bluetooth.motion_client
# Enter VM IP address when prompted
```

### FSM Commands
| Command | Signal | Action |
|---------|--------|--------|
| `fwd` or `1` | START_FORWARD | Start forward |
| `back` or `2` | START_BACK | Start backward |
| `us_fwd` | US_STOP_FOR | Stop forward |
| `us_back` | US_STOP_BACK | Stop backward |
| `reset` | RESET | Reset FSM |
| `estop` | EMERGENCY_STOP | Emergency stop |
| `status` | - | Show status |
| `quit` | - | Disconnect |

### FSM States
```
STP_FOR → FOR → STP_BACK → BACK → (repeat)
```

## 🔍 BLE Utilities

```bash
# Scan for all BLE devices
python -m src.bluetooth.utils.ble_scanner

# Find Nordic UART Service devices (ESP32)
python -m src.bluetooth.utils.ble_nus_finder

# Interactive chat with ESP32
python -m src.bluetooth.utils.ble_uart_chat
```

## 🔧 Hardware Bridges

```bash
# Serial/keyboard bridge
python -m hardware.bt_hardware_bridge

# BLE bridge
python -m hardware.bt_ble_bridge

# FSM-specific BLE bridge
python -m hardware.ble_fsm_bridge
```

## 🧪 Testing

```bash
# Test BT connection
python -m tests.test_bt_connection
```

## 📁 File Locations

```
src/camera/          # Camera measurement tools
src/bluetooth/core/  # FSM and BT server/client
src/bluetooth/utils/ # BLE utilities
hardware/            # Hardware bridges
tests/               # Test scripts
examples/arduino/    # Arduino sketches
docs/                # Documentation
```

## 🔗 Quick Links

| What | Where |
|------|-------|
| **Setup** | [QUICKSTART.md](docs/QUICKSTART.md) |
| **Camera Guide** | [CAMERA_GUIDE.md](docs/camera/CAMERA_GUIDE.md) |
| **BT Guide** | [BT_INDEX.md](docs/bluetooth/BT_INDEX.md) |
| **Limitations** ⚠️ | [KNOWN_ISSUES.md](docs/KNOWN_ISSUES.md) |
| **Migration** | [MIGRATION_GUIDE.md](MIGRATION_GUIDE.md) |
| **Full Docs** | [INDEX.md](docs/INDEX.md) |

## 🐛 Troubleshooting

### Camera not detected
```bash
lsusb | grep Intel
sudo usermod -a -G plugdev $USER  # Linux
```

### Import errors
```bash
source rsenv/bin/activate
pip install -r requirements.txt
```

### BT connection fails
- Check firewall
- Verify IP address
- Ensure same network

### BLE device not found
- Check device is powered on
- Verify BLE advertising
- Try: `python -m src.bluetooth.utils.ble_scanner`

## 📊 Common HSV Ranges

| Object | H | S | V | Example |
|--------|---|---|---|---------|
| Wood (tan) | 10-35 | 30-180 | 80-220 | Wooden objects |
| Blue BG | 100-130 | 50-255 | 50-255 | Blue background |
| White | 0-180 | 0-60 | 180-255 | White surfaces |
| Red | 0-10, 170-180 | 50-255 | 50-255 | Red markers |
| Black | Any | Any | 0-50 | Dark objects |

## 🎯 Common Tasks

### Measure Distance
```bash
python -m src.camera.measure_distance
# Click on image to measure
```

### Check Part Length
```bash
python -m src.camera.measure_object_length
# Press 't' to tune colors
```

### Quality Control
```bash
python -m src.camera.check_surface_uniformity
# Detects defects automatically
```

### Remote Control
```bash
# On VM:
python -m src.bluetooth.motion_fsm_demo

# On Mac:
python -m src.bluetooth.motion_client
# Commands: fwd, back, us_fwd, us_back
```

### Find ESP32
```bash
python -m src.bluetooth.utils.ble_nus_finder
# Shows devices with Nordic UART Service
```

## 💡 Pro Tips

1. **Virtual Env**: Always activate `rsenv` first
2. **Module Syntax**: Use `python -m` for better imports
3. **HSV Tuning**: Press 't' in most camera tools
4. **Screenshots**: Press 's' to save frames
5. **Network**: Use static IP for VM
6. **Lighting**: Good lighting = better measurements
7. **Background**: Contrasting background helps segmentation
8. **Distance**: Keep objects 0.5m-1.5m from camera
9. **Clean Lens**: Wipe camera lens for best quality
10. **Documentation**: When stuck, check `docs/INDEX.md`

## 📞 Quick Help

| Issue | Solution |
|-------|----------|
| Camera not working | Check USB, permissions |
| Bad depth quality | Improve lighting, clean lens |
| Import errors | Activate venv, reinstall |
| BT connection fails | Check firewall, IP, network |
| BLE not working | Install bleak, check device |
| Segmentation poor | Tune HSV, improve lighting |
| Slow performance | Lower resolution, reduce FPS |

## 🔢 Default Values

```python
# Camera
RESOLUTION = (640, 480)  # Only practical real-time option
FRAME_RATE = 30  # Higher resolutions get 8-15 FPS (unusable)
DEPTH_RANGE = (0.3, 3.0)  # meters

# Resolution vs FPS reality:
# 1920x1080: ~8 FPS (slideshow)
# 1280x720:  ~15-30 FPS (too slow)
# 640x480:   ~30 FPS (default, only viable option)
# 424x240:   60-90 FPS (too low detail)

# FSM
THRESHOLD_CM = 28.0
CALIBRATION_THRESHOLD = 2.0

# Network
BT_PORT = 8888
BT_HOST = "0.0.0.0"

# NUS UUIDs
NUS_SERVICE = "6e400001-b5a3-f393-e0a9-e50e24dcca9e"
NUS_RX = "6E400002-B5A3-F393-E0A9-E50E24DCCA9E"
NUS_TX = "6E400003-B5A3-F393-E0A9-E50E24DCCA9E"
```

## 📚 Full Documentation

For complete information, see:
- [Documentation Index](docs/INDEX.md)
- [Quick Start Guide](docs/QUICKSTART.md)
- [Main README](README.md)

---

**Print this page for quick reference!**

[⬆ Back to Top](#quick-reference-card)

