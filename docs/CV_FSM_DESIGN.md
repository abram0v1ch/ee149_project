# Computer Vision FSM Design

## Overview

This document describes the Computer Vision Finite State Machine (CV FSM) that controls the automated rod length measurement system.

## 🎯 State Machine Diagram

![CV FSM State Diagram](../assets/cv_fsm.png)
*Figure 1: Computer Vision Finite State Machine - Complete state diagram showing all states and transitions*

The CV FSM manages the complete measurement cycle from initialization through winding, measurement, error handling, success, and return.

### Diagram Details

The state diagram shows:
- **Inputs:** IDLE, WINDING, RETURN, ERROR (pure inputs)
- **Output:** CV (pure output signal)
- **States:** Initialize → Idle → Winding → (Error/Success) → Return → Idle
- **Error Condition:** "The chosen length is too long"

## 📊 State Definitions

### States

| State | Description | Purpose |
|-------|-------------|---------|
| **Initialize** | System startup | Prepare system for operation |
| **Idle** | Ready state | Waiting for command to start |
| **Winding** | Active measurement | Rod moving, length being measured |
| **Error** | Error condition | Measurement failed or invalid |
| **Success** | Measurement complete | Target length reached successfully |
| **Return** | Return to start | Moving back to initial position |

## 🔄 State Transitions

### Input Signals

The FSM accepts the following **pure inputs** (no side effects):
- `IDLE` - Return to idle state
- `WINDING` - Start winding/measurement
- `RETURN` - Return to start position
- `ERROR` - Error condition detected

### Output Signals

The FSM produces the following **pure output**:
- `CV` - Computer vision signal (threshold reached)

## 📈 State Flow

### Complete Cycle

```
[Start] → Initialize → Idle
                              ↓
                          WINDING
                         ↙    ↓    ↘
                      ERROR  CV   IDLE
                       ↓     ↓
                      RETURN ← Success
                         ↓
                        Idle
```

### Detailed Transitions

#### 1. Initialization
```
[Start] → Initialize → Idle
```
- System powers on
- Components initialize
- Ready for first command

#### 2. Start Measurement
```
Idle --[WINDING/]--> WINDING
```
- User/system sends `WINDING` signal
- Motor starts moving rod forward
- Camera begins tracking length
- FSM enters active measurement state

#### 3. From WINDING State

Three possible outcomes:

**a) Error Condition**
```
WINDING --[ERROR/]--> Error
```
- **Condition:** "The chosen length is too long"
- **Meaning:** Target length exceeds system capability
- **Action:** Transition to Error state
- **Error Message:** "The chosen length is too long"

**b) Success (Threshold Reached)**
```
WINDING --[CV/CV]--> Success
```
- **Condition:** Computer vision detects target length reached
- **Input:** `CV` signal from camera system
- **Output:** `CV` signal to external systems
- **Meaning:** Rod has reached desired length (e.g., 28cm)
- **Action:** Transition to Success state

**c) Manual Return to Idle**
```
WINDING --[IDLE/]--> Idle
```
- **Condition:** User/system cancels operation
- **Action:** Return to idle without completing measurement

#### 4. From Error State
```
Error --[RETURN/]--> Return
```
- **Action:** System returns rod to initial position
- **Purpose:** Reset for next attempt

#### 5. From Success State
```
Success --[RETURN/]--> Return
```
- **Action:** System returns rod to initial position
- **Purpose:** Ready for next measurement cycle

#### 6. Complete Cycle
```
Return → Idle
```
- **Action:** System ready for next measurement
- **State:** Back to Idle, cycle can repeat

## 🎬 State Descriptions

### Initialize State
- **Entry:** System startup
- **Actions:**
  - Initialize camera
  - Initialize motors
  - Calibrate position
  - Reset measurements
- **Exit:** Automatic transition to Idle

### Idle State
- **Entry:** System ready, no active operation
- **Actions:**
  - Wait for WINDING command
  - Monitor system status
  - Ready to start measurement
- **Exit:** On WINDING signal

### Winding State
- **Entry:** Measurement in progress
- **Actions:**
  - Motor moves rod forward
  - Camera continuously measures length
  - Compare current length to target
  - Monitor for errors
- **Exit Conditions:**
  - `CV` signal → Success (target reached)
  - `ERROR` signal → Error (problem detected)
  - `IDLE` signal → Idle (manual cancel)

### Error State
- **Entry:** Error condition detected
- **Error Message:** "The chosen length is too long"
- **Actions:**
  - Stop motor
  - Display error
  - Wait for RETURN command
- **Exit:** On RETURN signal

### Success State
- **Entry:** Target length reached
- **Actions:**
  - Stop motor
  - Record measurement
  - Signal completion (CV output)
  - Wait for RETURN command
- **Exit:** On RETURN signal

### Return State
- **Entry:** Returning to start position
- **Actions:**
  - Motor moves rod backward
  - Return to initial position
  - Reset measurements
- **Exit:** Automatic transition to Idle

## 🔌 Integration with Motion FSM

### Relationship

The CV FSM works in conjunction with the Motion FSM:

```
CV FSM (High-level) → Motion FSM (Low-level)
```

- **CV FSM:** Manages measurement cycle, error handling
- **Motion FSM:** Controls actual motor movements (FOR, BACK, STOP)

### Signal Mapping

| CV FSM Signal | Motion FSM Signal | Action |
|---------------|-------------------|--------|
| WINDING | START_FORWARD | Begin forward motion |
| CV (output) | CV_STOP | Threshold reached |
| RETURN | START_BACK | Begin return motion |
| ERROR | EMERGENCY_STOP | Stop all motion |
| IDLE | RESET | Reset to initial state |

## 🎯 Use Case Example

### Complete Measurement Cycle

1. **System Start**
   ```
   [Start] → Initialize → Idle
   ```
   System ready, waiting for command

2. **Start Measurement**
   ```
   User: Send WINDING signal
   Idle → WINDING
   ```
   Rod begins moving forward, camera tracking

3. **Measurement Progress**
   ```
   WINDING state:
   - Length: 5cm → 10cm → 15cm → ...
   - Camera continuously measuring
   - Comparing to target (28cm)
   ```

4. **Target Reached**
   ```
   Length reaches 28cm
   Camera: Send CV signal
   WINDING → Success
   ```
   Measurement complete, rod at target length

5. **Return to Start**
   ```
   User: Send RETURN signal
   Success → Return → Idle
   ```
   Rod returns to initial position, ready for next cycle

### Error Scenario

1. **Start Measurement**
   ```
   Idle → WINDING
   ```

2. **Error Detected**
   ```
   System detects: Target length too long
   WINDING → Error
   Error message: "The chosen length is too long"
   ```

3. **Recovery**
   ```
   User: Send RETURN signal
   Error → Return → Idle
   ```
   System resets, ready for corrected measurement

## 📹 Demonstration Video

See the CV FSM in action:

<video width="800" controls>
  <source src="../assets/length_fsm_demo.mp4" type="video/mp4">
  Your browser does not support the video tag. [Download video](../assets/length_fsm_demo.mp4)
</video>

*Video: First attempt demonstration showing the complete CV FSM state machine cycle. Demonstrates WINDING → Success → Return → Idle flow, including error handling.*

**Direct link:** [`length_fsm_demo.mp4`](../assets/length_fsm_demo.mp4)

## 🔧 Implementation Details

### Pure Functions

The FSM is designed with **pure inputs and outputs**:
- **Pure Inputs:** No side effects, just state transitions
- **Pure Output:** CV signal is deterministic based on state

### State Persistence

- States persist until explicit transition
- No automatic timeouts (except Return → Idle)
- Manual control via input signals

### Error Handling

- **Error State:** Explicit error condition
- **Error Message:** "The chosen length is too long"
- **Recovery:** RETURN signal allows reset

## 🎓 Design Principles

### Benefits of This Design

✅ **Clear States:** Each state has distinct purpose  
✅ **Explicit Transitions:** All transitions labeled and documented  
✅ **Error Handling:** Dedicated error state with message  
✅ **Cyclic Operation:** Can repeat measurements indefinitely  
✅ **Pure Functions:** Predictable, testable behavior  

### Design Patterns

- **State Machine Pattern:** Classic FSM implementation
- **Pure Functions:** Functional programming approach
- **Explicit State Transitions:** Clear control flow
- **Error Recovery:** Graceful error handling

## 📸 Visual References

- **FSM State Diagram:** [`assets/cv_fsm.png`](../assets/cv_fsm.png) - Complete state machine diagram
- **Demonstration Video:** [`assets/length_fsm_demo.mp4`](../assets/length_fsm_demo.mp4) - FSM in operation
- **Hardware Photo:** [`assets/mech.png`](../assets/mech.png) - Physical system this FSM controls

## 🔗 Related Documentation

- [Hardware Design](HARDWARE_DESIGN.md) - Mechanical system this FSM controls
- [Motion FSM](bluetooth/BT_INDEX.md) - Lower-level motion control
- [FSM Demo Guide](camera/FSM_DEMO_GUIDE.md) - How to use the FSM
- [Architecture](ARCHITECTURE.md) - Overall system architecture

## 📝 Notes

### State Machine Characteristics

- **Deterministic:** Same inputs always produce same transitions
- **Finite States:** Limited, well-defined states
- **Event-Driven:** Responds to input signals
- **Cyclic:** Can repeat measurement cycles

### Integration Points

- **Camera System:** Provides CV signal when threshold reached
- **Motor Control:** Receives commands to move rod
- **User Interface:** Sends WINDING, RETURN, IDLE signals
- **Error Detection:** System monitors for error conditions

---

**Last Updated:** December 2024  
**FSM Type:** Computer Vision Finite State Machine  
**Purpose:** Automated rod length measurement control

[⬆ Back to Documentation Index](INDEX.md)

