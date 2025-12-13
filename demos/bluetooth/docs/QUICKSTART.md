# Quick Start Guide - BT Communication for FSM

## 🚀 Quick Setup (5 minutes)

### Step 1: Get VM IP Address
On your VM, run:
```bash
hostname -I
```
Note the IP address (e.g., `192.168.1.100`)

### Step 2: Start Server on VM
```bash
cd /home/ee149/ee149_project/demos/bluetooth
python3 fsm_bt_integrated.py
```
- When prompted "Enable Bluetooth control? (y/n):" type `y`
- Server will start and wait for connection

### Step 3: Copy Client to Mac
On your Mac:
```bash
scp ee149@<VM_IP>:/home/ee149/ee149_project/demos/bluetooth/bt_client.py ~/bt_client.py
```

### Step 4: Connect from Mac
On your Mac:
```bash
cd ~
python3 bt_client.py
```
- Enter VM IP when prompted
- Wait for connection and verification

### Step 5: Control FSM from Mac
```
> start              # Start FSM measurement
> cut                # Transition from CUT to RETURN
> status             # Check connection
> quit               # Disconnect
```

## 📊 FSM Control Flow

```
Mac: Send "START" → VM: FSM starts measuring
VM: Object reaches 28cm → VM: Send "THRESHOLD_REACHED" → Mac
Mac: Send "CUT_TO_RETURN" → VM: FSM transitions to RETURN state
VM: Object returns to start → VM: FSM restarts cycle
```

## 🧪 Test Connection (Without Camera)

### On VM:
```bash
python3 test_bt_connection.py
```

### On Mac:
```bash
python3 bt_client.py
```
Then enter VM IP and test with commands.

## 🔧 Troubleshooting

### Can't connect from Mac?
```bash
# On VM - check firewall
sudo ufw allow 8888/tcp

# On Mac - test connectivity
ping <VM_IP>
nc -zv <VM_IP> 8888
```

### VM Port already in use?
```bash
# Kill existing process
sudo fuser -k 8888/tcp
```

### Wrong IP?
```bash
# On VM - show all IPs
ip addr show | grep "inet "
```

## 📁 File Overview

| File | Purpose | Runs On |
|------|---------|---------|
| `fsm_bt_integrated.py` | FSM with BT control | VM |
| `bt_server.py` | BT server (standalone) | VM |
| `bt_client.py` | BT client | Mac |
| `test_bt_connection.py` | Connection test | VM |
| `BT_SETUP_README.md` | Full documentation | - |

## 💡 Key Signals

| Signal | Direction | When |
|--------|-----------|------|
| `START` | Mac → VM | Start FSM measurement |
| `CUT_TO_RETURN` | Mac → VM | Transition CUT → RETURN |
| `THRESHOLD_REACHED` | VM → Mac | 28cm threshold reached |

## ⚡ Quick Commands Reference

### Mac Client Commands
- `start` - Start FSM
- `cut` - Send CUT_TO_RETURN
- `ping` - Test connection
- `status` - Show status
- `send <signal>` - Custom signal
- `quit` - Exit

### VM Server Commands (test mode)
- `send <signal>` - Send signal to client
- `status` - Show status
- `quit` - Stop server

## 🎯 Example Session

```
# VM Terminal
$ python3 fsm_bt_integrated.py
Enable Bluetooth control? (y/n): y
[BT Server] Started on 0.0.0.0:8888
[BT Server] Waiting for client connection...
[BT Server] Connection from ('192.168.1.50', 54321)
[BT Server] Device verified! Connection established.

# Mac Terminal  
$ python3 bt_client.py
Enter VM IP address: 192.168.1.100
[BT Client] Connected to server
[BT Client] Device verified! Connection established.

> start
[BT Client] Sent signal: START

> status
Status: CONNECTED

>>> RECEIVED SIGNAL FROM VM: THRESHOLD_REACHED
    FSM has reached threshold!

> cut
[BT Client] Sent signal: CUT_TO_RETURN

> quit
[BT Client] Disconnecting...
```

## 🔐 Security Note

Device verification uses SHA-256 hash challenge-response. For production:
1. Change the device ID in both scripts
2. Use SSL/TLS for encrypted communication
3. Add authentication tokens

## 📖 Need More Details?

See `BT_SETUP_README.md` for complete documentation.

---
**Ready to start?** Jump to Step 1! ⬆️
