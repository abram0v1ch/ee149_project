#!/usr/bin/env python3
"""
Quick BT Connection Test
Tests the BT server-client connection without requiring the camera.
"""

import sys
import os
import time

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.bt_server import BTServer


def test_server():
    """Test BT server in interactive mode."""
    print("=" * 60)
    print("BT Connection Test - SERVER MODE")
    print("=" * 60)
    print("\nThis will start a BT server and wait for client connection.")
    print("Run 'bt_client.py' on your Mac to connect.\n")
    
    # Get VM IP for display
    import socket
    hostname = socket.gethostname()
    try:
        ip = socket.gethostbyname(hostname)
        print(f"VM Hostname: {hostname}")
        print(f"VM IP (detected): {ip}")
    except:
        print(f"VM Hostname: {hostname}")
        print("Could not detect IP automatically.")
    
    print("\nTo find your VM IP, run: hostname -I")
    print()
    
    # Create and start server
    server = BTServer(host='0.0.0.0', port=8888, device_id="TEST_DEVICE_001")
    
    # Signal counter
    signals_received = []
    signals_sent = []
    
    def handle_signal(signal: str):
        signals_received.append((signal, time.time()))
        print(f"\n>>> RECEIVED: {signal}")
        print(f"    Total received: {len(signals_received)}")
    
    server.set_signal_callback(handle_signal)
    
    if not server.start():
        print("ERROR: Failed to start server!")
        return
    
    print("\nServer started successfully!")
    print("\nWaiting for client connection...")
    print("(On Mac, run: python3 bt_client.py)\n")
    
    try:
        # Wait for connection
        while not server.is_connected():
            time.sleep(0.5)
        
        print("\n" + "=" * 60)
        print("CLIENT CONNECTED!")
        print("=" * 60)
        
        print("\nConnection test successful! ✓")
        print("\nCommands:")
        print("  'test'    - Send test signal to client")
        print("  'start'   - Send START signal")
        print("  'thresh'  - Send THRESHOLD_REACHED signal")
        print("  'status'  - Show statistics")
        print("  'quit'    - Stop server")
        
        while server.is_connected():
            cmd = input("\nServer> ").strip().lower()
            
            if cmd == 'quit':
                break
            elif cmd == 'test':
                server.send_signal("TEST_SIGNAL")
                signals_sent.append(("TEST_SIGNAL", time.time()))
            elif cmd == 'start':
                server.send_signal("START")
                signals_sent.append(("START", time.time()))
            elif cmd == 'thresh':
                server.send_signal("THRESHOLD_REACHED")
                signals_sent.append(("THRESHOLD_REACHED", time.time()))
            elif cmd == 'status':
                print(f"\n--- Connection Statistics ---")
                print(f"Status: {'CONNECTED' if server.is_connected() else 'DISCONNECTED'}")
                print(f"Signals sent: {len(signals_sent)}")
                print(f"Signals received: {len(signals_received)}")
                if signals_received:
                    print(f"\nReceived signals:")
                    for sig, ts in signals_received[-5:]:
                        print(f"  - {sig}")
                if signals_sent:
                    print(f"\nSent signals:")
                    for sig, ts in signals_sent[-5:]:
                        print(f"  - {sig}")
            elif cmd:
                print(f"Unknown command: {cmd}")
        
        if not server.is_connected():
            print("\nClient disconnected.")
    
    except KeyboardInterrupt:
        print("\n\nInterrupted by user")
    finally:
        server.stop()
        print("\nConnection test complete!")
        print(f"\nFinal statistics:")
        print(f"  Signals sent: {len(signals_sent)}")
        print(f"  Signals received: {len(signals_received)}")
        print("\n✓ If you saw 'CLIENT CONNECTED', the BT setup is working!")


if __name__ == "__main__":
    test_server()
