# Known Issues and Limitations

This document details the known limitations, issues, and workarounds for the EE149 project.

## 🚨 Critical Hardware Limitations

### 1. RealSense D435 Resolution vs Frame Rate Trade-off

**Issue:** Cannot achieve both high resolution and high frame rate simultaneously.

| Configuration | Resolution | Approximate FPS | Reality Check |
|--------------|------------|----------------|---------------|
| Full HD | 1920x1080 | ~6-8 | Nearly unusable - slideshow speeds |
| HD | 1280x720 | ~15-30 | Too slow for real-time motion |
| VGA (Default) | 640x480 | ~30 | Only practical real-time option |
| Low Res | 424x240 | 60-90 | Too low resolution for useful detail |

**Important:** These are approximate frame rates based on camera specifications. Actual performance depends on:
- Depth stream vs color stream configuration
- Post-processing settings
- USB bandwidth
- System processing load

**Impact:**
- Real-time applications must compromise on either spatial resolution or temporal resolution
- Cannot track fast-moving objects with fine detail
- Processing overhead reduces effective frame rate by 5-15 FPS

**Workaround:**
- Use 640x480 @ 30 FPS as sweet spot
- Implement temporal smoothing to compensate for lower frame rate
- Pre-process critical frames at higher resolution if needed

---

### 2. Depth Sensing Accuracy Limitations

**Issue:** Depth accuracy is insufficient for thin objects.

**Specifications vs Reality:**
- **Manufacturer spec**: ±1mm at 0.5m
- **Laboratory conditions**: ±1-2mm achievable
- **Real-world conditions**: ±2-5mm typical
- **Practical minimum thickness**: 5-10mm

**Why This Occurs:**
```
Depth Measurement Process:
1. Camera projects IR pattern
2. Stereo cameras capture pattern deformation
3. Calculate disparity → depth

For thin objects (<5mm):
- IR pattern has limited resolution
- Sub-pixel disparity calculation has uncertainty
- Noise in IR capture dominates
- Edge effects cause depth bleeding
- Result: Measurement noise > object thickness
```

**Critical Impact:**
```
Project Rod Measurement:
- Rod diameter: 3-4mm
- Camera depth noise: ±2-3mm
- Signal-to-noise ratio: ~1:1 (unusable)

Consequence: Cannot use depth directly to measure rod presence/position
```

**Workaround Implemented:**
```python
# Instead of pure depth:
def measure_rod_length_failed():
    """This approach FAILS for thin rods"""
    rod_depth = get_depth(rod_position)
    background_depth = get_depth(background)
    thickness = background_depth - rod_depth  # ❌ Noise too high
    return thickness

# Hybrid approach that works:
def measure_rod_length_working():
    """Use geometry + depth confirmation"""
    # 1. Find reference barrier (high contrast, easy to segment)
    barrier_edge = find_white_barrier_edge_by_color()
    
    # 2. Define search region perpendicular to barrier
    search_corridor = create_perpendicular_corridor(barrier_edge)
    
    # 3. Look for depth GRADIENT (change), not absolute depth
    depth_gradient = calculate_depth_gradient(search_corridor)
    significant_changes = find_gradient_peaks(depth_gradient)
    
    # 4. Rod tip is first significant depth change
    rod_tip = significant_changes[0]
    
    # 5. Calculate length geometrically
    length_cm = calculate_geometric_distance(barrier_edge, rod_tip)
    
    return length_cm  # ✅ Reliable
```

---

### 3. Minimum Object Size Limitations

**Issue:** Cannot reliably measure objects below certain size thresholds.

| Object Type | Minimum Size | Reason |
|------------|--------------|--------|
| Thickness | 5-10mm | Depth noise dominates |
| Width | 10-15mm | Segmentation unreliable |
| Length | 20-30mm | Contour detection fails |
| Small features | >5mm | Sub-pixel uncertainty |

**Examples of What Doesn't Work:**
- ❌ Thin rods (<5mm diameter)
- ❌ Wires and strings
- ❌ Paper thickness
- ❌ Small chips/splinters (<3mm)
- ❌ Thin edges and corners

**Why Certain Measurements in Our Project Work:**
- **Rod length**: Uses geometric calculation, not thickness measurement
- **Coil chips**: Detects width profile change (lateral), not thickness
- **Surface uniformity**: Measures depth variation across surface (>10cm²)
- **Object length**: Measures distance between endpoints (cm scale)

---

### 4. Frame Rate Reality

**Issue:** Advertised 90 FPS not achievable with useful configuration.

**Reality Check:**
```
Advertised: "Up to 90 FPS"

Actual capabilities:
- Full HD (1920x1080): ~6-8 FPS (extremely limited)
- HD (1280x720): ~15-30 FPS (too slow for real-time)
- VGA (640x480): ~30 FPS (only viable option)
- 424x240: 60-90 FPS (too low resolution)

Practical real-time use:
- 640x480 @ 30 FPS (our default, essentially only option)
- Add processing time: 10-50ms per frame
- Effective rate: 20-25 FPS
- Total latency: 40-80ms

The "up to 90 FPS" specification is misleading - it requires 
such low resolution that it's rarely useful for actual applications.
```

*Note: Frame rate observations based on project usage and camera specifications. Not exhaustively tested across all possible configurations.*

**Impact:**
- Not suitable for high-speed robotics
- Fast object tracking limited
- Motion blur in hand-held use
- Requires temporal smoothing

**Mitigation:**
- Use median filtering over 3-5 frames
- Predict motion between frames
- Design for human-scale movements (<1 m/s)

---

### 5. Environmental Constraints

#### 5.1 Lighting Issues

**Problem:** IR-based depth sensing affected by ambient light.

| Condition | Impact | Severity |
|-----------|--------|----------|
| Direct sunlight | IR sensor saturated, depth fails | CRITICAL |
| Bright indirect light | Increased depth noise | MODERATE |
| Very dim (<50 lux) | Weak IR return, noisy depth | MODERATE |
| Uniform diffuse light | Optimal conditions | GOOD |

**Workaround:**
- Indoor use only
- Avoid windows with direct sunlight
- Use consistent artificial lighting
- Consider enclosure for outdoor use

#### 5.2 Surface Material Issues

**Problem:** Surface properties affect depth quality.

| Surface Type | Depth Quality | Workaround |
|-------------|---------------|------------|
| Matte, textured | Excellent | None needed |
| Glossy/shiny | Poor (specular reflection) | Use color segmentation |
| Mirror/glass | Failed (IR passes through) | Use 2D vision only |
| Very dark | Poor (low IR return) | Increase exposure, add lighting |
| Wood (smooth) | Moderate | Use edge detection + depth |

**Project Impact:**
- Wooden coils: Moderate glossiness required hybrid approach
- White barrier: Excellent for segmentation, good depth
- Smooth rod surface: Had to rely on edge detection

---

## 🔧 Software Limitations

### 1. Import Path Changes

**Issue:** Module reorganization changed import paths.

**Old code breaks:**
```python
from core import MotionFSM  # ❌ ModuleNotFoundError
```

**New code:**
```python
from src.bluetooth.core import MotionFSM  # ✅ Works
```

**Mitigation:** See [MIGRATION_GUIDE.md](../MIGRATION_GUIDE.md)

---

### 2. Python Module Execution

**Issue:** Scripts must be run as modules, not directly.

**Wrong:**
```bash
python src/camera/measure_distance.py  # ❌ Import errors
```

**Right:**
```bash
python -m src.camera.measure_distance  # ✅ Works
```

**Why:** Relative imports require package context.

---

## ⚙️ System-Specific Issues

### 1. USB Bandwidth Limitations

**Issue:** USB 2.0 reduces frame rate and resolution.

**Solution:**
- Use USB 3.0 port (blue port)
- Check available bandwidth: `usb-devices` (Linux)
- Avoid USB hubs if possible

### 2. Permission Issues (Linux)

**Issue:** Camera access denied.

**Error:**
```
Failed to set power state
Permission denied
```

**Solution:**
```bash
sudo usermod -a -G plugdev $USER
# Log out and back in
```

### 3. Display Issues (Remote/SSH)

**Issue:** OpenCV windows don't show over SSH.

**Solutions:**
- **Local display**: Set `export DISPLAY=:0`
- **X11 forwarding**: `ssh -X user@host`
- **VNC**: Use VNC server for GUI
- **Headless**: Save to file instead of display

---

## 🎯 Design Limitations

### 1. Single Camera Constraint

**Limitation:** Only one camera supported at a time.

**Impact:**
- Cannot do multi-camera calibration
- Limited field of view
- No redundancy

**Workaround:**
- Position camera for best view
- Use wide-angle if needed
- Consider moving camera for different angles

### 2. No Real-Time OS

**Limitation:** Running on non-RTOS (Linux/Windows).

**Impact:**
- Timing not deterministic
- Frame drops possible
- Latency variance

**Mitigation:**
- Don't rely on precise timing
- Use timestamps from camera
- Design for variable latency

---

## 📝 Documentation Gaps

### Current Limitations

1. **No API documentation** - Functions lack detailed API docs
2. **Limited unit tests** - Only integration tests
3. **No benchmark data** - Performance not quantified
4. **Missing diagrams** - Some concepts need visual explanation

### Planned Improvements

- Generate Sphinx API documentation
- Add pytest unit tests
- Create performance benchmarks
- Add architecture diagrams

---

## 🔮 Future Work

### Hardware Upgrades Needed

For applications requiring:
- **Sub-mm precision** → Laser micrometer or structured light scanner
- **Thin objects (<5mm)** → 2D calibrated vision system
- **High speed + detail** → Industrial camera (120+ FPS at high res)
- **Outdoor use** → Visible light stereo camera or LiDAR

### Software Improvements Needed

- [ ] Better error handling
- [ ] Automatic calibration routine
- [ ] GUI for parameter tuning
- [ ] Data logging and visualization
- [ ] Machine learning for defect classification

---

## 💡 Best Practices

To work within these limitations:

### 1. Design Around Constraints
- **Don't expect sub-mm precision** - Design for ±5mm tolerance
- **Don't measure thin objects with depth** - Use 2D methods
- **Don't require high FPS + detail** - Choose one or the other

### 2. Validate Assumptions
- Test with real objects before production
- Measure known objects to verify accuracy
- Check edge cases (lighting, angles, distances)

### 3. Use Hybrid Approaches
- Combine depth + color + geometry
- Use depth as confirmation, not sole source
- Fall back to simpler methods when depth fails

### 4. Set Realistic Expectations
- Communicate limitations to stakeholders
- Test early and often
- Have backup plans for failure modes

---

## 📞 Getting Help

If you encounter issues:

1. **Check this document first**
2. Review [Camera Guide](camera/CAMERA_GUIDE.md)
3. See [Troubleshooting](INDEX.md#troubleshooting)
4. Check Intel RealSense documentation
5. Review project GitHub issues

---

**Last Updated:** December 2024  
**Maintainer:** EE149 Project Team

[⬆ Back to Top](#known-issues-and-limitations)

