# BLE Communication Protocol - Exact Details

## 🔄 Complete Communication Flow

```
┌──────────────┐         ┌──────────────┐         ┌──────────────┐
│   ESP32/     │   BLE   │     Mac      │   TCP   │      VM      │
│   Arduino    │ ◄─────► │   Bridge     │ ◄─────► │  FSM Server  │
│              │         │   Script     │         │              │
└──────────────┘         └──────────────┘         └──────────────┘
```

---

## 📡 Part 1: ESP32/Arduino → Mac (BLE)

### BLE Service & Characteristic Setup

**On ESP32/Arduino:**

```cpp
// Standard BLE UART Service UUIDs (widely compatible)
#define SERVICE_UUID        "0000ffe0-0000-1000-8000-00805f9b34fb"
#define CHARACTERISTIC_UUID "0000ffe1-0000-1000-8000-00805f9b34fb"

// Or use custom UUIDs
#define SERVICE_UUID        "6e400001-b5a3-f393-e0a9-e50e24dcca9e"  // Nordic UART
#define TX_CHAR_UUID        "6e400003-b5a3-f393-e0a9-e50e24dcca9e"  // TX (ESP → Mac)
#define RX_CHAR_UUID        "6e400002-b5a3-f393-e0a9-e50e24dcca9e"  // RX (Mac → ESP)
```

### Button Press → BLE Notification

When button pressed, ESP32 sends **notification** via BLE characteristic:

#### Option 1: String Format (Recommended - Easy to Debug)
```cpp
// Arduino/ESP32 sends ASCII string
pCharacteristic->setValue("BTN1");
pCharacteristic->notify();

// Exact bytes sent over BLE:
// 0x42 0x54 0x4E 0x31  (ASCII for "BTN1")
```

#### Option 2: Binary Format (More Efficient)
```cpp
// Send single byte
uint8_t data[1] = {0x01};  // Button 1
pCharacteristic->setValue(data, 1);
pCharacteristic->notify();

// Exact bytes sent over BLE:
// 0x01
```

#### Option 3: JSON Format (Most Flexible)
```cpp
// Send JSON string
pCharacteristic->setValue("{\"button\":1,\"press\":\"short\"}");
pCharacteristic->notify();

// Exact bytes sent over BLE:
// 0x7B 0x22 0x62 0x75 ... (ASCII JSON)
```

### Complete ESP32 Example

```cpp
#include <BLEDevice.h>
#include <BLEServer.h>
#include <BLEUtils.h>
#include <BLE2902.h>

#define SERVICE_UUID        "0000ffe0-0000-1000-8000-00805f9b34fb"
#define CHARACTERISTIC_UUID "0000ffe1-0000-1000-8000-00805f9b34fb"

BLECharacteristic *pCharacteristic;
bool deviceConnected = false;

const int BUTTON1_PIN = 4;  // GPIO 4
const int BUTTON2_PIN = 5;  // GPIO 5
const int LED_PIN = 2;      // Built-in LED

class MyServerCallbacks: public BLEServerCallbacks {
    void onConnect(BLEServer* pServer) {
        deviceConnected = true;
        Serial.println("Device connected");
    }
    
    void onDisconnect(BLEServer* pServer) {
        deviceConnected = false;
        Serial.println("Device disconnected");
        // Restart advertising
        BLEDevice::startAdvertising();
    }
};

// Callback for receiving data from Mac
class MyCallbacks: public BLECharacteristicCallbacks {
    void onWrite(BLECharacteristic *pCharacteristic) {
        String rxValue = pCharacteristic->getValue();
        
        if (rxValue.length() > 0) {
            Serial.print("Received from Mac: ");
            Serial.println(rxValue);
            
            // Parse commands from VM (via Mac)
            if (rxValue == "LED_ON") {
                digitalWrite(LED_PIN, HIGH);
                Serial.println("LED turned ON");
            }
            else if (rxValue == "LED_OFF") {
                digitalWrite(LED_PIN, LOW);
                Serial.println("LED turned OFF");
            }
            else if (rxValue == "LED_BLINK") {
                // Blink LED 3 times
                for (int i = 0; i < 3; i++) {
                    digitalWrite(LED_PIN, HIGH);
                    delay(200);
                    digitalWrite(LED_PIN, LOW);
                    delay(200);
                }
            }
            else if (rxValue == "THRESHOLD") {
                // Threshold reached - pulse LED
                for (int i = 0; i < 256; i += 5) {
                    analogWrite(LED_PIN, i);
                    delay(10);
                }
                digitalWrite(LED_PIN, HIGH);
            }
        }
    }
};

void setup() {
    Serial.begin(115200);
    
    pinMode(BUTTON1_PIN, INPUT_PULLUP);
    pinMode(BUTTON2_PIN, INPUT_PULLUP);
    pinMode(LED_PIN, OUTPUT);
    
    Serial.println("Starting BLE FSM Controller...");
    
    // Initialize BLE
    BLEDevice::init("FSM_Controller");
    
    // Create BLE Server
    BLEServer *pServer = BLEDevice::createServer();
    pServer->setCallbacks(new MyServerCallbacks());
    
    // Create BLE Service
    BLEService *pService = pServer->createService(SERVICE_UUID);
    
    // Create BLE Characteristic (both read and write)
    pCharacteristic = pService->createCharacteristic(
        CHARACTERISTIC_UUID,
        BLECharacteristic::PROPERTY_READ   |
        BLECharacteristic::PROPERTY_WRITE  |
        BLECharacteristic::PROPERTY_NOTIFY
    );
    
    // Add descriptor for notifications
    pCharacteristic->addDescriptor(new BLE2902());
    
    // Set callback for receiving data
    pCharacteristic->setCallbacks(new MyCallbacks());
    
    // Start service
    pService->start();
    
    // Start advertising
    BLEAdvertising *pAdvertising = BLEDevice::getAdvertising();
    pAdvertising->addServiceUUID(SERVICE_UUID);
    pAdvertising->setScanResponse(true);
    pAdvertising->setMinPreferred(0x06);
    pAdvertising->setMinPreferred(0x12);
    BLEDevice::startAdvertising();
    
    Serial.println("BLE FSM Controller Ready!");
    Serial.println("Waiting for connection...");
}

bool btn1_last = HIGH;
bool btn2_last = HIGH;

void loop() {
    // Read buttons (with debouncing)
    bool btn1 = digitalRead(BUTTON1_PIN);
    bool btn2 = digitalRead(BUTTON2_PIN);
    
    if (deviceConnected) {
        // Button 1 pressed (START)
        if (btn1 == LOW && btn1_last == HIGH) {
            Serial.println("Button 1 pressed - Sending BTN1");
            
            // Send notification to Mac
            pCharacteristic->setValue("BTN1");
            pCharacteristic->notify();
            
            delay(50);  // Small delay for BLE transmission
        }
        
        // Button 2 pressed (CUT)
        if (btn2 == LOW && btn2_last == HIGH) {
            Serial.println("Button 2 pressed - Sending BTN2");
            
            // Send notification to Mac
            pCharacteristic->setValue("BTN2");
            pCharacteristic->notify();
            
            delay(50);
        }
    }
    
    btn1_last = btn1;
    btn2_last = btn2;
    
    delay(50);  // Debounce delay
}
```

---

## 📱 Part 2: Mac Bridge - BLE to TCP

### Mac Receives BLE Notification

**Python (bleak library) on Mac:**

```python
# When BLE notification arrives
def notification_handler(sender, data: bytearray):
    """
    sender: Characteristic handle (int)
    data: Raw bytes from ESP32
    """
    print(f"Raw BLE data: {data.hex()}")  # e.g., "42544e31" for "BTN1"
    
    # Decode string
    text = data.decode('utf-8')  # "BTN1"
    print(f"Decoded: {text}")
    
    # Map to FSM signal
    signal_map = {
        'BTN1': 'START',
        'BTN2': 'CUT_TO_RETURN',
        '1': 'START',
        '2': 'CUT_TO_RETURN',
    }
    
    fsm_signal = signal_map.get(text)
    if fsm_signal:
        send_to_vm(fsm_signal)  # Send TCP message to VM
```

---

## 🌐 Part 3: Mac → VM (TCP/IP)

### TCP Message Format

**Mac sends to VM over TCP socket:**

```python
# Message structure (JSON)
message = {
    'type': 'signal',
    'signal': 'START',
    'timestamp': 1234567890.123
}

# Convert to JSON
json_data = json.dumps(message)  # '{"type":"signal","signal":"START","timestamp":1234567890.123}'

# Encode to bytes
data_bytes = json_data.encode('utf-8')

# Send with length prefix (4 bytes, big-endian)
length = len(data_bytes)
socket.sendall(length.to_bytes(4, 'big'))  # e.g., 0x00 0x00 0x00 0x3F (63 bytes)
socket.sendall(data_bytes)                  # JSON bytes
```

**Exact bytes over TCP:**
```
Length header:  0x00 0x00 0x00 0x3F  (4 bytes)
JSON data:      0x7B 0x22 0x74 0x79 0x70 0x65 0x22 ... (63 bytes)
                {"type":"signal","signal":"START",...}
```

### TCP Message Types

```python
# Signal message (Mac → VM or VM → Mac)
{
    'type': 'signal',
    'signal': 'START',           # or 'CUT_TO_RETURN', 'THRESHOLD_REACHED'
    'timestamp': 1234567890.123
}

# Acknowledgment (VM → Mac)
{
    'type': 'ack',
    'signal': 'START'
}

# Ping/Pong (keep-alive)
{
    'type': 'ping'
}
{
    'type': 'pong'
}
```

---

## 🔙 Part 4: VM → Mac → ESP32 (Reverse Direction)

### VM Sends to Mac

When FSM reaches threshold, VM sends:

```python
# On VM
message = {
    'type': 'signal',
    'signal': 'THRESHOLD_REACHED',
    'timestamp': time.time()
}

# Same TCP format as above
data = json.dumps(message).encode('utf-8')
length = len(data)
socket.sendall(length.to_bytes(4, 'big'))
socket.sendall(data)
```

### Mac Bridge Forwards to ESP32

**Mac receives TCP, sends BLE write:**

```python
# Mac receives from VM
def handle_vm_signal(signal: str):
    if signal == "THRESHOLD_REACHED":
        # Send to ESP32 via BLE write
        await ble_client.write_gatt_char(
            CHARACTERISTIC_UUID,
            "LED_ON".encode('utf-8')
        )
```

### ESP32 Receives

```cpp
// In MyCallbacks::onWrite()
void onWrite(BLECharacteristic *pCharacteristic) {
    String rxValue = pCharacteristic->getValue();
    
    // Exact string: "LED_ON"
    // Exact bytes:  0x4C 0x45 0x44 0x5F 0x4F 0x4E
    
    if (rxValue == "LED_ON") {
        digitalWrite(LED_PIN, HIGH);
    }
}
```

---

## 📊 Complete Message Flow Example

### Scenario: Button Press → FSM Start → Threshold → LED On

```
Step 1: Button Pressed
┌─────────────────────────────────────────────────────────────────┐
│ ESP32: Button 1 pressed                                         │
│ ESP32: pCharacteristic->setValue("BTN1")                        │
│ ESP32: pCharacteristic->notify()                                │
│                                                                 │
│ BLE Transmission:                                               │
│   Service: 0000ffe0-0000-1000-8000-00805f9b34fb                │
│   Char:    0000ffe1-0000-1000-8000-00805f9b34fb                │
│   Data:    0x42 0x54 0x4E 0x31  ("BTN1")                       │
└─────────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│ Mac Bridge: notification_handler() called                       │
│ Mac Bridge: Received bytes: b'BTN1'                             │
│ Mac Bridge: Decoded string: "BTN1"                              │
│ Mac Bridge: Mapped to FSM signal: "START"                       │
│                                                                 │
│ TCP Transmission to VM (192.168.1.100:8888):                   │
│   Header: 0x00 0x00 0x00 0x3F (length = 63)                    │
│   Data:   {"type":"signal","signal":"START","timestamp":...}   │
└─────────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│ VM FSM Server: Receives TCP message                             │
│ VM FSM Server: Parses JSON                                      │
│ VM FSM Server: Extracts signal = "START"                        │
│ VM FSM Server: Calls fsm.handle_bt_signal("START")             │
│ VM FSM Server: FSM transitions IDLE → CALIBRATING               │
└─────────────────────────────────────────────────────────────────┘

[... FSM measures object ...]

Step 2: Threshold Reached
┌─────────────────────────────────────────────────────────────────┐
│ VM FSM: Current length = 28.5 cm >= 28.0 cm threshold          │
│ VM FSM: State = THRESHOLD_REACHED                               │
│ VM FSM: bt_server.send_signal("THRESHOLD_REACHED")             │
│                                                                 │
│ TCP Transmission to Mac:                                        │
│   Header: 0x00 0x00 0x00 0x4B (length = 75)                    │
│   Data:   {"type":"signal","signal":"THRESHOLD_REACHED",...}   │
└─────────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│ Mac Bridge: Receives TCP message                                │
│ Mac Bridge: Parses JSON                                         │
│ Mac Bridge: Signal = "THRESHOLD_REACHED"                        │
│ Mac Bridge: Maps to hardware command: "LED_ON"                  │
│                                                                 │
│ BLE Write to ESP32:                                             │
│   Char:  0000ffe1-0000-1000-8000-00805f9b34fb                  │
│   Data:  0x4C 0x45 0x44 0x5F 0x4F 0x4E  ("LED_ON")             │
└─────────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│ ESP32: MyCallbacks::onWrite() triggered                         │
│ ESP32: Received: "LED_ON"                                       │
│ ESP32: digitalWrite(LED_PIN, HIGH)                              │
│ ESP32: 🔴 LED turns ON!                                         │
└─────────────────────────────────────────────────────────────────┘
```

---

## 🔍 Debugging - How to See Exact Data

### On ESP32 (Serial Monitor)

```cpp
// Add debug output
void onWrite(BLECharacteristic *pCharacteristic) {
    String rxValue = pCharacteristic->getValue();
    
    Serial.print("Received bytes: ");
    for (int i = 0; i < rxValue.length(); i++) {
        Serial.print("0x");
        Serial.print(rxValue[i], HEX);
        Serial.print(" ");
    }
    Serial.println();
    
    Serial.print("As string: ");
    Serial.println(rxValue);
}

// When button pressed
Serial.print("Sending bytes: ");
String msg = "BTN1";
for (int i = 0; i < msg.length(); i++) {
    Serial.print("0x");
    Serial.print((byte)msg[i], HEX);
    Serial.print(" ");
}
Serial.println();
```

**Serial Output:**
```
Sending bytes: 0x42 0x54 0x4E 0x31
Received bytes: 0x4C 0x45 0x44 0x5F 0x4F 0x4E
As string: LED_ON
```

### On Mac (Python Debug)

```python
# In notification handler
def notification_handler(sender, data: bytearray):
    print(f"BLE RX | Hex: {data.hex()}")
    print(f"BLE RX | Bytes: {list(data)}")
    print(f"BLE RX | String: {data.decode('utf-8')}")

# When sending to VM
def send_to_vm(signal: str):
    message = {'type': 'signal', 'signal': signal, 'timestamp': time.time()}
    json_str = json.dumps(message)
    print(f"TCP TX | JSON: {json_str}")
    print(f"TCP TX | Bytes: {len(json_str)} bytes")

# When receiving from VM
def handle_vm_message(message: dict):
    print(f"TCP RX | JSON: {message}")
    if message['type'] == 'signal':
        print(f"TCP RX | Signal: {message['signal']}")
```

**Console Output:**
```
BLE RX | Hex: 42544e31
BLE RX | Bytes: [66, 84, 78, 49]
BLE RX | String: BTN1
TCP TX | JSON: {"type":"signal","signal":"START","timestamp":1234567890.123}
TCP TX | Bytes: 63 bytes
TCP RX | JSON: {'type': 'signal', 'signal': 'THRESHOLD_REACHED', 'timestamp': 1234567891.456}
TCP RX | Signal: THRESHOLD_REACHED
```

### On VM (Python Debug)

```python
# In bt_server.py receive
def _receive_message(self) -> dict:
    length_bytes = self.client_socket.recv(4)
    length = int.from_bytes(length_bytes, 'big')
    print(f"TCP RX | Length: {length} bytes")
    
    data = self.client_socket.recv(length)
    print(f"TCP RX | Raw: {data}")
    
    message = json.loads(data.decode('utf-8'))
    print(f"TCP RX | Parsed: {message}")
    return message

# When sending
def send_signal(self, signal: str):
    message = {'type': 'signal', 'signal': signal, 'timestamp': time.time()}
    print(f"TCP TX | Sending: {message}")
```

---

## 🎯 Command Reference

### ESP32 → Mac → VM

| Button | ESP32 Sends | Mac Forwards | FSM Action |
|--------|-------------|--------------|------------|
| Button 1 | `"BTN1"` | `"START"` | Start measurement |
| Button 2 | `"BTN2"` | `"CUT_TO_RETURN"` | Transition state |
| Custom | `"PAUSE"` | `"PAUSE"` | Pause FSM |

### VM → Mac → ESP32

| FSM Event | VM Sends | Mac Forwards | ESP32 Action |
|-----------|----------|--------------|--------------|
| Threshold | `"THRESHOLD_REACHED"` | `"LED_ON"` | Turn on LED |
| Measuring | `"MEASURING"` | `"LED_BLINK"` | Blink LED |
| Calibrating | `"CALIBRATING"` | `"LED_PULSE"` | Pulse LED |
| Error | `"ERROR"` | `"LED_FAST"` | Fast blink |

---

## 📝 Summary

### Data Formats

1. **BLE (ESP32 ↔ Mac)**: UTF-8 strings like `"BTN1"`, `"LED_ON"`
2. **TCP (Mac ↔ VM)**: Length-prefixed JSON messages
3. **Both directions work the same way**

### Key Points

- ✅ Simple string protocol - easy to debug
- ✅ Can use Serial Monitor to see exact bytes
- ✅ JSON over TCP is human-readable
- ✅ BLE notifications for ESP32 → Mac
- ✅ BLE writes for Mac → ESP32
- ✅ All messages are async (non-blocking)

### Testing Tips

1. **Start with Serial Monitor** - See what ESP32 sends/receives
2. **Use Python debug prints** - See Mac bridge activity
3. **Check VM console** - See FSM state changes
4. **Test each direction separately** - Button → VM, then VM → LED

Want me to create a simplified Arduino sketch with better debugging output?
