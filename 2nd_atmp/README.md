# EchoVector v2.1 (`2nd_atmp`) — Robotics 8-Mic DoA + USB Mic + 9-DoF Compass

**EchoVector v2.1** is a **100% single-sided SMD**, **buttonless**, **antenna-less** acoustic Direction-of-Arrival (DoA) sensor, plug-and-play USB microphone, and 9-DoF compass module engineered for autonomous robots (Raspberry Pi AI + Arduino/MCU).

## Hardware Architecture
- **Acoustic Front-End:** 8× Infineon **`IM69D130`** bottom-port MEMS microphones (69 dB(A) SNR, 7+1 Prime-Ring `R = 35 mm`) → TI **`PCMD3180IRTW`** 8-channel synchronous PDM-to-TDM converter.
- **Main DSP MCU:** **`STM32H723VGT6`** (550 MHz Cortex-M7, double-precision FPU, 1 MB Flash, 564 KB SRAM, native SAI TDM-8, native USB-FS).
- **World-Frame Sound Tracking (Built-in Compass/IMU):** TDK InvenSense **`ICM-20948`** (3-axis Gyro + 3-axis Accel + **3-axis Magnetometer/Compass**, I2C `0x68`) placed in the magnetically quiet North-West zone (>45 mm from buck inductor & USB shell). Locks onto the **absolute compass bearing** of any detected sound (`θ_world = (heading + θ_rel) mod 360°`) so the robot always knows where the sound came from even while turning to avoid obstacles!
- **Wide-Range `3.3V – 9V` Power Supply:** TI **`TPS62160DGKR`** (3–17V 100%-duty-cycle buck → `3.68V` w/ magnetically shielded `2.2 µH` inductor `SWPA3015S2R2NT`) → dual isolated LDOs (`AP2112K-3.3` digital `+3V3` + `LP5907MFX-3.3` `<6.5 µVrms` / 82 dB PSRR acoustic `+3.3VA`).
- **Minimal 2-Port 100% SMD Connectivity (ZERO buttons, ZERO through-hole pins on top baffle!):**
  1. **`J1` — `USB-C 2.0` (Single-Cable Raspberry Pi AI Interface):** Enumerates as a **USB Composite Device**:
     - **USB Audio Class (UAC) Microphone:** Streams real-time beamformed noise-cancelled audio directly to Raspberry Pi AI models (`PyAudio`, `sounddevice`, Whisper, YAMNet) with zero drivers.
     - **USB CDC Virtual Serial:** Streams 100 Hz DoA + Compass world-bearing telemetry.
     - **USB 5V Power** + software-triggered DFU firmware updates.
  2. **`J2` — Locking `JST-GH 6-Pin` SMD Connector (`SM06B-GHS-TB`):**
     - `1: VIN (3.3V – 9V)` | `2: GND` | `3: SDA (3.3V/5V-safe I2C)` | `4: SCL (3.3V/5V-safe I2C)` | `5: INT (3.3V/5V-safe)` | `6: +3V3 OUT`
  3. **`TP1..TP4` — Flush `B.Cu` SWD SMD Test Pads:** `SWDIO, SWCLK, NRST, GND` (zero top-side holes).

## Verification Results (KiCad 9.0.5)
- **ERC (`--severity-all`):** `0` errors, `0` warnings
- **DRC (`--schematic-parity --severity-error`):** `0` violations, `0` unconnected pads, `0` footprint errors

## 1-Click Turnkey PCBA (PCBWay & JLCPCB)
Upload from `exports/`:
1. `EchoVector_v2_Gerbers_PCBA.zip` (4-layer `1.6 mm`, Matte Black, ENIG)
2. `EchoVector_v2_BOM_Turnkey.csv` (Full Manufacturer, MPN & LCSC Part #)
3. `EchoVector_v2_CPL_PickAndPlace.csv` (100% Bottom/Single-Sided SMT)
