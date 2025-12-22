#!/usr/bin/env python3
"""
Bluetooth Hardware Bridge for Mac
Connects a real BT device (button/module) to the VM FSM control system.

Supports:
1. BT Serial Modules (HC-05, HC-06, etc.) - via serial port
2. BT Keyboards/Buttons - via keyboard input
3. Generic BT devices - via pybluez

This script runs on Mac and bridges between:
- Physical BT device → bt_client.py → VM FSM
- VM FSM → bt_client.py → Physical BT device (LED/feedback)
"""

import sys
import time
import threading
from typing import Optional, Callable
import json

# Import the BT client (same directory)
from bt_client import BTClient


class BTHardwareBridge:
    """Bridge between hardware BT device and VM FSM."""
    
    def __init__(self, vm_host: str, vm_port: int = 8888):
        """
        Initialize BT hardware bridge.
        
        Args:
            vm_host: VM IP address
            vm_port: VM server port
        """
        self.vm_host = vm_host
        self.vm_port = vm_port
        
        self.client = BTClient()
        self.running = False
        
        # Button mapping
        self.button_map = {
            '1': 'START',
            '2': 'CUT_TO_RETURN',
            's': 'START',
            'c': 'CUT_TO_RETURN',
            'r': 'RETURN',
            'p': 'PAUSE',
        }
        
        # Callbacks for hardware feedback
        self.on_threshold_callback: Optional[Callable] = None
        
    def connect_to_vm(self) -> bool:
        """
        Connect to VM FSM server.
        
        Returns:
            True if connected successfully
        """
        print(f"[Bridge] Connecting to VM at {self.vm_host}:{self.vm_port}...")
        
        if self.client.connect(self.vm_host, self.vm_port):
            print("[Bridge] ✓ Connected to VM FSM")
            
            # Set up signal handler
            self.client.set_signal_callback(self._handle_vm_signal)
            self.running = True
            return True
        else:
            print("[Bridge] ✗ Failed to connect to VM")
            return False
    
    def _handle_vm_signal(self, signal: str):
        """
        Handle signals received from VM.
        
        Args:
            signal: Signal from VM (e.g., THRESHOLD_REACHED)
        """
        print(f"\n[Bridge] <<<< VM Signal: {signal}")
        
        if signal == "THRESHOLD_REACHED":
            print("[Bridge] 🔴 THRESHOLD REACHED - FSM at 28cm!")
            if self.on_threshold_callback:
                self.on_threshold_callback()
        
        # Add more signal handlers as needed
    
    def send_to_vm(self, signal: str) -> bool:
        """
        Send signal to VM.
        
        Args:
            signal: Signal to send
            
        Returns:
            True if sent successfully
        """
        print(f"[Bridge] >>>> Sending to VM: {signal}")
        return self.client.send_signal(signal)
    
    def set_threshold_callback(self, callback: Callable):
        """Set callback for threshold reached events."""
        self.on_threshold_callback = callback
    
    def disconnect(self):
        """Disconnect from VM."""
        self.running = False
        self.client.disconnect()
        print("[Bridge] Disconnected")


class BTSerialBridge(BTHardwareBridge):
    """Bridge for BT Serial modules (HC-05, HC-06, etc.)."""
    
    def __init__(self, vm_host: str, serial_port: str, baudrate: int = 9600):
        """
        Initialize BT serial bridge.
        
        Args:
            vm_host: VM IP address
            serial_port: Serial port for BT module (e.g., /dev/tty.HC-05-DevB)
            baudrate: Baud rate (default 9600)
        """
        super().__init__(vm_host)
        self.serial_port = serial_port
        self.baudrate = baudrate
        self.serial = None
        self.read_thread = None
        
    def start_serial(self) -> bool:
        """
        Start serial communication with BT module.
        
        Returns:
            True if started successfully
        """
        try:
            import serial
            self.serial = serial.Serial(self.serial_port, self.baudrate, timeout=1)
            print(f"[Bridge] ✓ Serial port opened: {self.serial_port}")
            
            # Start reading thread
            self.read_thread = threading.Thread(target=self._serial_read_loop, daemon=True)
            self.read_thread.start()
            
            return True
            
        except ImportError:
            print("[Bridge] ✗ pyserial not installed. Install with: pip install pyserial")
            return False
        except Exception as e:
            print(f"[Bridge] ✗ Failed to open serial port: {e}")
            return False
    
    def _serial_read_loop(self):
        """Read from serial port and send to VM."""
        print("[Bridge] Serial read loop started")
        
        while self.running and self.serial:
            try:
                if self.serial.in_waiting > 0:
                    line = self.serial.readline().decode('utf-8').strip()
                    
                    if line:
                        print(f"[Bridge] Serial RX: {line}")
                        
                        # Parse command from BT module
                        # Expected format: "BTN1", "BTN2", "START", "CUT", etc.
                        signal = self._parse_serial_command(line)
                        
                        if signal:
                            self.send_to_vm(signal)
                
                time.sleep(0.01)
                
            except Exception as e:
                print(f"[Bridge] Serial read error: {e}")
                break
    
    def _parse_serial_command(self, cmd: str) -> Optional[str]:
        """
        Parse serial command from BT device.
        
        Args:
            cmd: Command string from BT module
            
        Returns:
            FSM signal or None
        """
        cmd = cmd.upper().strip()
        
        # Button mappings
        mapping = {
            'BTN1': 'START',
            'BTN2': 'CUT_TO_RETURN',
            'BUTTON1': 'START',
            'BUTTON2': 'CUT_TO_RETURN',
            'START': 'START',
            'CUT': 'CUT_TO_RETURN',
            'RETURN': 'CUT_TO_RETURN',
            '1': 'START',
            '2': 'CUT_TO_RETURN',
        }
        
        return mapping.get(cmd)
    
    def send_to_serial(self, message: str):
        """Send message to BT module."""
        if self.serial and self.serial.is_open:
            try:
                self.serial.write(f"{message}\n".encode('utf-8'))
                print(f"[Bridge] Serial TX: {message}")
            except Exception as e:
                print(f"[Bridge] Serial write error: {e}")
    
    def _handle_vm_signal(self, signal: str):
        """Handle VM signals and send to serial device."""
        super()._handle_vm_signal(signal)
        
        # Send to serial device for LED/feedback
        if signal == "THRESHOLD_REACHED":
            self.send_to_serial("LED_ON")  # Turn on LED on BT device
        elif signal == "GO":
            self.send_to_serial("LED_BLINK")  # Blink LED
    
    def disconnect(self):
        """Disconnect from VM and close serial port."""
        super().disconnect()
        if self.serial:
            try:
                self.serial.close()
            except:
                pass


class BTKeyboardBridge(BTHardwareBridge):
    """Bridge for BT keyboards or button devices that act as keyboards."""
    
    def start_keyboard_listener(self):
        """Start listening for keyboard input from BT device."""
        print("[Bridge] Keyboard listener started")
        print("\nButton Mappings:")
        print("  '1' or 's' - Send START")
        print("  '2' or 'c' - Send CUT_TO_RETURN")
        print("  'p' - Send PAUSE")
        print("  'q' - Quit")
        print("\nPress buttons on your BT keyboard/controller...")
        
        try:
            while self.running:
                key = input("\nBT Button> ").strip().lower()
                
                if key == 'q':
                    print("[Bridge] Quitting...")
                    break
                elif key in self.button_map:
                    signal = self.button_map[key]
                    self.send_to_vm(signal)
                elif key:
                    print(f"[Bridge] Unknown button: {key}")
        
        except KeyboardInterrupt:
            print("\n[Bridge] Interrupted")


def list_serial_ports():
    """List available serial ports (for BT modules)."""
    try:
        import serial.tools.list_ports
        ports = serial.tools.list_ports.comports()
        
        if not ports:
            print("No serial ports found")
            return []
        
        print("\nAvailable Serial Ports:")
        for i, port in enumerate(ports):
            print(f"  {i+1}. {port.device}")
            print(f"     Description: {port.description}")
            if port.hwid:
                print(f"     Hardware ID: {port.hwid}")
        
        return [port.device for port in ports]
        
    except ImportError:
        print("pyserial not installed. Install with: pip install pyserial")
        return []


def main():
    """Main function for BT hardware bridge."""
    print("=" * 70)
    print("Bluetooth Hardware Bridge - Mac to VM FSM")
    print("=" * 70)
    
    # Get VM address
    print("\n[Step 1] VM Connection")
    vm_host = input("Enter VM IP address: ").strip()
    if not vm_host:
        print("No VM address provided")
        return
    
    # Choose BT device type
    print("\n[Step 2] Choose BT Device Type:")
    print("  1. BT Serial Module (HC-05, HC-06, etc.)")
    print("  2. BT Keyboard/Button (shows as keyboard)")
    print("  3. Manual Control (keyboard input)")
    
    choice = input("\nChoice (1-3): ").strip()
    
    bridge = None
    
    if choice == '1':
        # BT Serial Module
        print("\n[BT Serial Module Setup]")
        ports = list_serial_ports()
        
        if not ports:
            print("\nNo serial ports found. Make sure your BT module is paired and connected.")
            print("\nOn Mac, BT serial devices usually appear as:")
            print("  /dev/tty.HC-05-DevB")
            print("  /dev/tty.HC-06-DevB")
            print("  /dev/cu.HC-05-DevB")
            print("\nYou can also check: ls /dev/tty.* | grep -i bluetooth")
            serial_port = input("\nEnter serial port path: ").strip()
        else:
            port_num = input(f"\nSelect port (1-{len(ports)}): ").strip()
            try:
                serial_port = ports[int(port_num) - 1]
            except:
                print("Invalid selection")
                return
        
        baudrate = input("Baudrate (default 9600): ").strip()
        baudrate = int(baudrate) if baudrate else 9600
        
        # Create serial bridge
        bridge = BTSerialBridge(vm_host, serial_port, baudrate)
        
        # Connect to VM
        if not bridge.connect_to_vm():
            return
        
        # Start serial
        if not bridge.start_serial():
            return
        
        print("\n" + "=" * 70)
        print("✓ Bridge Active - BT Serial Module ↔ VM FSM")
        print("=" * 70)
        print("\nSend commands from your BT device:")
        print("  'BTN1' or '1' → START")
        print("  'BTN2' or '2' → CUT_TO_RETURN")
        print("\nPress Ctrl+C to stop")
        
        try:
            while bridge.running:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\n\nStopping bridge...")
    
    elif choice == '2' or choice == '3':
        # Keyboard-based BT device
        bridge = BTKeyboardBridge(vm_host)
        
        # Connect to VM
        if not bridge.connect_to_vm():
            return
        
        print("\n" + "=" * 70)
        print("✓ Bridge Active - BT Keyboard ↔ VM FSM")
        print("=" * 70)
        
        # Start keyboard listener
        bridge.start_keyboard_listener()
    
    else:
        print("Invalid choice")
        return
    
    # Cleanup
    if bridge:
        bridge.disconnect()
    
    print("\nBridge stopped.")


if __name__ == "__main__":
    main()
