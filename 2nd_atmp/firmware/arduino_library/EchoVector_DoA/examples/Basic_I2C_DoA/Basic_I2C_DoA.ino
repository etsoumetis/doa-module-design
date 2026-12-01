/**
 * @file Basic_I2C_DoA.ino
 * @brief Plug-and-Play Arduino UNO / Mega / ESP32 / RP2040 Example for EchoVector v1.0.
 *
 * Wiring (4 Wires via Qwiic OR 2.54mm Header J4 — 3.3V & 5V Safe!):
 *   Arduino 5V (or 3.3V) -> EchoVector VIN (or Qwiic 3V3)
 *   Arduino GND          -> EchoVector GND
 *   Arduino SDA (A4)     -> EchoVector SDA
 *   Arduino SCL (A5)     -> EchoVector SCL
 *   (Optional) Pin 2     <- EchoVector INT (Hardware Wake-on-Sound Interrupt)
 */
#include <Wire.h>
#include <EchoVector_DoA.h>

EchoVector_DoA doaSensor;

void setup() {
    Serial.begin(115200);
    while (!Serial) { delay(10); }

    if (!doaSensor.begin()) {
        Serial.println(F("ERROR: EchoVector v1.0 not detected at 0x2A! Check wiring."));
        while (1) { delay(500); }
    }
    doaSensor.setLedRing(true, 80);
    Serial.println(F("EchoVector v1.0 (7+1 XENSIV TDM Array) Online!"));
}

void loop() {
    EchoVectorReading r;
    if (doaSensor.read(r) && r.vadActive) {
        Serial.print(F("Azimuth: "));
        Serial.print(r.azimuthDeg, 1);
        Serial.print(F(" deg | Elevation: "));
        Serial.print(r.elevationDeg, 1);
        Serial.print(F(" deg | Confidence: "));
        Serial.print(r.confidence * 100.0f, 0);
        Serial.print(F("% | SPL: "));
        Serial.print(r.splDb, 1);
        Serial.println(F(" dBA"));
    }
    delay(50);
}
