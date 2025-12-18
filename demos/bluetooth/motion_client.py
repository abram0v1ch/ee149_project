#!/usr/bin/env python3
"""
Motion Control Client for Mac
Send FSM control signals to VM.
"""

import sys
import os

# Add core to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'core'))

from core.bt_client import BTClient
from core.fsm_signals import FSMSignal, print_signal


def print_commands():
    """Print available commands."""
    print("\n" + "="*60)
    print("MOTION CONTROL COMMANDS")
    print("="*60)
    print("  'fwd' or '1'    - START_FORWARD")
    print("  'back' or '2'   - START_BACK")
    print("  'us_fwd'        - US_STOP_FOR (ultrasonic stop forward)")
    print("  'us_back'       - US_STOP_BACK (ultrasonic stop backward)")
    print("  'reset'         - RESET")
    print("  'estop'         - EMERGENCY_STOP")
    print("  'resume'        - RESUME (from CV)")
    print("  'pause'         - PAUSE  (from CV)")
    print("  'status'        - Show connection status")
    print("  'help'          - Show this help")
    print("  'quit'          - Disconnect and exit")
    print("="*60 + "\n")


def main():
    """Main client function."""
    print("="*70)
    print("MOTION CONTROL CLIENT")
    print("="*70)
    
    # Get VM address
    host = input("\nEnter VM IP address: ").strip()
    if not host:
        print("No host provided")
        return
    
    # Create client
    client = BTClient()
    
    # Define signal handler
    def handle_signal(signal: FSMSignal):
        print(f"\n{'='*60}")
        print_signal(signal, ">>> RECEIVED FROM VM: ")
        
        if signal == FSMSignal.PAUSE:
            print("    CV: rod length threshold reached → PAUSE motion")
            print("    FSM is now in STP_BACK state (ready to return)")
            print("    Send 'back' to start return motion on the VM side")
        elif signal == FSMSignal.RESUME:
            print("    CV: RESUME signal received (motion may continue)")
        
        print("="*60 + "\n")
    
    # Register callback
    client.set_signal_callback(handle_signal)
    
    # Connect
    print(f"\n[Client] Connecting to {host}:8888...")
    if not client.connect(host, port=8888):
        print("[Client] Failed to connect")
        return
    
    print("[Client] ✓ Connected!")
    print_commands()
    
    # Command mapping
    command_map = {
        'fwd': FSMSignal.START_FORWARD,
        '1': FSMSignal.START_FORWARD,
        'forward': FSMSignal.START_FORWARD,
        'start': FSMSignal.START_FORWARD,
        
        'back': FSMSignal.START_BACK,
        '2': FSMSignal.START_BACK,
        'backward': FSMSignal.START_BACK,
        'return': FSMSignal.START_BACK,
        
        'us_fwd': FSMSignal.US_STOP_FOR,
        'us_forward': FSMSignal.US_STOP_FOR,
        
        'us_back': FSMSignal.US_STOP_BACK,
        'us_backward': FSMSignal.US_STOP_BACK,
        
        'reset': FSMSignal.RESET,
        'r': FSMSignal.RESET,
        
        'estop': FSMSignal.EMERGENCY_STOP,
        'emergency': FSMSignal.EMERGENCY_STOP,
        # CV-style control (optional manual testing)
        'resume': FSMSignal.RESUME,
        'pause': FSMSignal.PAUSE,
    }
    
    try:
        while True:
            cmd = input("\nControl> ").strip().lower()
            
            if cmd == 'quit' or cmd == 'q':
                print("[Client] Disconnecting...")
                break
            
            elif cmd == 'help' or cmd == 'h' or cmd == '?':
                print_commands()
            
            elif cmd == 'status':
                status = "CONNECTED" if client.is_connected() else "DISCONNECTED"
                print(f"\n[Client] Status: {status}")
            
            elif cmd in command_map:
                signal = command_map[cmd]
                print_signal(signal, f"[Client] Sending: ")
                client.send_signal(signal)
            
            elif cmd:
                print(f"[Client] Unknown command: '{cmd}'")
                print("[Client] Type 'help' for available commands")
    
    except KeyboardInterrupt:
        print("\n\n[Client] Interrupted")
    finally:
        client.disconnect()
        print("[Client] Goodbye!")


if __name__ == "__main__":
    main()
