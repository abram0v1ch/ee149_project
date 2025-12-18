#!/usr/bin/env python3
"""
Motion Control FSM

This FSM is used to control the linear stage while **measuring the length
of the thin rod** mounted on the carriage (see demo setup):

- The rod starts flush with the white reference plate.
- The carriage moves forward so more of the rod enters the camera field of view.
- A separate CV/depth pipeline estimates the **visible rod length in cm**
  (from the white plate to the rod tip, which may be covered in wood).
- That measured length is fed into this FSM via ``update_length()``.
- When the measured length reaches a configurable threshold, the FSM
  triggers a PAUSE signal (for the external controller) and transitions
  to the backward/return phase.

The actual image/depth processing to make the rod color‑invariant is handled
outside of this file; this module just consumes the resulting length estimate.
"""

import time
from typing import Optional, Callable
from .fsm_signals import FSMState, FSMSignal, print_signal, print_state, COLOR_RESET


# Default target length of the rod (in cm) from the white reference plate
DEFAULT_ROD_LENGTH_CM: float = 28.0


class MotionFSM:
    """
    FSM for forward-backward motion control.
    
    State Machine:
    ┌─────────┐  START_FORWARD   ┌─────────┐
    │ STP_FOR │ ──────────────►  │   FOR   │
    │ (idle)  │                  │(measure)│
    └─────────┘                  └─────────┘
         ▲                            │
         │                            │ US_STOP_FOR or
         │                            │ CV_STOP (threshold)
         │                            ▼
         │                       ┌─────────┐  START_BACK   ┌─────────┐
         │                       │STP_BACK │ ──────────►   │  BACK   │
         │                       │ (stop)  │               │(return) │
         │                       └─────────┘               └─────────┘
         │                                                       │
         │                                                       │ US_STOP_BACK
         └───────────────────────────────────────────────────────┘
    """
    
    def __init__(self, 
                 threshold_cm: float = DEFAULT_ROD_LENGTH_CM,
                 signal_callback: Optional[Callable[[FSMSignal], None]] = None):
        """
        Initialize Motion FSM.
        
        Args:
            threshold_cm: Target rod length in cm at which we trigger PAUSE
                          (distance from the white reference plate to the tip).
            signal_callback: Callback for outgoing signals (e.g., PAUSE/RESUME)
        """
        self.state = FSMState.STP_FOR
        self.threshold_cm = threshold_cm
        self.signal_callback = signal_callback
        
        # Measurement data
        self.current_length_cm = 0.0
        self.max_length_cm = 0.0
        
        # Timing
        self.state_entry_time = time.time()
        self.cycle_count = 0
        
        # State history for debugging
        self.state_history = []
        
    def handle_signal(self, signal: FSMSignal) -> bool:
        """
        Handle incoming signal and update state.
        
        Args:
            signal: Incoming FSMSignal
            
        Returns:
            True if signal was handled, False if invalid for current state
        """
        old_state = self.state
        signal_handled = False
        
        print(f"\n{'='*60}")
        print_signal(signal, "[FSM] Received signal: ")
        print_state(self.state, "[FSM] Current state: ")
        
        if self.state == FSMState.STP_FOR:
            # Waiting for START_FORWARD
            if signal == FSMSignal.START_FORWARD:
                self.state = FSMState.FOR
                self.max_length_cm = 0.0
                self.current_length_cm = 0.0
                signal_handled = True
                print("[FSM] → Starting forward motion and measurement")
            
            elif signal == FSMSignal.RESET:
                # Already in initial state
                signal_handled = True
                print("[FSM] → Already in initial state")
                
        elif self.state == FSMState.FOR:
            # Moving forward, measuring
            if signal == FSMSignal.US_STOP_FOR:
                # Ultrasonic emergency stop
                self.state = FSMState.STP_BACK
                signal_handled = True
                print(f"[FSM] ⚠️  Ultrasonic emergency stop at {self.current_length_cm:.2f} cm")
            
            elif signal == FSMSignal.RESET:
                self.state = FSMState.STP_FOR
                signal_handled = True
                print("[FSM] → Reset to initial state")
            
            # Note: PAUSE is triggered internally by check_threshold()
                
        elif self.state == FSMState.STP_BACK:
            # Stopped, waiting for START_BACK
            if signal == FSMSignal.START_BACK:
                self.state = FSMState.BACK
                signal_handled = True
                print("[FSM] → Starting backward motion (returning)")
            
            elif signal == FSMSignal.RESET:
                self.state = FSMState.STP_FOR
                signal_handled = True
                print("[FSM] → Reset to initial state")
                
        elif self.state == FSMState.BACK:
            # Moving backward
            if signal == FSMSignal.RESET:
                self.state = FSMState.STP_FOR
                signal_handled = True
                print("[FSM] → Reset to initial state")
        
        # Handle global signals from any state
        if signal == FSMSignal.EMERGENCY_STOP:
            self.state = FSMState.STP_FOR
            signal_handled = True
            print("[FSM] 🛑 EMERGENCY STOP - Returning to safe state")
        elif signal == FSMSignal.US_STOP_BACK:
            # Rear ultrasonic stop means "we're back/home" regardless of
            # what the CV/measurement FSM currently thinks.
            if self.state == FSMState.BACK:
                # Normal completion of backward motion - return to idle
                print(f"[FSM] ✓ Returned to home position - Returning to STP_FOR")
            elif self.state == FSMState.FOR:
                # Back sensor hit during forward motion - this means a forward cycle completed
                # (the carriage reached the back position)
                self.cycle_count += 1
                print(f"[FSM] ✓ Forward cycle {self.cycle_count} complete (reached back sensor)")
                print(f"[FSM] ⚠️  US_STOP_BACK received in state FOR → returning to STP_FOR")
            else:
                # Safety/override path: we unexpectedly hit the back sensor
                # from some other state. Force idle.
                print(f"[FSM] ⚠️  US_STOP_BACK received in state {self.state} → forcing STP_FOR")
            self.state = FSMState.STP_FOR
            signal_handled = True
        
        # Update state entry time if changed
        if old_state != self.state:
            self.state_entry_time = time.time()
            self.state_history.append((time.time(), old_state, signal, self.state))
            
            # Increment cycle count when forward cycle completes (transition to STP_BACK)
            if old_state == FSMState.FOR and self.state == FSMState.STP_BACK:
                self.cycle_count += 1
                print(f"[FSM] ✓ Forward cycle {self.cycle_count} complete")
            
            print_state(self.state, "[FSM] New state: ")
        
        if not signal_handled:
            print(f"[FSM] ⚠️  Signal {signal} not valid for state {self.state}")
        
        print(f"{'='*60}\n")
        return signal_handled
    
    def update_length(self, length_cm: float):
        """
        Update current length measurement.
        
        Args:
            length_cm: Current measured length in cm
        """
        self.current_length_cm = length_cm
        
        # Track maximum length during forward motion
        if self.state == FSMState.FOR:
            if length_cm > self.max_length_cm:
                self.max_length_cm = length_cm
    
    def check_threshold(self) -> bool:
        """
        Check if threshold reached and trigger PAUSE if needed.
        Only active during FOR state.
        
        Returns:
            True if threshold reached and PAUSE sent
        """
        if self.state == FSMState.FOR:
            if self.current_length_cm >= self.threshold_cm:
                print(f"\n{'='*60}")
                print(f"[FSM] 🎯 THRESHOLD REACHED: {self.current_length_cm:.2f} cm >= {self.threshold_cm:.2f} cm")
                
                # Transition to STP_BACK (stop forward motion)
                self.state = FSMState.STP_BACK
                self.state_entry_time = time.time()
                
                # Send PAUSE signal to external controller (e.g., ESP32)
                if self.signal_callback:
                    print_signal(FSMSignal.PAUSE, "[FSM] Sending signal: ")
                    self.signal_callback(FSMSignal.PAUSE)
                
                print_state(self.state, "[FSM] New state: ")
                print(f"{'='*60}\n")
                return True
        
        return False
    
    def get_state(self) -> FSMState:
        """Get current state."""
        return self.state
    
    def get_status(self) -> dict:
        """
        Get FSM status dictionary.
        
        Returns:
            Dictionary with FSM status
        """
        return {
            'state': self.state.value,
            'current_length_cm': self.current_length_cm,
            'max_length_cm': self.max_length_cm,
            'threshold_cm': self.threshold_cm,
            'cycle_count': self.cycle_count,
            'state_duration_s': time.time() - self.state_entry_time
        }
    
    def print_status(self):
        """Print current FSM status."""
        status = self.get_status()
        print("\n" + "="*60)
        print("FSM STATUS")
        print("="*60)
        print_state(self.state, "State:            ")
        print(f"Length:           {status['current_length_cm']:.2f} cm")
        print(f"Max Length:       {status['max_length_cm']:.2f} cm")
        print(f"Threshold:        {status['threshold_cm']:.2f} cm")
        print(f"Cycle Count:      {status['cycle_count']}")
        print(f"State Duration:   {status['state_duration_s']:.1f} s")
        print("="*60 + "\n")
    
    def get_state_diagram(self) -> str:
        """Get ASCII art state diagram."""
        return """
╔════════════════════════════════════════════════════════════════╗
║                   MOTION CONTROL FSM                           ║
╚════════════════════════════════════════════════════════════════╝

  ┌──────────────┐                                               
  │   STP_FOR    │  START_FORWARD                                
  │   (Ready)    │ ──────────────►  ┌──────────────┐            
  │              │                  │     FOR      │            
  └──────────────┘                  │  (Measuring) │            
         ▲                          └──────────────┘            
         │                                  │                    
         │                                  │ US_STOP_FOR or     
         │                                  │ PAUSE (≥target length)    
         │                                  ▼                    
         │                          ┌──────────────┐  START_BACK
         │                          │  STP_BACK    │ ─────────► 
         │                          │  (Stopped)   │            
         │                          └──────────────┘            
         │                                                  ┌──────────────┐
         │                                                  │     BACK     │
         │                                                  │  (Returning) │
         │                                                  └──────────────┘
         │                                                         │
         │                                      US_STOP_BACK      │
         └─────────────────────────────────────────────────────────┘

Signals:
  → START_FORWARD : Start forward motion
  → US_STOP_FOR   : Ultrasonic stop (emergency)
  → PAUSE         : Vision threshold reached (sent outward)
  → START_BACK    : Start return motion
  → US_STOP_BACK  : Back at start position
"""
