# Migration Guide - Version 2.0

This guide helps you transition from the old project structure to the new refactored version.

## 🔄 Command Reference

### Camera Measurement Tools

| Old Command | New Command |
|------------|-------------|
| `python demos/measure_distance.py` | `python -m src.camera.measure_distance` |
| `python demos/measure_object_length.py` | `python -m src.camera.measure_object_length` |
| `python demos/measure_object_thickness.py` | `python -m src.camera.measure_object_thickness` |
| `python demos/check_surface_uniformity.py` | `python -m src.camera.check_surface_uniformity` |
| `python demos/detect_coil_chips.py` | `python -m src.camera.detect_coil_chips` |
| `python demos/fsm_length_demo.py` | `python -m src.camera.fsm_length_demo` |

### Bluetooth System

| Old Command | New Command |
|------------|-------------|
| `python demos/bluetooth/motion_fsm_demo.py` | `python -m src.bluetooth.motion_fsm_demo` |
| `python demos/bluetooth/motion_client.py` | `python -m src.bluetooth.motion_client` |
| `python demos/bluetooth/core/test_bt_connection.py` | `python -m tests.test_bt_connection` |

### BLE Utilities

| Old Command | New Command |
|------------|-------------|
| `python ble_scan.py` | `python -m src.bluetooth.utils.ble_scanner` |
| `python ble_find_nus.py` | `python -m src.bluetooth.utils.ble_nus_finder` |
| `python ble_uart_chat.py` | `python -m src.bluetooth.utils.ble_uart_chat` |

### Hardware Bridges

| Old Command | New Command |
|------------|-------------|
| `python demos/bluetooth/hardware_examples/bt_hardware_bridge.py` | `python -m hardware.bt_hardware_bridge` |
| `python demos/bluetooth/hardware_examples/bt_ble_bridge.py` | `python -m hardware.bt_ble_bridge` |
| `python demos/bluetooth/hardware_examples/ble_fsm_bridge.py` | `python -m hardware.ble_fsm_bridge` |

## 📝 Import Changes

### Bluetooth FSM

**Old:**
```python
from core import MotionFSM, FSMSignal, FSMState
from core.bt_server import BTServer
```

**New:**
```python
from src.bluetooth import MotionFSM, FSMSignal, FSMState
from src.bluetooth.core.bt_server import BTServer

# Or use package-level imports:
from src.bluetooth.core import MotionFSM, FSMSignal, FSMState, BTServer
```

### BLE Utilities

**Old:**
```python
# Direct script execution only
python ble_scan.py
```

**New:**
```python
# Can now be imported as modules
from src.bluetooth.utils.ble_scanner import scan_ble_devices
from src.bluetooth.utils.ble_nus_finder import find_nus_devices

# Or run as modules
python -m src.bluetooth.utils.ble_scanner
```

## 📂 File Locations

### Source Code

| Old Location | New Location |
|-------------|-------------|
| `demos/measure_*.py` | `src/camera/measure_*.py` |
| `demos/check_*.py` | `src/camera/check_*.py` |
| `demos/detect_*.py` | `src/camera/detect_*.py` |
| `demos/fsm_*.py` | `src/camera/fsm_*.py` |
| `ble_scan.py` | `src/bluetooth/utils/ble_scanner.py` |
| `ble_find_nus.py` | `src/bluetooth/utils/ble_nus_finder.py` |
| `ble_uart_chat.py` | `src/bluetooth/utils/ble_uart_chat.py` |
| `demos/bluetooth/core/*` | `src/bluetooth/core/*` |
| `demos/bluetooth/motion_*.py` | `src/bluetooth/motion_*.py` |
| `demos/bluetooth/hardware_examples/*` | `hardware/*` |

### Documentation

| Old Location | New Location |
|-------------|-------------|
| `docs/FSM_DEMO_GUIDE.md` | `docs/camera/FSM_DEMO_GUIDE.md` |
| `demos/bluetooth/docs/*` | `docs/bluetooth/*` |
| `demos/BLUETOOTH.md` | `docs/BLUETOOTH.md` |
| N/A | `docs/INDEX.md` ✨ NEW |
| N/A | `docs/QUICKSTART.md` ✨ NEW |
| N/A | `docs/camera/CAMERA_GUIDE.md` ✨ NEW |

### Examples

| Old Location | New Location |
|-------------|-------------|
| `demos/bluetooth/hardware_examples/arduino_examples/*` | `examples/arduino/*` |

### Tests

| Old Location | New Location |
|-------------|-------------|
| `demos/bluetooth/core/test_bt_connection.py` | `tests/test_bt_connection.py` |

## 🔧 Configuration Changes

### Virtual Environment

No change - still use `rsenv`:
```bash
source rsenv/bin/activate
```

### Dependencies

Updated `requirements.txt` now includes:
```python
# New additions:
bleak>=0.21.0    # BLE support
scipy>=1.11.0    # Scientific computing
```

Reinstall if needed:
```bash
pip install -r requirements.txt
```

## 🚀 Quick Migration Steps

### 1. Update Your Scripts

If you have custom scripts that import project modules:

```bash
# Find all files importing from old structure
grep -r "from core import" .
grep -r "from demos" .

# Update to new structure
# Old: from core import MotionFSM
# New: from src.bluetooth.core import MotionFSM
```

### 2. Update Your Commands

If you have shell scripts or aliases:

```bash
# Old alias:
alias measure="python demos/measure_distance.py"

# New alias:
alias measure="python -m src.camera.measure_distance"
```

### 3. Update Documentation References

If you have custom documentation:
- Update file paths
- Update command examples
- Check cross-references

### 4. Update Hardware Scripts

If you have Arduino sketches or hardware bridges:
- No code changes needed
- Update upload scripts if they reference old paths

## 📋 Compatibility Notes

### Breaking Changes

1. **Import paths changed** - All imports from `core`, `demos` must be updated
2. **Script invocation** - Use `-m` flag for module execution
3. **File locations** - Old file paths no longer exist

### Non-Breaking Changes

1. **Virtual environment** - Same `rsenv` folder
2. **Camera API** - All camera tools work the same
3. **BLE communication** - Protocol unchanged
4. **Hardware examples** - Arduino sketches unchanged

### Removed Files

The following directories have been removed after migration:
- `demos/` (contents moved to `src/camera/` and `src/bluetooth/`)
- `ble_scan.py`, `ble_find_nus.py`, `ble_uart_chat.py` (moved to `src/bluetooth/utils/`)

## 🐛 Troubleshooting

### Import Errors

**Error:**
```
ModuleNotFoundError: No module named 'core'
```

**Solution:**
```python
# Update import
from src.bluetooth.core import MotionFSM
```

### Command Not Found

**Error:**
```
python: can't open file 'demos/measure_distance.py'
```

**Solution:**
```bash
# Use module syntax
python -m src.camera.measure_distance
```

### Relative Import Errors

**Error:**
```
ImportError: attempted relative import with no known parent package
```

**Solution:**
```bash
# Run as module, not script
# Wrong: python src/camera/measure_distance.py
# Right: python -m src.camera.measure_distance
```

## 📖 Additional Resources

- [Quick Start Guide](docs/QUICKSTART.md) - Get running quickly
- [Documentation Index](docs/INDEX.md) - Complete documentation
- [Refactoring Summary](REFACTORING_SUMMARY.md) - Detailed changes
- [Main README](README.md) - Project overview

## ✅ Migration Checklist

Use this checklist to ensure complete migration:

- [ ] Updated all custom scripts with new imports
- [ ] Updated command-line aliases/shortcuts
- [ ] Tested camera measurement tools
- [ ] Tested Bluetooth FSM demo
- [ ] Tested BLE utilities
- [ ] Updated documentation references
- [ ] Reinstalled dependencies (`pip install -r requirements.txt`)
- [ ] Verified virtual environment activation
- [ ] Tested hardware bridge scripts
- [ ] Updated any automation scripts

## 💡 Tips

1. **Use module syntax**: Always run with `python -m` for better import handling
2. **Check imports**: If moving code, update import paths
3. **Use absolute imports**: Prefer `from src.bluetooth.core import X` over relative imports
4. **Read new docs**: Check out the new guides in `docs/` folder
5. **Start fresh**: If issues persist, create new virtual environment

---

**Need help?** See [Documentation Index](docs/INDEX.md) or [Quick Start](docs/QUICKSTART.md)

