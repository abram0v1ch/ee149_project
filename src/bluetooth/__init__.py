"""Bluetooth Control System

This package provides Bluetooth and BLE communication tools for motion control:
- Core FSM modules for state-based motion control
- BLE utilities for device discovery and communication
- Motion control demos with computer vision integration

Subpackages:
    core: Core FSM and Bluetooth server/client modules
    utils: BLE scanning and UART communication utilities
"""

from .core.fsm_signals import FSMSignal, FSMState
from .core.motion_fsm import MotionFSM

__all__ = ['FSMSignal', 'FSMState', 'MotionFSM']

