# System Architecture

## Overview

This document explains the architecture of the EE149 project, particularly the VM-to-Mac communication setup.

## 🏗️ System Architecture

### Hardware Setup

```
┌─────────────────────────────────────────────────────────────┐
│                    Physical Setup                            │
└─────────────────────────────────────────────────────────────┘

    ┌──────────────────┐
    │  RealSense D435  │ 
    │  Depth Camera    │
    └────────┬─────────┘
             │ USB 3.0
             ▼
    ┌──────────────────┐         ┌──────────────────┐
    │   Linux VM       │◄───────►│   Mac Laptop     │
    │   (Ubuntu)       │  TCP/IP │   (Control)      │
    │                  │  :8888  │                  │
    │ • Camera driver  │         │ • Control UI     │
    │ • FSM logic      │         │ • Send commands  │
    │ • Processing     │         │ • Monitor status │
    └──────────────────┘         └──────────────────┘
         Server                        Client
```

### Why This Setup?

#### Problem
1. **RealSense D435 camera** requires USB connection
2. **USB drivers** work best on Linux (VM in this case)
3. **Control interface** wanted on Mac laptop (separate machine)
4. **Cannot use actual Bluetooth** - need bidirectional high-bandwidth communication

#### Solution: TCP Bridge
- VM runs camera and FSM server
- Mac runs control client
- Communicate via TCP/IP over local network
- Port 8888 (configurable)
- JSON message protocol

## 🔄 Communication Flow

### Normal Operation Cycle

```
1. SETUP PHASE
   Mac → VM: Connect to VM_IP:8888
   VM → Mac: Connection established, FSM state: STP_FOR

2. START FORWARD
   Mac → VM: {"signal": "START_FORWARD"}
   VM → Mac: {"state": "FOR", "status": "moving"}
   VM: Camera measures object length continuously

3. THRESHOLD REACHED
   VM: Length >= 28cm detected
   VM → Mac: {"signal": "CV_STOP", "length": 28.2}
   VM: FSM transitions STP_FOR → STP_BACK

4. RETURN
   Mac → VM: {"signal": "START_BACK"}
   VM → Mac: {"state": "BACK", "status": "returning"}
   
5. COMPLETE CYCLE
   Mac → VM: {"signal": "US_STOP_BACK"}
   VM → Mac: {"state": "STP_FOR", "status": "ready"}
   Ready for next cycle
```

### Message Format

#### Command Messages (Mac → VM)
```json
{
  "signal": "START_FORWARD",
  "timestamp": 1234567890.123
}
```

#### Status Messages (VM → Mac)
```json
{
  "state": "FOR",
  "length_cm": 15.3,
  "timestamp": 1234567890.456,
  "cycle_count": 5
}
```

## 🌐 Network Architecture

### TCP Server (VM Side)

**Location:** `src/bluetooth/core/bt_server.py`

**Responsibilities:**
- Listen on 0.0.0.0:8888
- Accept connections from Mac client
- Receive control signals
- Send FSM state updates
- Handle disconnections gracefully

**Key Features:**
- Non-blocking I/O
- JSON message protocol
- Device ID verification
- Connection state management

### TCP Client (Mac Side)

**Location:** `src/bluetooth/core/bt_client.py`

**Responsibilities:**
- Connect to VM IP:8888
- Send control commands
- Receive state updates
- Display status to user
- Reconnect on disconnection

**Key Features:**
- Interactive command prompt
- Automatic reconnection
- Status display
- Command history

## 📡 Why "Bluetooth" Naming?

### Historical Context

The project was originally designed with actual Bluetooth communication:
- Arduino/ESP32 with HC-05 Bluetooth modules
- Direct Bluetooth pairing
- Serial-over-Bluetooth protocol

### Evolution to TCP

**Why the change:**
1. VM can't directly access Mac's Bluetooth
2. Network communication more reliable
3. Easier debugging (can use netcat, telnet)
4. No Bluetooth pairing hassles
5. Works across VLANs/subnets

**Legacy naming:**
- Modules still called `bt_server.py`, `bt_client.py`
- Documentation refers to "Bluetooth system"
- Actually uses TCP/IP sockets
- **Name is historical, not technical**

## 🔧 Alternative Setups

### Option 1: Single Machine
```
┌─────────────────────────┐
│    Single Computer      │
│                         │
│  ┌──────────────────┐  │
│  │  RealSense D435  │  │
│  └────────┬─────────┘  │
│           │ USB         │
│  ┌────────▼─────────┐  │
│  │  Python Process  │  │
│  │  • Camera        │  │
│  │  • FSM           │  │
│  │  • Control       │  │
│  └──────────────────┘  │
└─────────────────────────┘
```
**Simpler but:**
- Need Linux for camera drivers
- No remote control
- Less flexible

### Option 2: Actual Bluetooth
```
┌──────────────┐        ┌──────────────┐
│  Arduino/    │ BLE/   │  Computer    │
│  ESP32       │ HC-05  │  with        │
│  + Sensors   │◄──────►│  RealSense   │
└──────────────┘        └──────────────┘
```
**Hardware-based:**
- Real Bluetooth communication
- See `hardware/` and `examples/arduino/`
- More complex setup
- Limited bandwidth

### Option 3: ROS (Robot Operating System)
```
Multiple machines communicate via ROS topics
- More overhead
- Industry standard for robotics
- Overkill for this project
```

## 🔒 Security Considerations

### Current Setup (Lab Use)
- **No encryption** - plain TCP
- **No authentication** - anyone can connect
- **Local network only** - 0.0.0.0:8888
- **Device ID check** - basic verification

### Why This Is Acceptable
- Lab environment, trusted network
- Focus on functionality, not security
- Easy to debug with Wireshark/tcpdump

### For Production Use Would Need
- TLS/SSL encryption
- Authentication tokens
- Rate limiting
- Input validation
- Firewall rules

## 🐛 Debugging Tips

### Check Connection
```bash
# On Mac, test if VM is reachable
ping <VM_IP>
telnet <VM_IP> 8888

# On VM, check if server is listening
netstat -tlnp | grep 8888
ss -tlnp | grep 8888
```

### Monitor Traffic
```bash
# On either machine
sudo tcpdump -i any port 8888 -A
```

### Common Issues

**Cannot connect:**
- Check VM IP address: `ip addr` or `ifconfig`
- Check firewall: `sudo ufw status`
- Verify server is running: `ps aux | grep motion_fsm_demo`

**Frequent disconnections:**
- Check network stability
- Increase timeout values
- Check for duplicate connections

**Slow response:**
- Check network latency: `ping <VM_IP>`
- Verify VM has sufficient resources
- Check camera FPS (if low, processing is slow)

## 📊 Performance Characteristics

### Network Latency
- **Typical:** 5-20ms on local network
- **Acceptable:** <100ms
- **Problem:** >200ms (too laggy)

### Message Rate
- **Control commands:** ~1-10 per second
- **Status updates:** ~10-30 per second
- **Bandwidth:** <1 KB/s (very light)

### Total System Latency
```
User input → Mac client → Network → VM server → FSM → Camera → Processing
    5ms        2ms         10ms      2ms       5ms    33ms     20ms
                                                              
                            Total: ~77ms typical
```

## 🎓 Lessons Learned

### What Worked Well
✅ TCP more reliable than actual Bluetooth  
✅ JSON easy to debug and extend  
✅ Network separation allows flexible deployment  
✅ Simple protocol easy to implement  

### What Could Be Better
⚠️ No encryption (acceptable for lab)  
⚠️ No robust error recovery  
⚠️ Naming confusing (BT vs TCP)  
⚠️ Port hardcoded in many places  

### Recommendations for Future
1. Use consistent naming (tcp_server.py, not bt_server.py)
2. Add configuration file for IP/port
3. Implement reconnection logic
4. Add message sequence numbers
5. Consider switching to ROS if project grows

## 📚 Related Documentation

- [Bluetooth System Guide](bluetooth/BT_INDEX.md) - Overall BT system docs
- [BT Setup README](bluetooth/BT_SETUP_README.md) - Setup instructions
- [Known Issues](KNOWN_ISSUES.md) - Troubleshooting
- [Quick Reference](../QUICK_REFERENCE.md) - Commands

---

**Last Updated:** December 2024  
**Architecture:** VM (Linux) + Mac via TCP/IP  
**Why:** Camera on VM, control from Mac, network bridge

[⬆ Back to Documentation Index](INDEX.md)

