#!/usr/bin/env python3
"""
FSM Signal Definitions
Centralized enum for all FSM control signals.
"""

from enum import Enum, auto


class FSMSignal(Enum):
    """
    Control signals for the FSM.
    
    Signal Flow:
    1. START_FORWARD:  External → FSM (Start forward movement)
    2. US_STOP_FOR:    Ultrasonic → FSM (Emergency stop forward)
    3. CV_STOP:        FSM → External (Computer vision threshold stop)
    4. START_BACK:     External → FSM (Start backward movement)
    5. US_STOP_BACK:   Ultrasonic → FSM (Stop backward, ready for next cycle)
    """
    
    # Incoming signals (from BT/external controller / CV FSM)
    START_FORWARD = "START_FORWARD"   # Start forward movement/measurement
    START_BACK = "START_BACK"         # Start backward movement
    US_STOP_FOR = "US_STOP_FOR"       # Ultrasonic stop forward (fallback)
    US_STOP_BACK = "US_STOP_BACK"     # Ultrasonic stop backward (at start)
    RESUME = "RESUME"                 # Resume motion (from CV FSM)
    PAUSE = "PAUSE"                   # Pause/hold motion (from CV FSM)
    
    # Outgoing signals (from FSM to external)
    CV_STOP = "CV_STOP"               # Computer vision threshold reached
    
    # System signals
    RESET = "RESET"                   # Reset FSM to initial state
    EMERGENCY_STOP = "EMERGENCY_STOP" # Emergency stop all
    
    @classmethod
    def from_string(cls, signal_str: str):
        """
        Convert string to FSMSignal enum.
        
        Args:
            signal_str: Signal string
            
        Returns:
            FSMSignal enum or None if invalid
        """
        try:
            return cls(signal_str)
        except ValueError:
            return None
    
    def __str__(self):
        return self.value


class FSMState(Enum):
    """
    FSM States for forward-backward motion control.
    
    State Machine:
    STP_FOR → FOR → STP_BACK → BACK → STP_FOR
    """
    
    STP_FOR = "STP_FOR"     # Stopped forward (ready to start)
    FOR = "FOR"             # Moving forward (measuring)
    STP_BACK = "STP_BACK"   # Stopped backward (ready to return)
    BACK = "BACK"           # Moving backward (returning)
    
    def __str__(self):
        return self.value


# Signal to color mapping (for visualization)
SIGNAL_COLORS = {
    FSMSignal.START_FORWARD: '\033[92m',  # Green
    FSMSignal.START_BACK: '\033[94m',     # Blue
    FSMSignal.US_STOP_FOR: '\033[93m',    # Yellow
    FSMSignal.US_STOP_BACK: '\033[96m',   # Cyan
    FSMSignal.RESUME: '\033[92m',         # Green
    FSMSignal.PAUSE: '\033[93m',          # Yellow
    FSMSignal.CV_STOP: '\033[91m',        # Red
    FSMSignal.RESET: '\033[95m',          # Magenta
    FSMSignal.EMERGENCY_STOP: '\033[91m\033[1m',  # Bold Red
}

# State to color mapping
STATE_COLORS = {
    FSMState.STP_FOR: '\033[37m',   # White (idle)
    FSMState.FOR: '\033[92m',       # Green (active forward)
    FSMState.STP_BACK: '\033[93m',  # Yellow (stopped)
    FSMState.BACK: '\033[94m',      # Blue (active backward)
}

COLOR_RESET = '\033[0m'


def print_signal(signal: FSMSignal, prefix: str = ""):
    """Print signal with color."""
    color = SIGNAL_COLORS.get(signal, '')
    print(f"{prefix}{color}{signal}{COLOR_RESET}")


def print_state(state: FSMState, prefix: str = ""):
    """Print state with color."""
    color = STATE_COLORS.get(state, '')
    print(f"{prefix}{color}{state}{COLOR_RESET}")
