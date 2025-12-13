# Bluetooth Hardware Integration Guide

This guide shows how to connect **real Bluetooth devices** (buttons, modules, controllers) on your Mac to control the FSM running in your VM.

## 🔌 Supported Hardware

### 1. BT Serial Modules
- **HC-05, HC-06** - Classic Bluetooth serial modules
- **HM-10, HM-11** - BLE serial modules
- Any Bluetooth SPP (Serial Port Profile) device

### 2. BLE Buttons
- **Flic** buttons
- **Bttn** buttons
- **Arduino** with BLE (nRF52, ESP32)
- Generic BLE peripherals

### 3. BT Keyboards/Controllers
- Bluetooth keyboards that send key codes
- Game controllers with button mappings
- Custom BT HID devices

## 📦 Required Software

### For All Methods
```bash
# Already on Mac
python3 -m pip install pyserial

# Copy files from VM to Mac
scp ee149@<VM_IP>:/home/ee149/ee149_project/demos/bluetooth/bt_client.py ~/
scp ee149@<VM_IP>:/home/ee149/ee149_project/demos/bluetooth/bt_hardware_bridge.py ~/
```

### For BLE Devices
```bash
pip install bleak
scp ee149@<VM_IP>:/home/ee149/ee149_project/demos/bluetooth/bt_ble_bridge.py ~/
```

## 🚀 Setup by Device Type

---

## Option 1: BT Serial Module (HC-05/HC-06)

### Hardware Setup

1. **Pair the BT module with your Mac:**
   - System Preferences → Bluetooth
   - Turn on your HC-05/HC-06 module
   - Click "Connect" when it appears
   - PIN is usually `1234` or `0000`

2. **Find the serial port:**
   ```bash
   ls /dev/tty.* | grep -i -E "(HC|bluetooth)"
   ```
   
   You should see something like:
   ```
   /dev/tty.HC-05-DevB
   /dev/tty.HC-06-DevB
   ```

### Software Setup

3. **Run the hardware bridge:**
   ```bash
   cd ~
   python3 bt_hardware_bridge.py
   ```

4. **Configure:**
   - Enter VM IP address
   - Choose option `1` (BT Serial Module)
   - Select your serial port
   - Baudrate: `9600` (or your module's baudrate)

### Arduino Code for HC-05/HC-06

Upload this to your Arduino connected to the BT module:

```cpp
// Arduino code to send commands via HC-05/HC-06
// Connect: HC-05 TX → Arduino RX (pin 10)
//          HC-05 RX → Arduino TX (pin 11)

#include <SoftwareSerial.h>

SoftwareSerial BTSerial(10, 11); // RX, TX

const int BUTTON1_PIN = 2;  // START button
const int BUTTON2_PIN = 3;  // CUT button
const int LED_PIN = 13;

void setup() {
  pinMode(BUTTON1_PIN, INPUT_PULLUP);
  pinMode(BUTTON2_PIN, INPUT_PULLUP);
  pinMode(LED_PIN, OUTPUT);
  
  Serial.begin(9600);
  BTSerial.begin(9600);
  
  Serial.println("BT FSM Controller Ready");
}

void loop() {
  // Check Button 1 (START)
  if (digitalRead(BUTTON1_PIN) == LOW) {
    Serial.println("Button 1 pressed - START");
    BTSerial.println("BTN1");
    delay(500);  // Debounce
  }
  
  // Check Button 2 (CUT)
  if (digitalRead(BUTTON2_PIN) == LOW) {
    Serial.println("Button 2 pressed - CUT");
    BTSerial.println("BTN2");
    delay(500);  // Debounce
  }
  
  // Check for incoming data from Mac (for LED feedback)
  if (BTSerial.available()) {
    String cmd = BTSerial.readStringUntil('\n');
    
    if (cmd == "LED_ON") {
      digitalWrite(LED_PIN, HIGH);
    } else if (cmd == "LED_OFF") {
      digitalWrite(LED_PIN, LOW);
    } else if (cmd == "LED_BLINK") {
      // Blink LED
      for (int i = 0; i < 3; i++) {
        digitalWrite(LED_PIN, HIGH);
        delay(200);
        digitalWrite(LED_PIN, LOW);
        delay(200);
      }
    }
  }
  
  delay(50);
}
```

---

## Option 2: BLE Buttons/Devices

### Hardware Setup

1. **Put your BLE device in pairing mode**
   - Flic: Hold button for 7 seconds
   - HM-10: Power on (auto advertising)
   - ESP32: Upload BLE firmware

2. **Run BLE bridge:**
   ```bash
   cd ~
   python3 bt_ble_bridge.py
   ```

3. **Follow prompts:**
   - Enter VM IP
   - Scan will show nearby BLE devices
   - Select your device
   - Select characteristic UUID (or use default)

### ESP32 BLE Example Code

```cpp
// ESP32 BLE button controller for FSM
#include <BLEDevice.h>
#include <BLEServer.h>
#include <BLEUtils.h>
#include <BLE2902.h>

BLEServer* pServer = NULL;
BLECharacteristic* pCharacteristic = NULL;
bool deviceConnected = false;

#define SERVICE_UUID        "0000ffe0-0000-1000-8000-00805f9b34fb"
#define CHARACTERISTIC_UUID "0000ffe1-0000-1000-8000-00805f9b34fb"

#define BUTTON1_PIN 4  // START
#define BUTTON2_PIN 5  // CUT

class MyServerCallbacks: public BLEServerCallbacks {
  void onConnect(BLEServer* pServer) {
    deviceConnected = true;
    Serial.println("Device connected");
  }
  
  void onDisconnect(BLEServer* pServer) {
    deviceConnected = false;
    Serial.println("Device disconnected");
  }
};

void setup() {
  Serial.begin(115200);
  
  pinMode(BUTTON1_PIN, INPUT_PULLUP);
  pinMode(BUTTON2_PIN, INPUT_PULLUP);
  
  // Initialize BLE
  BLEDevice::init("FSM_Controller");
  pServer = BLEDevice::createServer();
  pServer->setCallbacks(new MyServerCallbacks());
  
  BLEService* pService = pServer->createService(SERVICE_UUID);
  
  pCharacteristic = pService->createCharacteristic(
    CHARACTERISTIC_UUID,
    BLECharacteristic::PROPERTY_READ |
    BLECharacteristic::PROPERTY_NOTIFY
  );
  
  pCharacteristic->addDescriptor(new BLE2902());
  
  pService->start();
  
  BLEAdvertising* pAdvertising = BLEDevice::getAdvertising();
  pAdvertising->addServiceUUID(SERVICE_UUID);
  pAdvertising->setScanResponse(true);
  pAdvertising->start();
  
  Serial.println("BLE FSM Controller Ready");
}

void loop() {
  if (deviceConnected) {
    // Check Button 1 (START)
    if (digitalRead(BUTTON1_PIN) == LOW) {
      Serial.println("Button 1 - START");
      pCharacteristic->setValue("BTN1");
      pCharacteristic->notify();
      delay(500);
    }
    
    // Check Button 2 (CUT)
    if (digitalRead(BUTTON2_PIN) == LOW) {
      Serial.println("Button 2 - CUT");
      pCharacteristic->setValue("BTN2");
      pCharacteristic->notify();
      delay(500);
    }
  }
  
  delay(50);
}
```

---

## Option 3: BT Keyboard/HID Device

If your BT device acts as a keyboard (sends keystrokes):

### Setup

1. **Pair device with Mac:**
   - System Preferences → Bluetooth → Pair

2. **Run keyboard bridge:**
   ```bash
   cd ~
   python3 bt_hardware_bridge.py
   ```

3. **Configure:**
   - Enter VM IP
   - Choose option `2` (BT Keyboard)

4. **Map buttons:**
   - Button 1 → Press `1` or `s` → START
   - Button 2 → Press `2` or `c` → CUT_TO_RETURN

### Arduino BLE-HID Example

```cpp
// ESP32 as BLE keyboard for FSM control
#include <BleKeyboard.h>

BleKeyboard bleKeyboard("FSM_Keyboard", "FSM", 100);

const int BUTTON1_PIN = 4;
const int BUTTON2_PIN = 5;

void setup() {
  pinMode(BUTTON1_PIN, INPUT_PULLUP);
  pinMode(BUTTON2_PIN, INPUT_PULLUP);
  
  Serial.begin(115200);
  Serial.println("Starting BLE Keyboard");
  bleKeyboard.begin();
}

void loop() {
  if (bleKeyboard.isConnected()) {
    // Button 1 sends '1' key
    if (digitalRead(BUTTON1_PIN) == LOW) {
      bleKeyboard.print("1");
      delay(500);
    }
    
    // Button 2 sends '2' key  
    if (digitalRead(BUTTON2_PIN) == LOW) {
      bleKeyboard.print("2");
      delay(500);
    }
  }
  
  delay(50);
}
```

---

## 🎯 Complete Workflow

### System Architecture

```
┌──────────────┐         ┌──────────────┐         ┌──────────────┐
│  BT Button   │   BT    │     Mac      │   TCP   │     VM       │
│  Hardware    │ ◄─────► │   Bridge     │ ◄─────► │  FSM Server  │
│              │         │   Script     │         │              │
└──────────────┘         └──────────────┘         └──────────────┘
   Button Press     Serial/BLE/HID      Network      State Machine
```

### Step-by-Step

1. **Start VM FSM Server:**
   ```bash
   # On VM
   cd /home/ee149/ee149_project/demos
   python3 fsm_bt_integrated.py
   # Choose 'y' for BT control
   ```

2. **Connect BT Hardware to Mac:**
   - Pair via Bluetooth settings
   - Note device name/port

3. **Start Hardware Bridge on Mac:**
   ```bash
   # On Mac
   cd ~
   python3 bt_hardware_bridge.py
   # Or: python3 bt_ble_bridge.py
   ```

4. **Use Your Buttons:**
   - Button 1 → START FSM
   - Button 2 → CUT_TO_RETURN
   - LED feedback when threshold reached

---

## 🔍 Troubleshooting

### Can't Find Serial Port

```bash
# List all Bluetooth serial ports
ls -l /dev/tty.* | grep -i bluetooth

# Or check System Information
system_profiler SPBluetoothDataType
```

### BLE Device Not Found

```bash
# Check Bluetooth is on
system_profiler SPBluetoothDataType | grep "Bluetooth Power"

# Reset Bluetooth module (if needed)
sudo killall bluetoothd
```

### Pairing Issues

- Unpair and re-pair the device
- Check device is in pairing mode
- Try connecting manually via System Preferences first

### Serial Permission Denied

```bash
# Check port permissions
ls -l /dev/tty.HC-05*

# May need to add user to dialout group (Linux)
# On Mac, usually not needed
```

### Bridge Disconnects

- Check Mac doesn't go to sleep
- System Preferences → Energy Saver → Prevent computer from sleeping

---

## 📋 Button Command Reference

| Hardware Input | Serial Command | FSM Action |
|----------------|----------------|------------|
| Button 1 | `BTN1` or `1` | START measurement |
| Button 2 | `BTN2` or `2` | CUT_TO_RETURN |
| (Custom) | `START` | START measurement |
| (Custom) | `CUT` | CUT_TO_RETURN |

## 🎨 Adding LED Feedback

The bridge can send commands back to your hardware:

| VM Signal | Serial TX | Arduino Action |
|-----------|-----------|----------------|
| `THRESHOLD_REACHED` | `LED_ON` | Turn on LED |
| `GO` | `LED_BLINK` | Blink LED |
| (Custom) | `LED_OFF` | Turn off LED |

## 📚 Additional Resources

### Libraries Needed

- **pyserial**: `pip install pyserial`
- **bleak** (BLE): `pip install bleak`

### Arduino Libraries

- **SoftwareSerial**: Built-in
- **BLE**: ESP32 BLE Arduino
- **BleKeyboard**: [BLE-Keyboard Library](https://github.com/T-vK/ESP32-BLE-Keyboard)

### Mac BT Commands

```bash
# Show Bluetooth info
system_profiler SPBluetoothDataType

# List paired devices
defaults read /Library/Preferences/com.apple.Bluetooth

# Reset Bluetooth
sudo killall bluetoothd
```

---

## 🎯 Recommended Setup

**Best for reliability:** HC-05/HC-06 Serial Module
- Easy to use
- Stable connection
- Good range
- Simple Arduino code

**Best for modern projects:** ESP32 BLE
- Low power
- Flexible
- Can do both BLE and BLE-HID
- More features (WiFi, etc.)

---

## 💡 Tips

1. **Test BT device first** - Make sure it pairs and communicates with Mac before integrating
2. **Start with keyboard bridge** - Simplest to test, just needs pairing
3. **Check baudrate** - Most BT modules default to 9600
4. **Add debouncing** - 200-500ms delay after button press
5. **Use LED feedback** - Helps confirm commands received

For more help, see `QUICKSTART.md` and `BT_SETUP_README.md`!
