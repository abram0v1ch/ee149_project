#!/usr/bin/env python3
"""
Bluetooth Server for VM - FSM Control
Runs on the VM and communicates with Mac BT client.
Receives control signals (START, CUT_TO_RETURN) and sends status signals (THRESHOLD_REACHED).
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


class BTServer:
    """Bluetooth-like server for VM-Mac communication."""
    
    def __init__(self, host: str = '0.0.0.0', port: int = 8888, device_id: str = "VM_FSM_001"):
        """
        Initialize BT Server.
        
        Args:
            host: Host address to bind to (0.0.0.0 for all interfaces)
            port: Port to listen on
            device_id: Unique device identifier for verification
        """
        self.host = host
        self.port = port
        self.device_id = device_id
        self.device_hash = hashlib.sha256(device_id.encode()).hexdigest()[:16]
        
        self.socket = None
        self.client_socket = None
        self.client_address = None
        self.connected = False
        self.running = False
        
        # Callback for received signals
        self.on_signal_callback: Optional[Callable[[str], None]] = None
        
        # Thread for listening
        self.listen_thread = None
        
    def start(self) -> bool:
        """
        Start the BT server and listen for connections.
        
        Returns:
            True if started successfully
        """
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.socket.bind((self.host, self.port))
            self.socket.listen(1)
            self.running = True
            
            print(f"[BT Server] Started on {self.host}:{self.port}")
            print(f"[BT Server] Device ID: {self.device_id}")
            print(f"[BT Server] Device Hash: {self.device_hash}")
            print(f"[BT Server] Waiting for client connection...")
            
            # Start listening thread
            self.listen_thread = threading.Thread(target=self._listen_loop, daemon=True)
            self.listen_thread.start()
            
            return True
            
        except Exception as e:
            print(f"[BT Server] Failed to start: {e}")
            return False
    
    def _listen_loop(self):
        """Main listening loop (runs in thread)."""
        while self.running:
            try:
                # Accept connection
                self.client_socket, self.client_address = self.socket.accept()
                print(f"[BT Server] Connection from {self.client_address}")
                
                # Verify device
                if not self._verify_client():
                    print(f"[BT Server] Device verification failed!")
                    self.client_socket.close()
                    continue
                
                print(f"[BT Server] Device verified! Connection established.")
                self.connected = True
                
                # Handle messages from this client
                self._handle_client()
                
            except Exception as e:
                if self.running:
                    print(f"[BT Server] Error in listen loop: {e}")
                break
    
    def _verify_client(self) -> bool:
        """
        Verify the connected client device.
        
        Returns:
            True if device verified
        """
        try:
            # Send challenge
            challenge = {
                'type': 'challenge',
                'device_id': self.device_id,
                'device_hash': self.device_hash
            }
            print(f"[BT Server] Sending challenge: device_id={self.device_id}, hash={self.device_hash}")
            if not self._send_message(challenge):
                print(f"[BT Server] Failed to send challenge")
                return False
            
            # Wait for response
            self.client_socket.settimeout(5.0)
            print(f"[BT Server] Waiting for verification response...")
            response = self._receive_message()
            
            if not response:
                print(f"[BT Server] No response received from client")
                return False
            
            print(f"[BT Server] Received response: {response}")
            response_type = response.get('type')
            response_hash = response.get('device_hash')
            
            if response_type == 'verify' and response_hash == self.device_hash:
                # Send confirmation
                confirm = {'type': 'confirmed', 'status': 'verified'}
                self._send_message(confirm)
                self.client_socket.settimeout(None)
                print(f"[BT Server] Verification successful!")
                return True
            else:
                print(f"[BT Server] Verification failed: type={response_type}, hash_match={response_hash == self.device_hash}")
                return False
            
        except socket.timeout:
            print(f"[BT Server] Verification timeout - client did not respond in time")
            return False
        except Exception as e:
            print(f"[BT Server] Verification error: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def _handle_client(self):
        """Handle messages from connected client."""
        while self.connected and self.running:
            try:
                message = self._receive_message()
                
                if not message:
                    print(f"[BT Server] Client disconnected")
                    self.connected = False
                    break
                
                msg_type = message.get('type')
                
                if msg_type == 'signal':
                    signal_str = message.get('signal')
                    signal = FSMSignal.from_string(signal_str)
                    
                    if signal:
                        print(f"[BT Server] Received signal: {signal.value}")
                        
                        # Call callback if registered
                        if self.on_signal_callback:
                            self.on_signal_callback(signal)
                    else:
                        print(f"[BT Server] Invalid signal received: {signal_str}")
                    
                    # Send acknowledgment (echo back the original string so
                    # clients that only know RESUME/PAUSE still work)
                    ack_signal = signal.value if signal else signal_str
                    ack = {'type': 'ack', 'signal': ack_signal}
                    self._send_message(ack)
                
                elif msg_type == 'ping':
                    # Respond to ping
                    pong = {'type': 'pong'}
                    self._send_message(pong)
                
            except socket.timeout:
                continue
            except Exception as e:
                print(f"[BT Server] Error handling client: {e}")
                self.connected = False
                break
    
    def _send_message(self, message: dict) -> bool:
        """
        Send a message to the client.
        
        Args:
            message: Dictionary to send as JSON
            
        Returns:
            True if sent successfully
        """
        try:
            if not self.client_socket:
                return False
            
            data = json.dumps(message).encode('utf-8')
            length = len(data)
            
            # Send length header (4 bytes) then data
            self.client_socket.sendall(length.to_bytes(4, 'big'))
            self.client_socket.sendall(data)
            return True
            
        except Exception as e:
            print(f"[BT Server] Send error: {e}")
            return False
    
    def _receive_message(self) -> Optional[dict]:
        """
        Receive a message from the client.
        
        Returns:
            Dictionary message or None
        """
        try:
            if not self.client_socket:
                return None
            
            # Receive length header (4 bytes)
            length_bytes = self.client_socket.recv(4)
            if not length_bytes or len(length_bytes) < 4:
                return None
            
            length = int.from_bytes(length_bytes, 'big')
            
            # Receive data
            data = b''
            while len(data) < length:
                chunk = self.client_socket.recv(min(length - len(data), 4096))
                if not chunk:
                    return None
                data += chunk
            
            message = json.loads(data.decode('utf-8'))
            return message
            
        except Exception as e:
            print(f"[BT Server] Receive error: {e}")
            return None
    
    def send_signal(self, signal) -> bool:
        """
        Send a signal to the connected client.
        
        Args:
            signal: Signal to send (FSMSignal enum or string)
            
        Returns:
            True if sent successfully
        """
        if not self.connected:
            print(f"[BT Server] Cannot send signal - not connected")
            return False
        
        # Convert FSMSignal enum to string if needed
        signal_str = signal.value if isinstance(signal, FSMSignal) else signal
        
        message = {
            'type': 'signal',
            'signal': signal_str,
            'timestamp': time.time()
        }
        
        success = self._send_message(message)
        if success:
            print(f"[BT Server] Sent signal: {signal_str}")
        return success
    
    def set_signal_callback(self, callback: Callable[[FSMSignal], None]):
        """
        Set callback for received signals.
        
        Args:
            callback: Function to call when FSMSignal received
        """
        self.on_signal_callback = callback
    
    def is_connected(self) -> bool:
        """Check if client is connected."""
        return self.connected
    
    def stop(self):
        """Stop the server."""
        print(f"[BT Server] Stopping...")
        self.running = False
        self.connected = False
        
        if self.client_socket:
            try:
                self.client_socket.close()
            except:
                pass
        
        if self.socket:
            try:
                self.socket.close()
            except:
                pass
        
        print(f"[BT Server] Stopped")


# Example usage with FSM
if __name__ == "__main__":
    print("=" * 60)
    print("BT Server - FSM Control")
    print("=" * 60)
    
    # Create server
    server = BTServer(host='0.0.0.0', port=8888, device_id="VM_FSM_001")
    
    # Define signal handler
    def handle_signal(signal: str):
        print(f"\n>>> RECEIVED SIGNAL: {signal}")
        
        if signal == "START":
            print("    Action: Start FSM measurement")
        elif signal == "CUT_TO_RETURN":
            print("    Action: Transition CUT -> RETURN")
        else:
            print(f"    Unknown signal: {signal}")
    
    # Register callback
    server.set_signal_callback(handle_signal)
    
    # Start server
    if not server.start():
        print("Failed to start server")
        exit(1)
    
    try:
        print("\nServer running. Commands:")
        print("  'send <signal>' - Send signal to client")
        print("  'status'        - Show connection status")
        print("  'quit'          - Stop server")
        
        while True:
            cmd = input("\n> ").strip()
            
            if cmd == 'quit':
                break
            elif cmd == 'status':
                status = "CONNECTED" if server.is_connected() else "DISCONNECTED"
                print(f"Status: {status}")
            elif cmd.startswith('send '):
                signal = cmd[5:].strip()
                if signal:
                    server.send_signal(signal)
            elif cmd:
                print(f"Unknown command: {cmd}")
    
    except KeyboardInterrupt:
        print("\n\nInterrupted by user")
    finally:
        server.stop()
        print("Done!")
