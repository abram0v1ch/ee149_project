/*
 * ESP32 Nordic UART Service (NUS) FSM Controller
 * 
 * Hardware:
 *   - Button 1 (FORWARD): GPIO 4 → GND
 *   - Button 2 (BACK):    GPIO 5 → GND
 *   - LED:                GPIO 2 (built-in)
 * 
 * BLE Service: Nordic UART Service (NUS)
 *   - Service:  6e400001-b5a3-f393-e0a9-e50e24dcca9e
 *   - TX:       6e400003-b5a3-f393-e0a9-e50e24dcca9e (ESP32 → Mac)
 *   - RX:       6e400002-b5a3-f393-e0a9-e50e24dcca9e (Mac → ESP32)
 * 
 * Protocol:
 *   ESP32 → Mac:  "BTN1" = Forward, "BTN2" = Back
 *   Mac → ESP32:  "LED_ON", "LED_OFF", "LED_BLINK", "LED_PULSE"
 */

#include <BLEDevice.h>
#include <BLEServer.h>
#include <BLEUtils.h>
#include <BLE2902.h>

// ===== Configuration =====
#define DEVICE_NAME     "FSM_Controller"

#define BUTTON1_PIN     4     // START_FORWARD button
#define BUTTON2_PIN     5     // START_BACK button
#define LED_PIN         2     // Built-in LED

#define DEBUG_MODE      true  // Set false to disable debug

// Nordic UART Service UUIDs
#define NUS_SERVICE_UUID  "6e400001-b5a3-f393-e0a9-e50e24dcca9e"
#define NUS_TX_UUID       "6e400003-b5a3-f393-e0a9-e50e24dcca9e"  // TX: ESP32 → Mac
#define NUS_RX_UUID       "6e400002-b5a3-f393-e0a9-e50e24dcca9e"  // RX: Mac → ESP32

// ===== Global Variables =====
BLEServer* pServer = nullptr;
BLECharacteristic* pTxCharacteristic = nullptr;
BLECharacteristic* pRxCharacteristic = nullptr;

bool deviceConnected = false;
bool oldDeviceConnected = false;

// Button debouncing
bool btn1_last = HIGH;
bool btn2_last = HIGH;
unsigned long lastDebounce1 = 0;
unsigned long lastDebounce2 = 0;
const unsigned long debounceDelay = 50;

// ===== BLE Callbacks =====
class ServerCallbacks: public BLEServerCallbacks {
    void onConnect(BLEServer* pServer) {
        deviceConnected = true;
        Serial.println("\n[BLE] Client connected!");
    }
    
    void onDisconnect(BLEServer* pServer) {
        deviceConnected = false;
        Serial.println("\n[BLE] Client disconnected");
        
        // Restart advertising
        delay(500);
        BLEDevice::startAdvertising();
        Serial.println("[BLE] Advertising restarted");
    }
};

class RxCallbacks: public BLECharacteristicCallbacks {
    void onWrite(BLECharacteristic *pCharacteristic) {
        std::string rxValue = pCharacteristic->getValue();
        
        if (rxValue.length() > 0) {
            String command = String(rxValue.c_str());
            command.trim();
            
            Serial.println("\n========== RECEIVED FROM MAC ==========");
            Serial.print("[RX] Command: ");
            Serial.println(command);
            
            // Parse commands
            if (command == "LED_ON") {
                digitalWrite(LED_PIN, HIGH);
                Serial.println("[Action] LED turned ON");
            }
            else if (command == "LED_OFF") {
                digitalWrite(LED_PIN, LOW);
                Serial.println("[Action] LED turned OFF");
            }
            else if (command == "LED_BLINK") {
                Serial.println("[Action] LED blinking 3x");
                for (int i = 0; i < 3; i++) {
                    digitalWrite(LED_PIN, HIGH);
                    delay(200);
                    digitalWrite(LED_PIN, LOW);
                    delay(200);
                }
            }
            else if (command == "LED_PULSE") {
                Serial.println("[Action] LED pulsing");
                // Smooth pulse
                for (int i = 0; i < 256; i += 5) {
                    analogWrite(LED_PIN, i);
                    delay(10);
                }
                for (int i = 255; i >= 0; i -= 5) {
                    analogWrite(LED_PIN, i);
                    delay(10);
                }
                digitalWrite(LED_PIN, LOW);
            }
            else {
                Serial.print("[Action] Unknown command: ");
                Serial.println(command);
            }
            
            Serial.println("=======================================\n");
        }
    }
};

// ===== Functions =====
void sendBLE(String message) {
    if (deviceConnected && pTxCharacteristic) {
        pTxCharacteristic->setValue(message.c_str());
        pTxCharacteristic->notify();
        
        Serial.println("\n========== SENT TO MAC ==========");
        Serial.print("[TX] Message: ");
        Serial.println(message);
        Serial.println("=================================\n");
    }
}

void setup() {
    // Initialize Serial
    Serial.begin(115200);
    delay(1000);
    
    Serial.println("\n\n╔════════════════════════════════════════╗");
    Serial.println("║  ESP32 NUS FSM Controller v2.0        ║");
    Serial.println("╚════════════════════════════════════════╝\n");
    
    // Setup pins
    pinMode(BUTTON1_PIN, INPUT_PULLUP);
    pinMode(BUTTON2_PIN, INPUT_PULLUP);
    pinMode(LED_PIN, OUTPUT);
    digitalWrite(LED_PIN, LOW);
    
    Serial.println("Hardware Configuration:");
    Serial.println("  Button 1 (FORWARD): GPIO 4");
    Serial.println("  Button 2 (BACK):    GPIO 5");
    Serial.println("  LED:                GPIO 2");
    Serial.println();
    
    // Initialize BLE
    Serial.println("Initializing BLE...");
    BLEDevice::init(DEVICE_NAME);
    
    // Create BLE Server
    pServer = BLEDevice::createServer();
    pServer->setCallbacks(new ServerCallbacks());
    
    // Create BLE Service (Nordic UART Service)
    BLEService *pService = pServer->createService(NUS_SERVICE_UUID);
    
    // Create TX Characteristic (ESP32 → Mac)
    pTxCharacteristic = pService->createCharacteristic(
        NUS_TX_UUID,
        BLECharacteristic::PROPERTY_NOTIFY
    );
    pTxCharacteristic->addDescriptor(new BLE2902());
    
    // Create RX Characteristic (Mac → ESP32)
    pRxCharacteristic = pService->createCharacteristic(
        NUS_RX_UUID,
        BLECharacteristic::PROPERTY_WRITE |
        BLECharacteristic::PROPERTY_WRITE_NR
    );
    pRxCharacteristic->setCallbacks(new RxCallbacks());
    
    // Start service
    pService->start();
    
    // Start advertising
    BLEAdvertising *pAdvertising = BLEDevice::getAdvertising();
    pAdvertising->addServiceUUID(NUS_SERVICE_UUID);
    pAdvertising->setScanResponse(true);
    pAdvertising->setMinPreferred(0x06);
    pAdvertising->setMinPreferred(0x12);
    BLEDevice::startAdvertising();
    
    Serial.println("✓ BLE initialized");
    Serial.println();
    Serial.println("BLE Configuration:");
    Serial.print("  Device Name:  ");
    Serial.println(DEVICE_NAME);
    Serial.println("  Service:      Nordic UART Service (NUS)");
    Serial.print("  Service UUID: ");
    Serial.println(NUS_SERVICE_UUID);
    Serial.println();
    Serial.println("Protocol:");
    Serial.println("  TX → Mac:   BTN1 = Forward, BTN2 = Back");
    Serial.println("  RX ← Mac:   LED_ON, LED_OFF, LED_BLINK, LED_PULSE");
    Serial.println();
    Serial.println("╔════════════════════════════════════════╗");
    Serial.println("║   Ready! Waiting for connection...    ║");
    Serial.println("╚════════════════════════════════════════╝\n");
    
    // LED startup sequence
    for (int i = 0; i < 3; i++) {
        digitalWrite(LED_PIN, HIGH);
        delay(100);
        digitalWrite(LED_PIN, LOW);
        delay(100);
    }
}

void loop() {
    // Handle connection state changes
    if (!deviceConnected && oldDeviceConnected) {
        delay(500);
        oldDeviceConnected = deviceConnected;
    }
    
    if (deviceConnected && !oldDeviceConnected) {
        oldDeviceConnected = deviceConnected;
        Serial.println("\n[Status] Ready to send/receive");
    }
    
    // Only process buttons if connected
    if (deviceConnected) {
        bool btn1 = digitalRead(BUTTON1_PIN);
        bool btn2 = digitalRead(BUTTON2_PIN);
        unsigned long currentTime = millis();
        
        // Button 1 - FORWARD
        if (btn1 == LOW && btn1_last == HIGH) {
            if (currentTime - lastDebounce1 > debounceDelay) {
                sendBLE("BTN1");
                
                // Visual feedback
                digitalWrite(LED_PIN, HIGH);
                delay(100);
                digitalWrite(LED_PIN, LOW);
                
                lastDebounce1 = currentTime;
            }
        }
        
        // Button 2 - BACK
        if (btn2 == LOW && btn2_last == HIGH) {
            if (currentTime - lastDebounce2 > debounceDelay) {
                sendBLE("BTN2");
                
                // Visual feedback
                for (int i = 0; i < 2; i++) {
                    digitalWrite(LED_PIN, HIGH);
                    delay(50);
                    digitalWrite(LED_PIN, LOW);
                    delay(50);
                }
                
                lastDebounce2 = currentTime;
            }
        }
        
        btn1_last = btn1;
        btn2_last = btn2;
    }
    
    delay(10);
}
