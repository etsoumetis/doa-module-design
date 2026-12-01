/**
 * @file EchoVector_DoA.h
 * @brief Official Plug-and-Play Arduino / C++ Driver Library for EchoVector v1.0
 *        8-Microphone (7+1 Prime-Ring) Synchronous TDM Acoustic DoA Sensor Module.
 *
 * Supports:
 *  - I2C / Qwiic / STEMMA QT (Default Slave Address: 0x2A, 3.3V & 5V Safe)
 *  - UART Binary & ASCII/JSON Stream (Default: 115200 baud)
 *
 * License: MIT
 */
#pragma once

#include <Arduino.h>
#include <Wire.h>

#define ECHOVECTOR_DEFAULT_I2C_ADDR 0x2A
#define ECHOVECTOR_DEVICE_ID        0xEC10

// Register Map (I2C / SPI)
enum EchoVectorReg : uint8_t {
    REG_WHO_AM_I        = 0x00, // uint16_t: Returns 0xEC10
    REG_FW_VERSION      = 0x02, // uint16_t: Major.Minor (0x0100 = v1.0)
    REG_STATUS          = 0x04, // Bit0: DRDY, Bit1: VAD_ACTIVE, Bit2: CLIP, Bit7: CODEC_LOCK
    REG_CONFIG          = 0x05, // Bit0: Enable DoA, Bit1: Enable LED Ring, Bit2: Enable INT pin
    REG_AZIMUTH_DEG_X10 = 0x06, // uint16_t: 0..3599 (0.0 deg North CW to 359.9 deg)
    REG_ELEVATION_X10   = 0x08, // int16_t:  0..900  (0.0 deg horizon to 90.0 deg zenith)
    REG_CONFIDENCE_U8   = 0x0A, // uint8_t:  0..255  (SRP-PHAT peak sharpness confidence)
    REG_VAD_PROB_U8     = 0x0B, // uint8_t:  0..255  (Voice/Acoustic Activity probability)
    REG_SPL_DB_X10      = 0x0C, // uint16_t: Calibrated Sound Pressure Level (dBSPL * 10)
    REG_SRC2_AZIM_X10   = 0x0E, // uint16_t: Secondary acoustic source azimuth * 10
    REG_SRC2_CONF_U8    = 0x10, // uint8_t:  Secondary source confidence
    REG_LED_BRIGHTNESS  = 0x11, // uint8_t:  0..255 Compass Ring max brightness
    REG_VAD_THRESHOLD   = 0x12, // uint8_t:  0..255 Hardware INT / VAD trigger threshold
    REG_I2C_NEW_ADDR    = 0x1F  // uint8_t:  Reassign I2C Slave address (persisted in NVS)
};

struct EchoVectorReading {
    float    azimuthDeg;     // 0.0 .. 359.9 deg (0 = North arrow on PCB, clockwise)
    float    elevationDeg;   // 0.0 .. 90.0 deg
    float    confidence;     // 0.0 .. 1.0
    float    splDb;          // Calibrated dBSPL (from IM69D130 -36 dBFS @ 94 dBSPL)
    bool     vadActive;      // Voice / Acoustic event detected
};

class EchoVector_DoA {
public:
    explicit EchoVector_DoA(uint8_t i2cAddr = ECHOVECTOR_DEFAULT_I2C_ADDR, TwoWire& wirePort = Wire)
        : _addr(i2cAddr), _wire(&wirePort) {}

    bool begin() {
        _wire->begin();
        uint16_t id = readU16(REG_WHO_AM_I);
        if (id != ECHOVECTOR_DEVICE_ID) {
            return false;
        }
        // Default: Enable DoA + LED Azimuth Ring + Hardware INT
        writeU8(REG_CONFIG, 0x07);
        return true;
    }

    bool read(EchoVectorReading& out) {
        _wire->beginTransmission(_addr);
        _wire->write(REG_STATUS);
        if (_wire->endTransmission(false) != 0) {
            return false;
        }
        if (_wire->requestFrom(_addr, (uint8_t)10) != 10) {
            return false;
        }
        uint8_t status = _wire->read();
        (void)_wire->read(); // config
        uint16_t az10  = (uint16_t)_wire->read() | ((uint16_t)_wire->read() << 8);
        int16_t  el10  = (int16_t)((uint16_t)_wire->read() | ((uint16_t)_wire->read() << 8));
        uint8_t  conf  = _wire->read();
        uint8_t  vad   = _wire->read();
        uint16_t spl10 = (uint16_t)_wire->read() | ((uint16_t)_wire->read() << 8);

        out.azimuthDeg   = az10 * 0.1f;
        out.elevationDeg = el10 * 0.1f;
        out.confidence   = conf / 255.0f;
        out.splDb        = spl10 * 0.1f;
        out.vadActive    = (status & 0x02) != 0 || (vad > 128);
        return true;
    }

    float getAzimuth() {
        return readU16(REG_AZIMUTH_DEG_X10) * 0.1f;
    }

    float getElevation() {
        return ((int16_t)readU16(REG_ELEVATION_X10)) * 0.1f;
    }

    float getSPL() {
        return readU16(REG_SPL_DB_X10) * 0.1f;
    }

    void setLedRing(bool enable, uint8_t brightness = 64) {
        uint8_t cfg = readU8(REG_CONFIG);
        if (enable) cfg |= 0x02; else cfg &= ~0x02;
        writeU8(REG_CONFIG, cfg);
        writeU8(REG_LED_BRIGHTNESS, brightness);
    }

    void setVadThreshold(uint8_t threshold) {
        writeU8(REG_VAD_THRESHOLD, threshold);
    }

private:
    uint8_t  _addr;
    TwoWire* _wire;

    void writeU8(uint8_t reg, uint8_t val) {
        _wire->beginTransmission(_addr);
        _wire->write(reg);
        _wire->write(val);
        _wire->endTransmission();
    }

    uint8_t readU8(uint8_t reg) {
        _wire->beginTransmission(_addr);
        _wire->write(reg);
        _wire->endTransmission(false);
        _wire->requestFrom(_addr, (uint8_t)1);
        return _wire->available() ? _wire->read() : 0;
    }

    uint16_t readU16(uint8_t reg) {
        _wire->beginTransmission(_addr);
        _wire->write(reg);
        _wire->endTransmission(false);
        _wire->requestFrom(_addr, (uint8_t)2);
        if (_wire->available() < 2) return 0;
        uint16_t lo = _wire->read();
        uint16_t hi = _wire->read();
        return lo | (hi << 8);
    }
};
