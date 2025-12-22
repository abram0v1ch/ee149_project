# Hardware Design - Linear Motion System

## Overview

This document describes the mechanical design of the linear motion system used in the EE149 project for automated rod length measurement.

## 📸 Mechanical System

![Mechanical Design](../assets/mech.png)
*Figure 1: Linear motion system with 3D-printed frame, NEMA 17 stepper motors, lead screw, and carriage assembly*

The system features a custom-built linear actuator with:
- White 3D-printed frame and base
- Two NEMA 17 stepper motors (left and right)
- Metallic lead screw for linear motion
- Carriage assembly with sensor wiring
- Integrated wiring and breadboard connections

## 🏗️ System Components

### Physical Setup

The system consists of a custom-built linear actuator designed to move a rod through the camera's field of view for automated length measurement.

### Main Components

#### 1. Frame and Base
- **Material:** White 3D-printed plastic (FDM)
- **Design:** Elongated base with integrated brackets and supports
- **Function:** Provides structural support for all components
- **Mounting:** Resting on blue workbench surface

#### 2. Stepper Motors (2x)
- **Type:** NEMA 17 stepper motors
- **Mounting:** Vertical orientation on either end of linear stage
- **Location:**
  - **Left Motor:** Mounted on left bracket of main frame
  - **Right Motor:** Mounted on right bracket, connected to lead screw
- **Wiring:** Each motor has 4 wires (red, black, blue, green)
- **Control:** Synchronized operation for precise linear motion

#### 3. Lead Screw
- **Type:** Metallic threaded rod
- **Orientation:** Horizontal, spanning between two motors
- **Support:** Supported by white 3D-printed frame
- **Function:** Converts rotational motion to linear motion

#### 4. Carriage/Nut Assembly
- **Material:** White 3D-printed component
- **Type:** Threaded nut that rides on lead screw
- **Position:** Moves linearly along the lead screw axis
- **Features:**
  - Vertical extension for mounting sensors/components
  - Wire bundle (yellow, orange, green, blue) for moving components
- **Function:** Carries the rod or measurement target through camera field of view

#### 5. Wiring System
- **Motor Wires:** 4-wire bundles (red, black, blue, green) from each motor
- **Carriage Wires:** 4-wire bundle (yellow, orange, green, blue) from moving carriage
- **Routing:** Wires bundled with green electrical tape
- **Connections:** Some wires terminated with black plastic jumper connectors
- **Breadboard:** Left motor wires connect to breadboard for control electronics

## 🔧 Mechanical Specifications

### Dimensions (Estimated)
- **Base Length:** ~300-400mm (based on typical NEMA 17 spacing)
- **Motor Size:** NEMA 17 (42mm square faceplate)
- **Lead Screw Length:** ~250-350mm (travel range)
- **Carriage Height:** ~50-80mm (with vertical extension)

### Motion Characteristics
- **Type:** Linear motion via lead screw
- **Direction:** Horizontal (left-right or forward-backward)
- **Control:** Stepper motor precision (microstepping capable)
- **Repeatability:** High (stepper motor accuracy)
- **Speed:** Variable (controlled by stepper driver)

## 🎯 Design Purpose

### Application
This linear motion system is designed to:
1. **Move rod through camera field of view** for automated measurement
2. **Enable progressive length measurement** as rod extends
3. **Provide repeatable positioning** for quality control
4. **Support FSM-based automation** with precise control

### Integration with Camera System
- **Camera Position:** Fixed, viewing the rod as it moves
- **Measurement Method:** Computer vision tracks rod length as carriage moves
- **Feedback Loop:** Camera measurements → FSM → Motor control

## 🔌 Electrical Integration

### Motor Control
- **Left Motor:** Connected to breadboard (control electronics)
- **Right Motor:** Wired to control system
- **Synchronization:** Both motors controlled together for smooth motion

### Sensor Integration
- **Carriage-mounted sensors:** 4-wire bundle suggests sensor(s) on moving carriage
- **Possible sensors:**
  - Ultrasonic distance sensor
  - Limit switches
  - Encoder feedback
  - Position sensors

### Power and Control
- **Power Supply:** Likely 12V or 24V for stepper motors
- **Control:** Stepper driver boards (possibly on breadboard)
- **Communication:** Wires suggest connection to Arduino/ESP32 or similar controller

## 🛠️ Manufacturing

### 3D Printing
- **Method:** FDM (Fused Deposition Modeling)
- **Material:** White PLA or ABS plastic
- **Components:**
  - Main frame/base
  - Motor mounting brackets
  - Carriage/nut assembly
  - Support structures

### Assembly
- **Motor Mounting:** Bolted to 3D-printed brackets
- **Lead Screw:** Supported by frame, connected to right motor
- **Carriage:** Threaded onto lead screw, moves freely
- **Wiring:** Organized with electrical tape and connectors

## 📐 Design Considerations

### Advantages
✅ **Custom Design:** Tailored to specific measurement needs  
✅ **Precise Control:** Stepper motors provide accurate positioning  
✅ **Repeatable:** High repeatability for quality control  
✅ **Modular:** 3D-printed parts allow easy modifications  
✅ **Cost-Effective:** DIY approach vs. commercial linear stages  

### Limitations
⚠️ **3D-Printed Parts:** May have lower rigidity than metal  
⚠️ **Lead Screw Backlash:** Potential for positioning error  
⚠️ **Speed Limitations:** Stepper motors have maximum speed  
⚠️ **Wear:** Plastic components may wear over time  

## 🎬 Demonstration Video

See the system in action:

<video width="800" controls>
  <source src="../assets/length_fsm_demo.mp4" type="video/mp4">
  Your browser does not support the video tag. [Download video](../assets/length_fsm_demo.mp4)
</video>

*Video: First attempt demonstration of the linear motion system operating with FSM control. Shows rod movement and automated length measurement.*

**Direct link:** [`length_fsm_demo.mp4`](../assets/length_fsm_demo.mp4)

## 📸 Visual References

- **Mechanical Design Photo:** [`assets/mech.png`](../assets/mech.png) - Detailed view of the linear motion system
- **Demonstration Video:** [`assets/length_fsm_demo.mp4`](../assets/length_fsm_demo.mp4) - System in operation

## 🔗 Related Documentation

- [CV FSM Design](CV_FSM_DESIGN.md) - State machine that controls this system
- [Architecture](ARCHITECTURE.md) - Overall system architecture
- [FSM Demo Guide](camera/FSM_DEMO_GUIDE.md) - How the FSM works
- [Hardware Integration](bluetooth/BT_HARDWARE_GUIDE.md) - Electronics integration

## 📝 Notes

### Design Evolution
This appears to be a prototype/educational project:
- Custom 3D-printed frame
- DIY assembly
- Integrated with computer vision system
- Designed for specific measurement task

### Future Improvements
Potential enhancements:
- Metal frame for increased rigidity
- Ball screw instead of lead screw (less backlash)
- Linear guides for smoother motion
- Encoder feedback for closed-loop control
- Limit switches for safety

---

**Last Updated:** December 2024  
**Design Type:** Custom 3D-printed linear actuator  
**Purpose:** Automated rod length measurement with computer vision

[⬆ Back to Documentation Index](INDEX.md)

