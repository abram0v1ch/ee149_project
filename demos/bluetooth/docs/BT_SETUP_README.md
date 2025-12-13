# Bluetooth Communication Setup for FSM Control

This guide explains how to set up Bluetooth-like communication between your VM (running the FSM) and your Mac (with the BT controller).

## Overview

The system uses TCP socket communication to simulate Bluetooth messaging between machines:

- **VM (Server)**: Runs the FSM and BT server (`bt_server.py` or `fsm_bt_integrated.py`)
- **Mac (Client)**: Runs the BT client (`bt_client.py`) to send control signals

### Communication Protocol

**Signals from Mac → VM:**
- `START` - Start FSM measurement cycle
- `CUT_TO_RETURN` - Force transition from THRESHOLD_REACHED state to RETURNING state

**Signals from VM → Mac:**
- `THRESHOLD_REACHED` - Sent when object length reaches 28cm threshold

## Setup Instructions

### 1. Network Configuration

#### Option A: VM with Bridged Network (Recommended)
Your VM needs to be accessible from the Mac via network.

1. Configure your VM with **Bridged Networking** (not NAT)
2. Get the VM's IP address:
   ```bash
   # On VM (Linux)
   ip addr show | grep "inet "
   # or
   hostname -I
   ```

#### Option B: Port Forwarding (if using NAT)
If you must use NAT networking:

1. Set up port forwarding in your VM settings:
   - Host: `localhost:8888`
   - Guest: `<VM_IP>:8888`
2. On Mac, connect to `localhost` instead of VM IP

### 2. VM Setup (Server Side)

#### Install Dependencies
```bash
cd /home/ee149/ee149_project/demos/bluetooth
# Already have pyrealsense2, opencv, numpy installed
```

#### Run FSM with BT Integration
```bash
# Run the integrated FSM with BT control
python3 fsm_bt_integrated.py
```

When prompted:
- **Enable Bluetooth control? (y/n):** Type `y` and press Enter

The server will:
1. Start BT server on port 8888
2. Display Device ID and Hash for verification
3. Wait for Mac client connection
4. Wait for camera frames and BT START signal

#### Alternative: Test BT Server Only
```bash
# Test BT server without FSM
python3 bt_server.py
```

### 3. Mac Setup (Client Side)

#### Copy Client Script to Mac
Transfer `bt_client.py` to your Mac:

```bash
# On Mac, use scp to copy from VM
scp ee149@<VM_IP>:/home/ee149/ee149_project/demos/bluetooth/bt_client.py ~/bt_client.py
```

Or copy the file manually.

#### Run Client on Mac
```bash
cd ~
python3 bt_client.py
```

When prompted:
- **Enter VM IP address:** Type the VM's IP (e.g., `192.168.1.100`)

The client will:
1. Connect to VM BT server
2. Verify device using hash
3. Present command interface

### 4. Usage

#### Mac Client Commands

Once connected, you can use these commands:

```
> start              # Send START signal to begin FSM
> cut                # Send CUT_TO_RETURN signal
> ping               # Test connection
> status             # Show connection status
> send <signal>      # Send custom signal
> quit               # Disconnect
```

#### Example Workflow

1. **Start the VM server:**
   ```bash
   # On VM
   python3 fsm_bt_integrated.py
   # Choose 'y' for BT
   ```

2. **Connect from Mac:**
   ```bash
   # On Mac
   python3 bt_client.py
   # Enter VM IP: 192.168.1.100
   ```

3. **Verify Connection:**
   ```
   > status
   Status: CONNECTED
   ```

4. **Control the FSM:**
   ```
   > start              # FSM begins measuring
   # (Place object in camera view)
   # (FSM measures until 28cm)
   # VM sends: THRESHOLD_REACHED
   > cut                # Transition to RETURN state
   # (Move object back to start)
   # FSM completes cycle
   ```

## Architecture Details

### Security & Verification

1. **Device Hash**: SHA-256 hash of device ID (truncated to 16 chars)
2. **Challenge-Response**: Server sends challenge, client must respond with correct hash
3. **Connection Confirmation**: Both sides confirm successful verification

### Message Protocol

Messages are JSON objects with length-prefixed frames:

```
[4-byte length header][JSON data]
```

Example message types:
```json
{
  "type": "signal",
  "signal": "START",
  "timestamp": 1234567890.123
}
```

### FSM State Machine with BT Control

```
IDLE
  ↓ (BT START + object detected)
CALIBRATING
  ↓ (1 second elapsed)
MEASURING (Signal: GO)
  ↓ (length >= 28cm)
THRESHOLD_REACHED (Signal: CUT) → [Sends BT: THRESHOLD_REACHED]
  ↓ (BT CUT_TO_RETURN received)
RETURNING (Signal: RETURN)
  ↓ (back to start position)
MEASURING (cycle repeats)
```

## Troubleshooting

### Connection Issues

**VM Server won't start:**
```bash
# Check if port is already in use
netstat -tuln | grep 8888

# Kill existing process if needed
sudo fuser -k 8888/tcp
```

**Mac can't connect to VM:**
```bash
# Test network connectivity
ping <VM_IP>

# Test if port is accessible
nc -zv <VM_IP> 8888

# Check firewall on VM
sudo ufw status
# If blocking, allow port:
sudo ufw allow 8888/tcp
```

### Verification Failed

- Ensure both scripts are the same version
- Check that Device ID matches on both sides
- Try restarting both server and client

### FSM Not Starting

- Ensure you sent `START` signal from Mac
- Check that object is visible in camera view
- Verify BT status shows "CONNECTED" on FSM display

## Advanced Usage

### Customize Device ID

Edit the device ID for security:

```python
# In bt_server.py or fsm_bt_integrated.py
bt_server = BTServer(
    host='0.0.0.0',
    port=8888,
    device_id="MY_CUSTOM_DEVICE_ID"  # Change this
)
```

### Change Port

```python
# Server
bt_server = BTServer(host='0.0.0.0', port=9999)

# Client
client.connect(host, port=9999)
```

### Add Custom Signals

You can add custom signals in the FSM:

```python
def handle_bt_signal(self, signal: str):
    if signal == "PAUSE":
        # Implement pause logic
        pass
    elif signal == "RESUME":
        # Implement resume logic
        pass
```

## File Reference

- `bt_server.py` - BT server implementation (standalone)
- `bt_client.py` - BT client implementation (for Mac)
- `fsm_bt_integrated.py` - FSM with integrated BT control
- `fsm_length_demo.py` - Original FSM without BT (standalone)

## Testing Without Camera

To test BT communication without the RealSense camera:

```bash
# On VM - test server only
python3 bt_server.py

# On Mac - test client
python3 bt_client.py
```

Use the interactive commands to send signals back and forth.

## Notes

- Default port: `8888`
- Default device ID: `VM_FSM_001`
- Connection timeout: 10 seconds
- Messages are automatically framed with length headers
- Server supports only one client at a time
- Threads handle concurrent send/receive operations

## Support

For issues or questions:
1. Check VM IP with `hostname -I`
2. Verify network connectivity with `ping`
3. Check firewall settings
4. Review console output for error messages
