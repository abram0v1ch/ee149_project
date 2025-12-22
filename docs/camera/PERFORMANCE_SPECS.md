# RealSense D435 Performance Specifications

## Actual vs Advertised Performance

This document provides realistic performance expectations based on project experience, as opposed to manufacturer specifications which may be optimistic or achieved only under specific conditions.

### ⚠️ Disclaimer

**Important:** These observations are based on:
- Project usage with specific configurations
- Intel RealSense D435 camera specifications
- Limited testing in controlled indoor environment
- Not exhaustive testing of all possible combinations

Your actual performance may vary based on:
- Specific hardware configuration
- USB controller and bandwidth
- System processing power
- Post-processing pipeline
- Environmental conditions

## Resolution vs Frame Rate Reality

### Advertised Capability
- **Claim:** "Up to 90 FPS"
- **Technically true but misleading**

### Actual Capabilities

| Resolution | Width x Height | Approximate FPS | Practical Use |
|-----------|----------------|-----------------|---------------|
| **Full HD** | 1920 x 1080 | ~6-8 | ❌ Slideshow speeds, nearly unusable |
| **HD** | 1280 x 720 | ~15-30 | ⚠️ Static/slow-moving scenes only |
| **VGA** | 640 x 480 | ~30 | ✅ Only practical real-time option |
| **QVGA** | 424 x 240 | 60-90 | ⚠️ Very low detail, limited use |
| **QQVGA** | ~320 x 180 | 90+ | ❌ Too low resolution for most tasks |

### Reality Check

```
Marketing: "90 FPS depth camera"
Reality:   "30 FPS at usable resolution"

For practical real-time applications:
- You're essentially locked into 640x480 @ 30 FPS
- Higher resolutions are too slow
- Higher frame rates sacrifice too much detail
```

## Depth Accuracy Reality

### Advertised Capability
- **Claim:** "Depth accuracy <1% at 2m"
- **Equivalent to:** ±20mm at 2m, ±5mm at 0.5m, ~1mm at close range

### Actual Capabilities

| Distance | Theoretical Error | Practical Error | Minimum Measurable |
|----------|------------------|-----------------|-------------------|
| 0.3m | ±0.3mm | ±1-2mm | ~3-5mm |
| 0.5m | ±0.5mm | ±1-2mm | ~5mm |
| 1.0m | ±1mm | ±2-5mm | ~8-10mm |
| 1.5m | ±1.5mm | ±4-8mm | ~12-15mm |
| 2.0m | ±2mm | ±8-15mm | ~20-30mm |
| 3.0m | ±3mm | ±15-30mm | ~40-60mm |

### Why the Discrepancy?

**Theoretical accuracy** assumes:
- Perfect calibration
- Controlled laboratory lighting
- Ideal surface texture (matte, non-reflective)
- Perpendicular viewing angle
- No ambient IR interference
- Multiple averaged measurements

**Practical accuracy** accounts for:
- Real-world lighting variations
- Surface texture issues
- Viewing angle variations
- Single-frame measurements
- Environmental IR noise
- Edge effects and occlusions

## Minimum Object Size

### Thickness Measurement

Based on project experience:

| Object Thickness | Depth-Based Detection | Recommended Method |
|-----------------|----------------------|-------------------|
| <3mm | ❌ Impossible | 2D vision only |
| 3-5mm | ❌ Unreliable | Geometric/color-based |
| 5-10mm | ⚠️ Marginal | Hybrid approach |
| 10-20mm | ✅ Possible | Depth + confirmation |
| >20mm | ✅ Reliable | Pure depth works |

### Project Example: 3-4mm Rod

```
Rod diameter: 3-4mm
Depth noise:  ±2-3mm
SNR:          ~1:1 (signal equals noise)
Result:       Cannot use depth directly
Workaround:   Geometric calculation from reference points
```

## Processing Performance

### Frame Processing Pipeline

Typical per-frame processing times on modest laptop (i5/i7):

| Operation | Time | Notes |
|-----------|------|-------|
| Frame acquisition | 5-10ms | From RealSense SDK |
| Color conversion | 2-5ms | BGR/RGB/HSV |
| Depth processing | 5-15ms | Filtering, alignment |
| Segmentation | 10-30ms | Color-based |
| Contour detection | 5-20ms | Depends on complexity |
| Measurement calculation | 1-5ms | Basic math |
| Visualization | 5-15ms | Drawing overlays |
| **Total** | **33-100ms** | **10-30 FPS effective** |

### Real-Time Performance Reality

```
Camera FPS:          30 (theoretical maximum)
Processing overhead: 10-50ms per frame
Effective FPS:       20-28 (typical)
Display lag:         40-80ms (total system latency)

Conclusion: ~25 FPS is realistic for complex applications
```

## Use Case Suitability

### ✅ Well-Suited Applications

- **Indoor robot navigation** (don't need high FPS or precision)
- **Human pose tracking** (objects are large, motion is slow)
- **Scene understanding** (spatial awareness, not precision)
- **Obstacle detection** (>10cm objects at <2m range)
- **Gesture recognition** (large motions, coarse tracking)

### ⚠️ Marginal Applications

- **Industrial inspection** (depends on tolerances)
- **Part measurement** (if parts >20mm and tolerances >5mm)
- **Quality control** (acceptable for coarse checks only)
- **Object tracking** (if objects large and slow-moving)

### ❌ Unsuitable Applications

- **Precision metrology** (need ±0.1mm accuracy)
- **Thin object measurement** (<5mm thickness)
- **High-speed tracking** (>1 m/s motion)
- **Small part inspection** (<10mm features)
- **Outdoor applications** (IR fails in sunlight)
- **Sub-millimeter measurements** (far beyond capability)

## Comparison with Alternatives

### When to Use Something Else

| Requirement | Use This Instead | Why Better |
|------------|------------------|------------|
| Sub-mm precision | Laser micrometer | 10-100x better accuracy |
| Thin objects (<5mm) | 2D calibrated vision | Depth can't resolve |
| High speed (>60 FPS real) | Industrial 2D camera | 120-240 FPS possible |
| Outdoor use | Stereo visible light | IR fails in sun |
| Long range (>3m) | LiDAR / ToF | Better range/accuracy |
| Transparent objects | Structured light | IR passes through |

## Bottom Line Recommendations

### Default Configuration
```python
RESOLUTION = (640, 480)  # Only practical choice
FRAME_RATE = 30          # Can't do better at this resolution
DEPTH_RANGE = (0.5, 1.5) # Sweet spot for accuracy
```

### Design Constraints to Accept
1. **You will be limited to ~25 FPS effective**
2. **You will be limited to 640x480 resolution**
3. **You cannot measure thin objects (<5mm) reliably**
4. **You will have ±2-5mm accuracy in practice**
5. **You need indoor, controlled lighting**

### Design Accordingly
- Don't design systems requiring high FPS + detail
- Don't design for sub-5mm precision
- Don't plan to measure thin objects with depth
- Do use hybrid approaches (color + depth + geometry)
- Do design for ±5mm tolerances
- Do use multiple measurement modalities

## Testing Recommendations

Before committing to RealSense D435:

1. **Test with YOUR objects** - Don't trust specs
2. **Test in YOUR environment** - Lighting matters
3. **Test YOUR use case** - Edge cases often fail
4. **Measure actual FPS** - Include processing time
5. **Verify accuracy** - Use calibrated reference objects

## Conclusion

The RealSense D435 is a **good general-purpose depth camera** but has **real limitations**:

- ✅ Great for coarse spatial awareness
- ✅ Good for indoor robotics
- ⚠️ Marginal for precision work
- ❌ Poor for thin objects
- ❌ Not suitable for high-speed + detail

**Know these limits before designing your system!**

---

**Last Updated:** December 2024  
**Based on:** Project observations with RealSense D435  
**Disclaimer:** Not exhaustive testing, actual performance may vary

[⬆ Back to Camera Guide](CAMERA_GUIDE.md)

