# FSM Length Measurement Demo - Quick Start Guide

## Overview

The `fsm_length_demo.py` script implements a Finite State Machine (FSM) for progressive object length measurement. It automatically measures an object as it increases in length, triggers at 28cm, and waits for the object to return to its initial position before repeating the cycle.

## 📹 Demonstration

### Hardware System

![Linear Motion System](../../assets/mech.png)
*Hardware: 3D-printed linear motion system with NEMA 17 stepper motors*

### FSM State Diagram

![CV FSM State Diagram](../../assets/cv_fsm.png)
*FSM Design: Computer Vision state machine controlling the measurement cycle*

### Demo Video

<video width="800" controls>
  <source src="../../assets/length_fsm_demo.mp4" type="video/mp4">
  Your browser does not support the video tag. [Download video](../../assets/length_fsm_demo.mp4)
</video>

*Video: First attempt demonstration of the FSM length measurement system in operation*

**Direct links:**
- [Demo Video](../../assets/length_fsm_demo.mp4)
- [Hardware Photo](../../assets/mech.png)
- [FSM Diagram](../../assets/cv_fsm.png)

## FSM States

```
       ┌──────────────────────────────────────────┐
       │                                          │
       ↓                                          │
   [IDLE] ────→ [CALIBRATING] ────→ [MEASURING]  │
                                         │        │
                                         ↓        │
                              [THRESHOLD_REACHED] │
                                         │        │
                                         ↓        │
                                   [RETURNING] ───┘
```

### State Descriptions

1. **IDLE** (Gray)
   - Waiting for object detection
   - Signal: OFF
   - Action: Place object in view

2. **CALIBRATING** (Yellow)
   - Establishing initial/zero position
   - Signal: CALIBRATING
   - Duration: 1 second
   - Action: Keep object steady

3. **MEASURING** (Green)
   - Actively measuring object length
   - Signal: **GO** ← Active measurement
   - Action: Increase object length progressively

4. **THRESHOLD_REACHED** (Red)
   - 28cm threshold has been reached
   - Signal: **CUT** ← Signal is cut
   - Duration: 1 second
   - Action: Automatic transition to RETURNING

5. **RETURNING** (Orange)
   - Waiting for object to return to initial position
   - Signal: RETURN
   - Action: Move object back to starting position (≤ 2cm)

## Running the Demo

### 1. Activate Virtual Environment

```bash
cd ~/ee149_project
source rsenv/bin/activate
```

### 2. Run the Script

```bash
python fsm_length_demo.py
```

### 3. Use the Demo

1. **Place object in camera view** - FSM will enter CALIBRATING
2. **Wait 1 second** - FSM automatically transitions to MEASURING (Signal: GO)
3. **Move object to increase length** - Watch the progress bar fill up
4. **Length reaches 28cm** - Signal changes to CUT, FSM enters THRESHOLD_REACHED
5. **Wait 1 second** - FSM transitions to RETURNING
6. **Move object back to start** (≤ 2cm from initial position)
7. **Cycle repeats** - FSM returns to MEASURING (Signal: GO)

## Controls

- **'q'** - Quit the application
- **'s'** - Save screenshot of current state

## Display Windows

- **FSM Demo** - Main window showing:
  - State indicator (color-coded)
  - Signal status (GO/CUT/RETURN/OFF)
  - Current length in cm
  - Threshold value (28cm)
  - Cycle count
  - Progress bar (during MEASURING/THRESHOLD_REACHED)
  
- **Object Mask** - Segmentation mask showing detected object

## Configuration

You can adjust these parameters in the script:

```python
fsm = ObjectMeasurerFSM(
    lower_object_hsv=(10, 50, 50),      # Lower HSV for object color
    upper_object_hsv=(30, 255, 255),    # Upper HSV for object color
    threshold_cm=28.0,                   # Length threshold (cm)
    calibration_threshold_cm=2.0,        # Return threshold (cm)
    min_contour_area=500                 # Minimum object size
)
```

### Adjusting for Your Object Color

If the object is not being detected properly, adjust the HSV thresholds:

- **Brown/Tan objects**: `(10, 50, 50)` to `(30, 255, 255)` ← Default
- **Red objects**: `(0, 50, 50)` to `(10, 255, 255)` or `(170, 50, 50)` to `(180, 255, 255)`
- **Green objects**: `(35, 50, 50)` to `(85, 255, 255)`
- **Blue objects**: `(100, 50, 50)` to `(130, 255, 255)`
- **Yellow objects**: `(20, 50, 50)` to `(35, 255, 255)`

Use an HSV color picker tool or adjust values while watching the "Object Mask" window.

## Typical Use Cases

### 1. Conveyor Belt Monitoring
- Object moves along conveyor
- FSM measures length as it passes
- Triggers action when threshold reached
- Resets for next object

### 2. Robotic Assembly
- Robot places part
- FSM verifies part length
- Signal triggers next assembly step
- Robot returns part to start

### 3. Quality Control
- Part enters measurement zone
- Progressive measurement during movement
- Automatic pass/fail at threshold
- Part returns for next cycle

## Troubleshooting

### Object Not Detected
- Check HSV color thresholds match your object
- Ensure good lighting
- Verify object is large enough (min_contour_area)
- Watch "Object Mask" window to see what's being detected

### FSM Stuck in IDLE
- Object might be too small or wrong color
- Adjust HSV thresholds
- Check minimum contour area setting

### Measurements Jumping/Noisy
- Measurements are smoothed with median filter
- If still noisy, increase `history_size` in the code
- Ensure stable camera mounting

### FSM Not Transitioning from RETURNING
- Object might not be returning close enough to initial position
- Increase `calibration_threshold_cm` (default: 2.0 cm)
- Check that initial calibration was performed correctly

## Example Output

```
============================================================
FSM Length Measurement Demo
============================================================

FSM States:
  1. IDLE         - Waiting for object
  2. CALIBRATING  - Establishing initial position
  3. MEASURING    - Progressive measurement (Signal: GO)
  4. THRESHOLD    - 28cm reached (Signal: CUT)
  5. RETURNING    - Return to initial position

Controls:
  'q' - Quit
  's' - Save screenshot
============================================================

Starting RealSense camera...
Camera started!
Place object in view and move it to start the FSM cycle.

[FSM] State: IDLE -> CALIBRATING
[FSM] Initial position set: 3.45 cm
[FSM] State: CALIBRATING -> MEASURING (Signal: GO)
[FSM] State: MEASURING -> THRESHOLD_REACHED (Signal: CUT)
[FSM] Threshold reached: 28.34 cm >= 28.00 cm
[FSM] State: THRESHOLD_REACHED -> RETURNING (Signal: RETURN)

[FSM] *** CYCLE 1 COMPLETE ***
[FSM] State: RETURNING -> MEASURING (Signal: GO)
...
```

## Technical Notes

- Uses Intel RealSense D435 depth camera
- Resolution: 640x480 @ 30 FPS
- Measurement accuracy: ±1-2mm (typical)
- State transitions are automatic based on measurements
- Median filtering provides robust measurements
- Color-based segmentation for object detection
- Depth-based length calculation using camera intrinsics

## Next Steps

- Integrate FSM signals with external hardware (GPIO, relays, etc.)
- Add data logging to CSV/database
- Implement network communication (send GO/CUT signals over socket)
- Add configurable threshold via command-line arguments
- Extend FSM with additional states for complex workflows

