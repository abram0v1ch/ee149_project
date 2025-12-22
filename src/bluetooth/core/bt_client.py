#!/usr/bin/env python3
"""
Bluetooth Client for Mac - FSM Control
Runs on the Mac and communicates with VM BT server.
Handles FSMSignal enum-based communication.
"""

import socket
import threading
import json
import time
from typing import Optional, Callable
import hashlib
# Handle imports for both direct execution and module import
try:
    from .fsm_signals import FSMSignal
except ImportError:
    import sys
    import os
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from core.fsm_signals import FSMSignal


class BTClient:
    """Bluetooth-like client for Mac-VM communication."""
    
    def __init__(self):
        """Initialize BT Client."""
        self.socket = None
        self.connected = False
        self.running = False
        self.device_hash = None
        
        # Callback for received signals
        self.on_signal_callback: Optional[Callable[[str], None]] = None
        
        # Thread for receiving
        self.receive_thread = None
    
    def connect(self, host: str, port: int = 8888, timeout: float = 10.0) -> bool:
        """
        Connect to the BT server.
        
        Args:
            host: Server IP address
            port: Server port
            timeout: Connection timeout in seconds
            
        Returns:
            True if connected successfully
        """
        # Close any existing socket
        if self.socket:
            try:
                self.socket.close()
            except:
                pass
            self.socket = None
        
        try:
            print(f"[BT Client] Connecting to {host}:{port}...")
            
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.settimeout(timeout)
            self.socket.connect((host, port))
            
            print(f"[BT Client] Connected to server")
            
            # Verify device
            if not self._verify_server():
                print(f"[BT Client] Device verification failed!")
                self.socket.close()
                self.socket = None
                return False
            
            print(f"[BT Client] Device verified! Connection established.")
            self.connected = True
            self.running = True
            
            # Start receive thread
            self.socket.settimeout(None)
            self.receive_thread = threading.Thread(target=self._receive_loop, daemon=True)
            self.receive_thread.start()
            
            return True
            
        except socket.timeout:
            print(f"[BT Client] Connection timeout after {timeout}s")
            if self.socket:
                try:
                    self.socket.close()
                except:
                    pass
                self.socket = None
            return False
        except socket.error as e:
            errno = e.errno if hasattr(e, 'errno') else None
            print(f"[BT Client] Connection failed: {e}")
            if errno == 65:  # No route to host
                print(f"[BT Client] Hint: Check firewall on VM: sudo ufw allow 8888/tcp")
                print(f"[BT Client] Hint: Verify server is running and listening on {host}:{port}")
            if self.socket:
                try:
                    self.socket.close()
                except:
                    pass
                self.socket = None
            return False
        except Exception as e:
            print(f"[BT Client] Connection failed: {e}")
            if self.socket:
                try:
                    self.socket.close()
                except:
                    pass
                self.socket = None
            return False
    
    def _verify_server(self) -> bool:
        """
        Verify the server device.
        
        Returns:
            True if device verified
        """
        try:
            print(f"[BT Client] Waiting for challenge from server...")
            # Receive challenge
            challenge = self._receive_message()
            
            if not challenge:
                print(f"[BT Client] No challenge received from server")
                return False
            
            print(f"[BT Client] Received challenge: {challenge}")
            
            if challenge.get('type') != 'challenge':
                print(f"[BT Client] Invalid challenge type: {challenge.get('type')}")
                return False
            
            device_id = challenge.get('device_id')
            device_hash = challenge.get('device_hash')
            
            print(f"[BT Client] Server Device ID: {device_id}")
            print(f"[BT Client] Server Device Hash: {device_hash}")
            
            # Store hash for verification
            self.device_hash = device_hash
            
            # Send verification response
            response = {
                'type': 'verify',
                'device_hash': device_hash
            }
            print(f"[BT Client] Sending verification response: {response}")
            if not self._send_message(response):
                print(f"[BT Client] Failed to send verification response")
                return False
            
            # Wait for confirmation
            print(f"[BT Client] Waiting for confirmation...")
            confirm = self._receive_message()
            
            if not confirm:
                print(f"[BT Client] No confirmation received")
                return False
            
            print(f"[BT Client] Received confirmation: {confirm}")
            
            if confirm.get('type') == 'confirmed' and confirm.get('status') == 'verified':
                print(f"[BT Client] Verification successful!")
                return True
            else:
                print(f"[BT Client] Invalid confirmation: type={confirm.get('type')}, status={confirm.get('status')}")
                return False
            
        except Exception as e:
            print(f"[BT Client] Verification error: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def _receive_loop(self):
        """Main receive loop (runs in thread)."""
        while self.running and self.connected:
            try:
                message = self._receive_message()
                
                if not message:
                    print(f"[BT Client] Server disconnected")
                    self.connected = False
                    break
                
                msg_type = message.get('type')
                
                if msg_type == 'signal':
                    signal_str = message.get('signal')
                    signal = FSMSignal.from_string(signal_str)
                    timestamp = message.get('timestamp', time.time())
                    
                    if signal:
                        print(f"[BT Client] Received signal: {signal.value}")
                        
                        # Call callback if registered
                        if self.on_signal_callback:
                            self.on_signal_callback(signal)
                    else:
                        print(f"[BT Client] Invalid signal received: {signal_str}")
                
                elif msg_type == 'ack':
                    signal = message.get('signal')
                    print(f"[BT Client] Acknowledged: {signal}")
                
                elif msg_type == 'pong':
                    print(f"[BT Client] Pong received")
                
            except socket.timeout:
                continue
            except Exception as e:
                if self.running:
                    print(f"[BT Client] Receive error: {e}")
                break
    
    def _send_message(self, message: dict) -> bool:
        """
        Send a message to the server.
        
        Args:
            message: Dictionary to send as JSON
            
        Returns:
            True if sent successfully
        """
        try:
            if not self.socket:
                return False
            
            data = json.dumps(message).encode('utf-8')
            length = len(data)
            
            # Send length header (4 bytes) then data
            self.socket.sendall(length.to_bytes(4, 'big'))
            self.socket.sendall(data)
            return True
            
        except Exception as e:
            print(f"[BT Client] Send error: {e}")
            return False
    
    def _receive_message(self) -> Optional[dict]:
        """
        Receive a message from the server.
        
        Returns:
            Dictionary message or None
        """
        try:
            if not self.socket:
                return None
            
            # Receive length header (4 bytes)
            length_bytes = self.socket.recv(4)
            if not length_bytes or len(length_bytes) < 4:
                return None
            
            length = int.from_bytes(length_bytes, 'big')
            
            # Receive data
            data = b''
            while len(data) < length:
                chunk = self.socket.recv(min(length - len(data), 4096))
                if not chunk:
                    return None
                data += chunk
            
            message = json.loads(data.decode('utf-8'))
            return message
            
        except Exception as e:
            print(f"[BT Client] Receive error: {e}")
            return None
    
    def send_signal(self, signal: FSMSignal) -> bool:
        """
        Send a signal to the server.
        
        Args:
            signal: FSMSignal to send
            
        Returns:
            True if sent successfully
        """
        if not self.connected:
            print(f"[BT Client] Cannot send signal - not connected")
            return False
        
        message = {
            'type': 'signal',
            'signal': signal.value,  # Convert enum to string
            'timestamp': time.time()
        }
        
        success = self._send_message(message)
        if success:
            print(f"[BT Client] Sent signal: {signal.value}")
        return success
    
    def ping(self) -> bool:
        """
        Send a ping to test connection.
        
        Returns:
            True if sent successfully
        """
        if not self.connected:
            return False
        
        message = {'type': 'ping'}
        return self._send_message(message)
    
    def set_signal_callback(self, callback: Callable[[FSMSignal], None]):
        """
        Set callback for received signals.
        
        Args:
            callback: Function to call when FSMSignal received
        """
        self.on_signal_callback = callback
    
    def is_connected(self) -> bool:
        """Check if connected to server."""
        return self.connected
    
    def disconnect(self):
        """Disconnect from server."""
        print(f"[BT Client] Disconnecting...")
        self.running = False
        self.connected = False
        
        if self.socket:
            try:
                self.socket.close()
            except:
                pass
        
        print(f"[BT Client] Disconnected")


# Example usage
if __name__ == "__main__":
    print("=" * 60)
    print("BT Client - FSM Control")
    print("=" * 60)
    
    # Get server address
    host = input("Enter VM IP address (e.g., 192.168.1.100): ").strip()
    if not host:
        print("No host provided")
        exit(1)
    
    # Create client
    client = BTClient()
    
    # Define signal handler
    def handle_signal(signal: str):
        print(f"\n>>> RECEIVED SIGNAL FROM VM: {signal}")
        
        if signal == "THRESHOLD_REACHED":
            print("    FSM has reached threshold!")
        else:
            print(f"    Status: {signal}")
    
    # Register callback
    client.set_signal_callback(handle_signal)
    
    # Connect to server
    if not client.connect(host, port=8888):
        print("Failed to connect to server")
        exit(1)
    
    try:
        print("\nClient connected. Commands:")
        print("  'start'         - Send START signal")
        print("  'cut'           - Send CUT_TO_RETURN signal")
        print("  'send <signal>' - Send custom signal")
        print("  'ping'          - Test connection")
        print("  'status'        - Show connection status")
        print("  'quit'          - Disconnect")
        
        while True:
            cmd = input("\n> ").strip()
            
            if cmd == 'quit':
                break
            elif cmd == 'start':
                client.send_signal("START")
            elif cmd == 'cut':
                client.send_signal("CUT_TO_RETURN")
            elif cmd == 'ping':
                client.ping()
            elif cmd == 'status':
                status = "CONNECTED" if client.is_connected() else "DISCONNECTED"
                print(f"Status: {status}")
            elif cmd.startswith('send '):
                signal = cmd[5:].strip()
                if signal:
                    client.send_signal(signal)
            elif cmd:
                print(f"Unknown command: {cmd}")
    
    except KeyboardInterrupt:
        print("\n\nInterrupted by user")
    finally:
        client.disconnect()
        print("Done!")
