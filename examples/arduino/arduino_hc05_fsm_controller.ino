/*
 * Arduino HC-05 BT FSM Controller
 * 
 * Hardware Connections:
 *   - HC-05 VCC → Arduino 5V
 *   - HC-05 GND → Arduino GND
 *   - HC-05 TXD → Arduino Pin 10 (RX)
 *   - HC-05 RXD → Arduino Pin 11 (TX) via voltage divider*
 *   - Button 1 (START): Pin 2 → GND
 *   - Button 2 (CUT):   Pin 3 → GND
 *   - LED:              Pin 13 (built-in)
 * 
 * *Note: HC-05 RX is 3.3V! Use 1kΩ + 2kΩ voltage divider
 *        Arduino TX (5V) → 1kΩ → HC-05 RX → 2kΩ → GND
 * 
 * BT Serial Protocol:
 *   Arduino → Mac:  "BTN1\n" = Start, "BTN2\n" = Cut
 *   Mac → Arduino:  "LED_ON\n", "LED_OFF\n", "LED_BLINK\n"
 * 
 * HC-05 Setup (AT mode):
 *   1. Hold button while powering on
 *   2. AT+NAME=FSM_BT
 *   3. AT+UART=9600,0,0
 *   4. AT+PSWD=1234
 */

#include <SoftwareSerial.h>

// ========== CONFIGURATION ==========
#define BT_RX_PIN 10      // Connect to HC-05 TX
#define BT_TX_PIN 11      // Connect to HC-05 RX (via voltage divider!)
#define BAUDRATE 9600     // HC-05 default baudrate

#define BUTTON1_PIN 2     // START button
#define BUTTON2_PIN 3     // CUT button
#define LED_PIN 13        // Built-in LED

#define DEBUG_MODE true   // Set false to disable debug

// ========== GLOBAL VARIABLES ==========
SoftwareSerial BTSerial(BT_RX_PIN, BT_TX_PIN);

// Button state tracking
bool btn1_last = HIGH;
bool btn2_last = HIGH;
unsigned long lastDebounceTime1 = 0;
unsigned long lastDebounceTime2 = 0;
const unsigned long debounceDelay = 50;

// Command buffer
String commandBuffer = "";

// ========== DEBUG FUNCTIONS ==========
void debugPrint(String msg) {
    if (DEBUG_MODE) {
        Serial.println("[DEBUG] " + msg);
    }
}

void debugPrintBytes(String label, String data) {
    if (DEBUG_MODE) {
        Serial.print("[DEBUG] " + label + " Bytes: ");
        for (unsigned int i = 0; i < data.length(); i++) {
            Serial.print("0x");
            if (data[i] < 16) Serial.print("0");
            Serial.print((byte)data[i], HEX);
            Serial.print(" ");
        }
        Serial.println();
        Serial.println("[DEBUG] " + label + " String: " + data);
    }
}

// ========== COMMAND PROCESSING ==========
void processCommand(String cmd) {
    cmd.trim();  // Remove whitespace
    
    if (cmd.length() == 0) return;
    
    Serial.println("\n========== RECEIVED FROM MAC ==========");
    debugPrintBytes("RX", cmd);
    
    if (cmd == "LED_ON") {
        digitalWrite(LED_PIN, HIGH);
        Serial.println("→ Action: LED turned ON");
    }
    else if (cmd == "LED_OFF") {
        digitalWrite(LED_PIN, LOW);
        Serial.println("→ Action: LED turned OFF");
    }
    else if (cmd == "LED_BLINK") {
        Serial.println("→ Action: LED blinking 3 times");
        for (int i = 0; i < 3; i++) {
            digitalWrite(LED_PIN, HIGH);
            delay(200);
            digitalWrite(LED_PIN, LOW);
            delay(200);
        }
    }
    else if (cmd == "THRESHOLD" || cmd == "LED_PULSE") {
        Serial.println("→ Action: Threshold reached - LED pulse");
        for (int i = 0; i < 3; i++) {
            for (int brightness = 0; brightness < 256; brightness += 5) {
                analogWrite(LED_PIN, brightness);
                delay(5);
            }
            for (int brightness = 255; brightness >= 0; brightness -= 5) {
                analogWrite(LED_PIN, brightness);
                delay(5);
            }
        }
        digitalWrite(LED_PIN, HIGH);
    }
    else {
        Serial.println("→ Unknown command: " + cmd);
    }
    
    Serial.println("=======================================\n");
}

// ========== SETUP ==========
void setup() {
    // Initialize Serial (for debugging)
    Serial.begin(9600);
    delay(1000);
    
    Serial.println("\n\n");
    Serial.println("╔════════════════════════════════════════╗");
    Serial.println("║   Arduino HC-05 FSM Controller v1.0    ║");
    Serial.println("╚════════════════════════════════════════╝");
    Serial.println();
    
    // Setup pins
    pinMode(BUTTON1_PIN, INPUT_PULLUP);
    pinMode(BUTTON2_PIN, INPUT_PULLUP);
    pinMode(LED_PIN, OUTPUT);
    digitalWrite(LED_PIN, LOW);
    
    Serial.println("Hardware Configuration:");
    Serial.println("  Button 1 (START): Pin 2");
    Serial.println("  Button 2 (CUT):   Pin 3");
    Serial.println("  LED:              Pin 13");
    Serial.println("  HC-05 RX:         Pin 10");
    Serial.println("  HC-05 TX:         Pin 11");
    Serial.println();
    
    // Initialize Bluetooth serial
    BTSerial.begin(BAUDRATE);
    Serial.println("✓ Bluetooth serial initialized at " + String(BAUDRATE) + " baud");
    Serial.println();
    
    Serial.println("BT Protocol:");
    Serial.println("  TX (to Mac):   BTN1 = Start, BTN2 = Cut");
    Serial.println("  RX (from Mac): LED_ON, LED_OFF, LED_BLINK");
    Serial.println();
    
    // Connection test
    Serial.println("Testing HC-05 connection...");
    BTSerial.println("HELLO");
    Serial.println("  Sent: HELLO (test message)");
    Serial.println();
    
    Serial.println("╔════════════════════════════════════════╗");
    Serial.println("║   Ready! Pair HC-05 with Mac          ║");
    Serial.println("║   PIN: 1234 (default)                  ║");
    Serial.println("╚════════════════════════════════════════╝");
    Serial.println();
    
    // LED startup sequence
    for (int i = 0; i < 3; i++) {
        digitalWrite(LED_PIN, HIGH);
        delay(100);
        digitalWrite(LED_PIN, LOW);
        delay(100);
    }
}

// ========== MAIN LOOP ==========
void loop() {
    // Process incoming BT data
    while (BTSerial.available()) {
        char c = BTSerial.read();
        
        if (c == '\n' || c == '\r') {
            // End of command
            if (commandBuffer.length() > 0) {
                processCommand(commandBuffer);
                commandBuffer = "";
            }
        } else {
            commandBuffer += c;
        }
    }
    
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
            
            // Send via Bluetooth
            BTSerial.println(message);
            
            Serial.println("→ Sent to Mac via HC-05");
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
            
            // Send via Bluetooth
            BTSerial.println(message);
            
            Serial.println("→ Sent to Mac via HC-05");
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
    
    delay(10);
}
