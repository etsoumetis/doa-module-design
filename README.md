# EchoVector v2.2 — 8-Mic Acoustic Direction-of-Arrival (DoA) & 9-DoF Compass Module

> **Notice:** This repository is published in **view-only mode** for technical portfolio and engineering review. All rights reserved — see [`LICENSE`](LICENSE). Manufacturing files (Gerbers / Pick-and-Place CPL) are intentionally excluded from this public repository.

**EchoVector v2.2** is a custom 4-layer, 100% single-sided SMT circular hardware module (`Ø 90.0 mm`) designed for autonomous robotics and embedded audio applications. It combines a synchronous **8-microphone digital MEMS array** (`7+1` Prime-Ring geometry), an **STM32H723** 550 MHz Cortex-M7 DSP, a **9-DoF compass/IMU (`ICM-20948`)**, and a wide-range **`3.3V – 9V`** isolated power tree.

| Top Acoustic Baffle (`F.Cu` — Flat, Zero Components) | Bottom Electronics (`B.Cu` — 100% Single-Sided SMT) |
| :---: | :---: |
| ![EchoVector v2.2 Top Baffle](2nd_atmp/exports/EchoVector_v2_3D_Iso_Top.png) | ![EchoVector v2.2 Bottom Electronics](2nd_atmp/exports/EchoVector_v2_3D_Iso_Bottom.png) |

---

## Key Engineering Highlights

- **Acoustic Front-End (`7+1` Prime-Ring Array):**
  - 8× bottom-port **Infineon `IM69D130V01XTSA1`** digital PDM MEMS microphones (`69 dB(A)` SNR, `130 dB SPL` AOP) arranged in a `Ø 70.0 mm` 7-element prime ring + 1 center phase reference (`MK8`).
  - Completely flat top acoustic baffle (`F.Cu` solid ground shield, zero top-side components) to minimize acoustic diffraction.
  - **TI `PCMD3180IRTW`** 8-channel synchronous PDM-to-TDM audio ADC (`48 kHz` simultaneous sampling) over STM32 native SAI TDM-8.
- **On-Board Real-Time DSP & Spatial Latching:**
  - **ST `STM32H723VGT6`** (`550 MHz` ARM Cortex-M7, `1 MB` Flash, `564 KB` SRAM, hardware FPU/DSP) for real-time GCC-PHAT / SRP-PHAT 360° DoA estimation and Delay-and-Sum beamforming.
  - **TDK InvenSense `ICM-20948`** 9-DoF IMU/magnetometer placed in a magnetically quiet zone (`>45 mm` from switching inductor `L1` and USB-C `J1`) so a robot remembers the absolute sound bearing even while rotating around obstacles.
- **Low-Noise Wide-Range Power Architecture (`3.3V – 9V`):**
  - Dual-source Schottky OR-ing (`MBR0520`) supporting seamless power from either **USB-C (`5V`)** or **JST-GH (`3.3V – 9V`)**.
  - **TI `TPS62160DGKR`** 100%-duty buck converter with magnetically shielded `2.2 µH` inductor (`SWPA3015S2R2NT`) feeding dual isolated LDO rails:
    - `+3V3` Digital (`AP2112K-3.3`)
    - `+3.3VA` Ultra-Low-Noise Acoustic (`LP5907MFX-3.3`, `<6.5 µVrms` noise, `82 dB` PSRR + ferrite isolation `FB1`)
- **Minimal 2-Port SMD Connectivity:**
  - **`J1` — Recessed Vertical USB-C 2.0 (`G-Switch GT-USB-7051A` + `USBLC6-2SC6` ESD):** Placed `5.3 mm` inward from the `Ø 90 mm` perimeter (zero overhang, downward vertical cable exit). Operates as a composite **USB Audio Class (UAC) clean beamformed microphone** + **USB CDC 100 Hz DoA telemetry** link for PC / Raspberry Pi.
  - **`J2` — Locking JST-GH 6-Pin SMD (`SM06B-GHS-TB`):** `VIN (3.3–9V)`, `GND`, `I2C_SDA`, `I2C_SCL`, `INT`, `+3V3` (3.3V/5V level-shifted via `BSS138`) for direct microcontroller integration (Arduino / ESP32 / Pixhawk / STM32).
  - Flush `B.Cu` SWD programming test pads (`TP1–TP4`).

---

## Design Verification (KiCad 9.0)

| Check | Tool | Result | Report |
| :--- | :--- | :--- | :--- |
| **Electrical Rules Check (ERC)** | `kicad-cli sch erc --severity-all` | **0 Errors, 0 Warnings** | [`erc_report.txt`](2nd_atmp/exports/erc_report.txt) |
| **Design Rules Check (DRC)** | `kicad-cli pcb drc --schematic-parity` | **0 Violations, 0 Unconnected Pads** | [`drc_report.txt`](2nd_atmp/exports/drc_report.txt) |
| **PCB Stackup & DFM** | 4-Layer FR-4 (`1.60 mm`, `5 mil` min track/gap, `0.20/0.45 mm` vias) | 100% Single-Sided SMT (`B.Cu`) | [`EchoVector_v2_PCB_Layers.pdf`](2nd_atmp/exports/EchoVector_v2_PCB_Layers.pdf) |

---

## Repository Contents

- [`2nd_atmp/EchoVector_v2.kicad_sch`](2nd_atmp/EchoVector_v2.kicad_sch) & [`EchoVector_v2.kicad_pcb`](2nd_atmp/EchoVector_v2.kicad_pcb) — Native KiCad 9 schematic and routed 4-layer PCB.
- [`2nd_atmp/exports/EchoVector_v2_Schematic.pdf`](2nd_atmp/exports/EchoVector_v2_Schematic.pdf) — Full schematic PDF.
- [`2nd_atmp/exports/EchoVector_v2_PCB_Layers.pdf`](2nd_atmp/exports/EchoVector_v2_PCB_Layers.pdf) — All 4 copper layers + silkscreen PDF.
- [`2nd_atmp/exports/EchoVector_v2_BOM_Turnkey.csv`](2nd_atmp/exports/EchoVector_v2_BOM_Turnkey.csv) — Complete Bill of Materials (91 components, 34 unique lines, MPNs & LCSC references).
- [`2nd_atmp/exports/EchoVector_v2_3D_Assembly.step`](2nd_atmp/exports/EchoVector_v2_3D_Assembly.step) — 3D CAD STEP assembly.
- [`2nd_atmp/scripts/`](2nd_atmp/scripts/) — Programmatic KiCad 9 schematic/PCB generation and export automation scripts.

---

## License

Copyright (c) 2026. **All Rights Reserved.** See [`LICENSE`](LICENSE) for view-only evaluation terms.
