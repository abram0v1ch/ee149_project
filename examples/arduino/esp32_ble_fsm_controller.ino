/*
 * ESP32 BLE FSM Controller
 * 
 * Hardware Connections:
 *   - Button 1 (START): GPIO 4 → GND
 *   - Button 2 (CUT):   GPIO 5 → GND  
 *   - LED:              GPIO 2 (built-in LED)
 * 
 * BLE Communication:
 *   - Service UUID:  0000ffe0-0000-1000-8000-00805f9b34fb
 *   - Char UUID:     0000ffe1-0000-1000-8000-00805f9b34fb
 * 
 * Protocol:
 *   ESP32 → Mac:  "BTN1" = Start, "BTN2" = Cut
 *   Mac → ESP32:  "LED_ON", "LED_OFF", "LED_BLINK", "THRESHOLD"
 */

#include <BLEDevice.h>
#include <BLEServer.h>
#include <BLEUtils.h>
#include <BLE2902.h>

// ========== CONFIGURATION ==========
#define SERVICE_UUID        "0000ffe0-0000-1000-8000-00805f9b34fb"
#define CHARACTERISTIC_UUID "0000ffe1-0000-1000-8000-00805f9b34fb"

#define BUTTON1_PIN 4   // START button
#define BUTTON2_PIN 5   // CUT button
#define LED_PIN     2   // Built-in LED

#define DEBUG_MODE true  // Set false to disable debug output

// ========== GLOBAL VARIABLES ==========
BLECharacteristic *pCharacteristic;
bool deviceConnected = false;
bool oldDeviceConnected = false;

// Button state tracking
bool btn1_last = HIGH;
bool btn2_last = HIGH;
unsigned long lastDebounceTime1 = 0;
unsigned long lastDebounceTime2 = 0;
const unsigned long debounceDelay = 50;

// ========== DEBUG FUNCTIONS ==========
void debugPrint(String msg) {
    if (DEBUG_MODE) {
        Serial.println("[DEBUG] " + msg);
    }
}

void debugPrintBytes(String label, String data) {
    if (DEBUG_MODE) {
        Serial.print("[DEBUG] " + label + " Bytes: ");
        for (int i = 0; i < data.length(); i++) {
            Serial.print("0x");
            if (data[i] < 16) Serial.print("0");
            Serial.print(data[i], HEX);
            Serial.print(" ");
        }
        Serial.println();
        Serial.println("[DEBUG] " + label + " String: " + data);
    }
}

// ========== BLE CALLBACKS ==========
class MyServerCallbacks: public BLEServerCallbacks {
    void onConnect(BLEServer* pServer) {
        deviceConnected = true;
        debugPrint("✓ BLE Device Connected!");
    }
    
    void onDisconnect(BLEServer* pServer) {
        deviceConnected = false;
        debugPrint("✗ BLE Device Disconnected");
        
        // Restart advertising so Mac can reconnect
        delay(500);
        BLEDevice::startAdvertising();
        debugPrint("↻ Advertising restarted");
    }
};

class MyCharacteristicCallbacks: public BLECharacteristicCallbacks {
    void onWrite(BLECharacteristic *pCharacteristic) {
        String rxValue = pCharacteristic->getValue();
        
        if (rxValue.length() > 0) {
            Serial.println("\n========== RECEIVED FROM MAC ==========");
            debugPrintBytes("RX", rxValue);
            
            // Parse commands
            if (rxValue == "LED_ON") {
                digitalWrite(LED_PIN, HIGH);
                Serial.println("→ Action: LED turned ON");
            }
            else if (rxValue == "LED_OFF") {
                digitalWrite(LED_PIN, LOW);
                Serial.println("→ Action: LED turned OFF");
            }
            else if (rxValue == "LED_BLINK") {
                Serial.println("→ Action: LED blinking 3 times");
                for (int i = 0; i < 3; i++) {
                    digitalWrite(LED_PIN, HIGH);
                    delay(200);
                    digitalWrite(LED_PIN, LOW);
                    delay(200);
                }
            }
            else if (rxValue == "THRESHOLD" || rxValue == "LED_PULSE") {
                Serial.println("→ Action: Threshold reached - LED pulse");
                // Smooth fade in
                for (int i = 0; i < 256; i += 5) {
                    analogWrite(LED_PIN, i);
                    delay(10);
                }
                digitalWrite(LED_PIN, HIGH);
            }
            else {
                Serial.println("→ Unknown command: " + rxValue);
            }
            
            Serial.println("=======================================\n");
        }
    }
};

// ========== SETUP ==========
void setup() {
    // Initialize Serial
    Serial.begin(115200);
    delay(1000);
    
    Serial.println("\n\n");
    Serial.println("╔════════════════════════════════════════╗");
    Serial.println("║   ESP32 BLE FSM Controller v1.0        ║");
    Serial.println("╚════════════════════════════════════════╝");
    Serial.println();
    
    // Setup pins
    pinMode(BUTTON1_PIN, INPUT_PULLUP);
    pinMode(BUTTON2_PIN, INPUT_PULLUP);
    pinMode(LED_PIN, OUTPUT);
    digitalWrite(LED_PIN, LOW);
    
    Serial.println("Hardware Configuration:");
    Serial.println("  Button 1 (START): GPIO 4");
    Serial.println("  Button 2 (CUT):   GPIO 5");
    Serial.println("  LED:              GPIO 2");
    Serial.println();
    
    // Initialize BLE
    Serial.println("Initializing BLE...");
    BLEDevice::init("FSM_Controller");
    
    // Create BLE Server
    BLEServer *pServer = BLEDevice::createServer();
    pServer->setCallbacks(new MyServerCallbacks());
    
    // Create BLE Service
    BLEService *pService = pServer->createService(SERVICE_UUID);
    
    // Create BLE Characteristic
    pCharacteristic = pService->createCharacteristic(
        CHARACTERISTIC_UUID,
        BLECharacteristic::PROPERTY_READ   |
        BLECharacteristic::PROPERTY_WRITE  |
        BLECharacteristic::PROPERTY_NOTIFY |
        BLECharacteristic::PROPERTY_INDICATE
    );
    
    // Add descriptor for notifications
    pCharacteristic->addDescriptor(new BLE2902());
    
    // Set write callback
    pCharacteristic->setCallbacks(new MyCharacteristicCallbacks());
    
    // Start service
    pService->start();
    
    // Start advertising
    BLEAdvertising *pAdvertising = BLEDevice::getAdvertising();
    pAdvertising->addServiceUUID(SERVICE_UUID);
    pAdvertising->setScanResponse(true);
    pAdvertising->setMinPreferred(0x06);
    pAdvertising->setMinPreferred(0x12);
    BLEDevice::startAdvertising();
    
    Serial.println("✓ BLE initialized successfully");
    Serial.println();
    Serial.println("BLE Configuration:");
    Serial.println("  Device Name:  FSM_Controller");
    Serial.println("  Service UUID: " + String(SERVICE_UUID));
    Serial.println("  Char UUID:    " + String(CHARACTERISTIC_UUID));
    Serial.println();
    Serial.println("Protocol:");
    Serial.println("  TX (to Mac):   BTN1 = Start, BTN2 = Cut");
    Serial.println("  RX (from Mac): LED_ON, LED_OFF, LED_BLINK, THRESHOLD");
    Serial.println();
    Serial.println("╔════════════════════════════════════════╗");
    Serial.println("║   Ready! Waiting for connection...    ║");
    Serial.println("╚════════════════════════════════════════╝");
    Serial.println();
}

// ========== MAIN LOOP ==========
void loop() {
    // Handle connection state changes
    if (!deviceConnected && oldDeviceConnected) {
        delay(500);
        oldDeviceConnected = deviceConnected;
    }
    
    if (deviceConnected && !oldDeviceConnected) {
        oldDeviceConnected = deviceConnected;
    }
    
    // Only process buttons if connected
    if (deviceConnected) {
        // Read button states
        bool btn1 = digitalRead(BUTTON1_PIN);
        bool btn2 = digitalRead(BUTTON2_PIN);
        
        unsigned long currentTime = millis();
        
        // Button 1 - START
        if (btn1 == LOW && btn1_last == HIGH) {
            if (currentTime - lastDebounceTime1 > debounceDelay) {
                Serial.println("\n========== BUTTON 1 PRESSED ==========");
                
                String message = "BTN1";
                debugPrintBytes("TX", message);
                
                // Send BLE notification
                pCharacteristic->setValue(message.c_str());
                pCharacteristic->notify();
                
                Serial.println("→ BLE notification sent to Mac");
                Serial.println("→ Expected FSM action: START");
                Serial.println("======================================\n");
                
                lastDebounceTime1 = currentTime;
                
                // Visual feedback
                digitalWrite(LED_PIN, HIGH);
                delay(100);
                digitalWrite(LED_PIN, LOW);
            }
        }
        
        // Button 2 - CUT
        if (btn2 == LOW && btn2_last == HIGH) {
            if (currentTime - lastDebounceTime2 > debounceDelay) {
                Serial.println("\n========== BUTTON 2 PRESSED ==========");
                
                String message = "BTN2";
                debugPrintBytes("TX", message);
                
                // Send BLE notification
                pCharacteristic->setValue(message.c_str());
                pCharacteristic->notify();
                
                Serial.println("→ BLE notification sent to Mac");
                Serial.println("→ Expected FSM action: CUT_TO_RETURN");
                Serial.println("======================================\n");
                
                lastDebounceTime2 = currentTime;
                
                // Visual feedback
                for (int i = 0; i < 2; i++) {
                    digitalWrite(LED_PIN, HIGH);
                    delay(50);
                    digitalWrite(LED_PIN, LOW);
                    delay(50);
                }
            }
        }
        
        btn1_last = btn1;
        btn2_last = btn2;
    }
    
    delay(10);  // Small delay for stability
}
