#!/usr/bin/env python3
"""
Generates the KiCad 9 Schematic (EchoVector_v2.kicad_sch) for EchoVector v2.1 (2nd_atmp):
  - Antenna-less STM32H723VGT6 (550 MHz Cortex-M7, 1 MB Flash, native SAI TDM-8, USB Audio + CDC)
  - TI PCMD3180IRTW 8-channel synchronous PDM-to-TDM converter + 8x Infineon IM69D130 MEMS mics
  - Built-in TDK ICM-20948 9-DoF IMU + 3-Axis Magnetometer (Compass) for world-frame sound tracking
  - Wide-Range 3.3V-9V Power Input: TI TPS62160 (3-17V Buck w/ 100% duty mode -> 3.68V) -> Dual LDOs
  - Minimal 2-Port 100% SMD Connectivity (zero buttons, zero through-hole pins on top baffle!):
      J1: USB-C 2.0 (Single-cable Raspberry Pi USB Microphone + DoA/Compass Telemetry + 5V Power)
      J2: 1x6 Locking JST-GH SMD (VIN 3.3-9V, GND, SDA, SCL, INT, 3V3 — 3.3V/5V-safe I2C)
      TP1..TP4: Flush B.Cu SWD SMD test pads (SWDIO, SWCLK, NRST, GND)
  - Full Manufacturer, MPN, and LCSC part numbers embedded in every symbol (PCBWay & JLCPCB ready)
"""
import math
import os
import re
import uuid

PROJ_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KICAD_SYM_DIR = r"C:\Program Files\KiCad\9.0\share\kicad\symbols"
LOCAL_SYM_FILE = os.path.join(PROJ_DIR, "libs", "EchoVector_Symbols.kicad_sym")
OUT_SCH = os.path.join(PROJ_DIR, "EchoVector_v2.kicad_sch")

ROOT_UUID = "9b2f5c10-2d3e-4a9b-8c41-ec0ef2000002"
PROJECT_NAME = "EchoVector_v2"


def extract_block(text: str, start_idx: int) -> str:
    depth = 0
    in_str = False
    esc = False
    for i in range(start_idx, len(text)):
        c = text[i]
        if esc:
            esc = False
            continue
        if c == "\\":
            esc = True
            continue
        if c == '"':
            in_str = not in_str
        elif not in_str:
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    return text[start_idx : i + 1]
    raise ValueError("Unbalanced parentheses")


def load_flattened_symbol(lib_nickname: str, sym_name: str):
    if lib_nickname == "EchoVector_Symbols":
        lib_path = LOCAL_SYM_FILE
    else:
        lib_path = os.path.join(KICAD_SYM_DIR, f"{lib_nickname}.kicad_sym")

    txt = open(lib_path, encoding="utf-8").read()
    m = re.search(rf'^\t\(symbol\s+"{re.escape(sym_name)}"(?=\s|\n)', txt, re.M)
    if not m:
        raise KeyError(f"Symbol {lib_nickname}:{sym_name} not found in {lib_path}")
    blk = extract_block(txt, m.start() + 1)

    ext_m = re.search(r'\(extends\s+"([^"]+)"\)', blk)
    if ext_m:
        parent_name = ext_m.group(1)
        pm = re.search(rf'^\t\(symbol\s+"{re.escape(parent_name)}"(?=\s|\n)', txt, re.M)
        pblk = extract_block(txt, pm.start() + 1)
        sub_blocks = []
        pos = 0
        while True:
            sm = re.search(rf'\(symbol\s+"{re.escape(parent_name)}_(\d+_\d+)"', pblk[pos:])
            if not sm:
                break
            s_start = pos + sm.start()
            s_blk = extract_block(pblk, s_start)
            s_blk_renamed = s_blk.replace(
                f'(symbol "{parent_name}_', f'(symbol "{sym_name}_', 1
            )
            sub_blocks.append(s_blk_renamed)
            pos = s_start + len(s_blk)

        hdr_opts = []
        for kw in ["(pin_numbers", "(pin_names", "(exclude_from_sim", "(in_bom", "(on_board"]:
            kidx = pblk.find(kw)
            if kidx != -1 and kw not in blk:
                hdr_opts.append("\t\t" + extract_block(pblk, kidx))

        blk_no_ext = re.sub(r'\s*\(extends\s+"[^"]+"\)', "", blk, count=1)
        first_nl = blk_no_ext.find("\n")
        blk = (
            blk_no_ext[: first_nl + 1]
            + ("\n".join(hdr_opts) + "\n" if hdr_opts else "")
            + blk_no_ext[first_nl + 1 : blk_no_ext.rfind(")")]
            + "\n\t\t"
            + "\n\t\t".join(sub_blocks)
            + "\n\t)"
        )

    embedded = blk.replace(f'(symbol "{sym_name}"', f'(symbol "{lib_nickname}:{sym_name}"', 1)

    unit_pins = {}
    pos = 0
    while True:
        sm = re.search(rf'\(symbol\s+"{re.escape(sym_name)}_(\d+)_(\d+)"', embedded[pos:])
        if not sm:
            break
        u_num = int(sm.group(1))
        s_start = pos + sm.start()
        s_blk = extract_block(embedded, s_start)
        pos = s_start + len(s_blk)

        ppos = 0
        while True:
            pm = re.search(r"\(pin\s+(\S+)\s+\S+", s_blk[ppos:])
            if not pm:
                break
            ptype = pm.group(1)
            p_start = ppos + pm.start()
            p_blk = extract_block(s_blk, p_start)
            ppos = p_start + len(p_blk)

            at_m = re.search(r"\(at\s+([0-9.-]+)\s+([0-9.-]+)\s+([0-9.-]+)\)", p_blk)
            nm_m = re.search(r'\(name\s+"([^"]*)"', p_blk)
            nu_m = re.search(r'\(number\s+"([^"]*)"', p_blk)
            px, py, prot = float(at_m.group(1)), float(at_m.group(2)), float(at_m.group(3))
            pname = nm_m.group(1) if nm_m else ""
            pnum = nu_m.group(1) if nu_m else ""

            target_u = 1 if u_num == 0 else u_num
            unit_pins.setdefault(target_u, {})[pnum] = (px, py, prot, pname, ptype)

    return embedded, unit_pins


class PlacedSymbol:
    def __init__(self, builder, lib_id, ref, val, fp, x, y, rot, unit, unit_pins, in_bom=True, mfr="", mpn="", lcsc=""):
        self.builder = builder
        self.lib_id = lib_id
        self.ref = ref
        self.val = val
        self.fp = fp
        self.x = round(x, 4)
        self.y = round(y, 4)
        self.rot = rot % 360
        self.unit = unit
        self.pins = unit_pins[unit]
        self.in_bom = in_bom
        self.mfr = mfr
        self.mpn = mpn
        self.lcsc = lcsc
        self.uuid = builder.next_uuid(f"sym:{ref}:u{unit}:{x}:{y}")

    def pin_xy_and_outward(self, pin_num: str):
        px, py, prot, _, _ = self.pins[str(pin_num)]
        rad = math.radians(self.rot)
        c, s = round(math.cos(rad)), round(math.sin(rad))
        rx = px * c - py * s
        ry = px * s + py * c
        wx = round(self.x + rx, 4)
        wy = round(self.y - ry, 4)
        out_deg_lib = (prot + self.rot + 180) % 360
        orad = math.radians(out_deg_lib)
        odx = round(math.cos(orad))
        ody = -round(math.sin(orad))
        return wx, wy, odx, ody


class SchematicBuilder:
    def __init__(self):
        self._uid_counter = 0
        self.lib_cache = {}
        self.embedded_libs = []
        self.symbols = []
        self.wires = []
        self.wire_set = set()
        self.junctions = set()
        self.labels = []
        self.ncs = set()
        self.graphics = []
        self.pwr_idx = 1

    def next_uuid(self, tag: str) -> str:
        self._uid_counter += 1
        return str(uuid.uuid5(uuid.NAMESPACE_OID, f"EchoVector_v2_1_sch:{self._uid_counter}:{tag}"))

    def ensure_lib(self, lib_id: str):
        if lib_id not in self.lib_cache:
            lib_nick, sym_name = lib_id.split(":", 1)
            emb, upins = load_flattened_symbol(lib_nick, sym_name)
            self.lib_cache[lib_id] = upins
            self.embedded_libs.append(emb)
        return self.lib_cache[lib_id]

    def place(self, lib_id, ref, val, fp, x, y, rot=0, unit=1, in_bom=True,
              ref_offset=(0.0, -5.08), val_offset=(0.0, 5.08), hide_val=False,
              mfr="", mpn="", lcsc="") -> PlacedSymbol:
        upins = self.ensure_lib(lib_id)
        ps = PlacedSymbol(self, lib_id, ref, val, fp, x, y, rot, unit, upins, in_bom=in_bom, mfr=mfr, mpn=mpn, lcsc=lcsc)
        ps.ref_offset = ref_offset
        ps.val_offset = val_offset
        ps.hide_val = hide_val
        self.symbols.append(ps)
        return ps

    def add_wire(self, x1, y1, x2, y2):
        x1, y1, x2, y2 = round(x1, 4), round(y1, 4), round(x2, 4), round(y2, 4)
        if x1 == x2 and y1 == y2:
            return
        key = tuple(sorted([(x1, y1), (x2, y2)]))
        if key in self.wire_set:
            return
        self.wire_set.add(key)
        self.wires.append((x1, y1, x2, y2, self.next_uuid(f"w:{x1}:{y1}:{x2}:{y2}")))

    def add_label(self, net, x, y, rot=0):
        self.labels.append((net, round(x, 4), round(y, 4), rot, self.next_uuid(f"lbl:{net}:{x}:{y}")))

    def add_nc(self, inst: PlacedSymbol, pin_num: str):
        wx, wy, _, _ = inst.pin_xy_and_outward(pin_num)
        self.ncs.add((wx, wy))

    def add_pwr(self, pwr_name, x, y, rot=0):
        ref = f"#PWR{self.pwr_idx:03d}"
        self.pwr_idx += 1
        return self.place(f"power:{pwr_name}", ref, pwr_name, "", x, y, rot=rot, in_bom=False,
                          ref_offset=(0.0, 0.0), val_offset=(0.0, -3.5 if pwr_name != "GND" else 3.5))

    def add_pwr_flag(self, x, y):
        ref = f"#FLG{self.pwr_idx:03d}"
        self.pwr_idx += 1
        return self.place("power:PWR_FLAG", ref, "PWR_FLAG", "", x, y, rot=0, in_bom=False,
                          ref_offset=(0.0, 0.0), val_offset=(0.0, -3.5))

    def stub(self, inst: PlacedSymbol, pin_num: str, net: str, length: float = 5.08):
        wx, wy, odx, ody = inst.pin_xy_and_outward(pin_num)
        ex = round(wx + odx * length, 4)
        ey = round(wy + ody * length, 4)
        self.add_wire(wx, wy, ex, ey)
        if net in ("GND", "+3V3", "+5V", "+3.3VA"):
            rot = 0
            if net == "GND":
                if ody == -1: rot = 180
                elif odx == 1: rot = 90
                elif odx == -1: rot = 270
            else:
                if ody == 1: rot = 180
                elif odx == -1: rot = 90
                elif odx == 1: rot = 270
            self.add_pwr(net, ex, ey, rot=rot)
        else:
            lrot = 0 if odx >= 0 else 180
            if ody != 0 and odx == 0:
                lrot = 90 if ody < 0 else 270
            self.add_label(net, ex, ey, rot=lrot)
        return ex, ey

    def add_box(self, x1, y1, x2, y2, title):
        u1 = self.next_uuid(f"rect:{title}")
        u2 = self.next_uuid(f"txt:{title}")
        self.graphics.append(
            f'\t(rectangle (start {x1:.2f} {y1:.2f}) (end {x2:.2f} {y2:.2f})\n'
            f'\t\t(stroke (width 0.254) (type dash) (color 40 90 160 1))\n'
            f'\t\t(fill (type none))\n'
            f'\t\t(uuid "{u1}")\n'
            f'\t)'
        )
        self.graphics.append(
            f'\t(text "{title}" (exclude_from_sim no) (at {x1 + 2.54:.2f} {y1 + 4.5:.2f} 0)\n'
            f'\t\t(effects (font (size 2.2 2.2) (thickness 0.35) (bold yes)) (justify left))\n'
            f'\t\t(uuid "{u2}")\n'
            f'\t)'
        )

    def render(self) -> str:
        lines = [
            '(kicad_sch',
            '\t(version 20250114)',
            '\t(generator "echovector_v2_gen")',
            '\t(generator_version "2.1")',
            f'\t(uuid "{ROOT_UUID}")',
            '\t(paper "A1")',
            '\t(title_block',
            '\t\t(title "EchoVector v2.1 - Robotics 8-Mic DoA + USB Mic + 9-DoF Compass")',
            '\t\t(date "2026-11-27")',
            '\t\t(rev "2.1")',
            '\t\t(company "EchoVector Open Hardware")',
            '\t\t(comment 1 "STM32H723VGT6 + PCMD3180IRTW + 8x IM69D130 + ICM-20948 9-DoF Compass")',
            '\t\t(comment 2 "3.3V-9V Wide-Range TPS62160 Buck -> Dual LDO | 100% SMD Single-Sided")',
            '\t\t(comment 3 "2-Port Minimal I/O: USB-C (RPi Audio+Telemetry) + JST-GH 6P (3.3-9V+I2C)")',
            '\t)',
            '\t(lib_symbols',
        ]
        for emb in self.embedded_libs:
            lines.append("\t\t" + emb.replace("\n", "\n\t"))
        lines.append("\t)")

        for g in self.graphics:
            lines.append(g)
        for x, y in sorted(self.ncs):
            nu = self.next_uuid(f"nc:{x}:{y}")
            lines.append(f'\t(no_connect (at {x:.4f} {y:.4f}) (uuid "{nu}"))')
        for x1, y1, x2, y2, wu in self.wires:
            lines.append(
                f'\t(wire (pts (xy {x1:.4f} {y1:.4f}) (xy {x2:.4f} {y2:.4f}))\n'
                f'\t\t(stroke (width 0) (type default))\n'
                f'\t\t(uuid "{wu}")\n'
                f'\t)'
            )
        for net, x, y, rot, lu in self.labels:
            just = "left bottom" if rot == 0 else ("right bottom" if rot == 180 else "left bottom")
            lines.append(
                f'\t(label "{net}" (at {x:.4f} {y:.4f} {rot}) (fields_autoplaced yes)\n'
                f'\t\t(effects (font (size 1.27 1.27)) (justify {just}))\n'
                f'\t\t(uuid "{lu}")\n'
                f'\t)'
            )
        for ps in self.symbols:
            rx, ry = ps.x + ps.ref_offset[0], ps.y + ps.ref_offset[1]
            vx, vy = ps.x + ps.val_offset[0], ps.y + ps.val_offset[1]
            is_pwr = ps.ref.startswith("#")
            ref_hide = " (hide yes)" if is_pwr else ""
            val_hide = " (hide yes)" if ps.hide_val else ""
            lines.append(
                f'\t(symbol (lib_id "{ps.lib_id}") (at {ps.x:.4f} {ps.y:.4f} {ps.rot}) (unit {ps.unit})\n'
                f'\t\t(exclude_from_sim no) (in_bom {"yes" if ps.in_bom else "no"}) (on_board {"yes" if ps.in_bom else "no"}) (dnp no)\n'
                f'\t\t(uuid "{ps.uuid}")\n'
                f'\t\t(property "Reference" "{ps.ref}" (at {rx:.4f} {ry:.4f} 0) (effects (font (size 1.27 1.27)){ref_hide}))\n'
                f'\t\t(property "Value" "{ps.val}" (at {vx:.4f} {vy:.4f} 0) (effects (font (size 1.27 1.27)){val_hide}))\n'
                f'\t\t(property "Footprint" "{ps.fp}" (at {ps.x:.4f} {ps.y:.4f} 0) (effects (font (size 1.27 1.27)) (hide yes)))\n'
                f'\t\t(property "Datasheet" "~" (at {ps.x:.4f} {ps.y:.4f} 0) (effects (font (size 1.27 1.27)) (hide yes)))\n'
                f'\t\t(property "Manufacturer" "{ps.mfr}" (at {ps.x:.4f} {ps.y:.4f} 0) (effects (font (size 1.27 1.27)) (hide yes)))\n'
                f'\t\t(property "MPN" "{ps.mpn}" (at {ps.x:.4f} {ps.y:.4f} 0) (effects (font (size 1.27 1.27)) (hide yes)))\n'
                f'\t\t(property "LCSC" "{ps.lcsc}" (at {ps.x:.4f} {ps.y:.4f} 0) (effects (font (size 1.27 1.27)) (hide yes)))'
            )
            for pnum in sorted(ps.pins.keys()):
                pu = self.next_uuid(f"pin:{ps.ref}:u{ps.unit}:{pnum}")
                lines.append(f'\t\t(pin "{pnum}" (uuid "{pu}"))')
            lines.append(
                f'\t\t(instances (project "{PROJECT_NAME}" (path "/{ROOT_UUID}" (reference "{ps.ref}") (unit {ps.unit}))))\n\t)'
            )
        lines.append('\t(sheet_instances (path "/" (page "1")))')
        lines.append(")")
        return "\n".join(lines) + "\n"


def build():
    sb = SchematicBuilder()

    R_FP = "Resistor_SMD:R_0603_1608Metric"
    C_FP = "Capacitor_SMD:C_0603_1608Metric"
    FB_FP = "Inductor_SMD:L_0603_1608Metric"

    def place_r(ref, val, x, y, rot=0, mpn="", lcsc="", mfr="UNI-ROYAL"):
        return sb.place("Device:R", ref, val, R_FP, x, y, rot=rot, mfr=mfr, mpn=mpn, lcsc=lcsc)

    def place_c(ref, val, x, y, rot=0, mpn="", lcsc="", mfr="Samsung Electro-Mechanics"):
        return sb.place("Device:C", ref, val, C_FP, x, y, rot=rot, mfr=mfr, mpn=mpn, lcsc=lcsc)

    # =========================================================================
    # BLOCK 1: USB-C, 3.3V-9V WIDE-RANGE BUCK (TPS62160) & DUAL ISOLATED LDOs
    # =========================================================================
    sb.add_box(20.32, 20.32, 236.22, 185.42, "1. USB-C, 3.3V-9V WIDE-RANGE BUCK (TPS62160) & DUAL ISOLATED LDOs")

    j1 = sb.place(
        "Connector:USB_C_Receptacle_USB2.0_16P",
        "J1", "USB_C_2.0_Vertical",
        "EchoVector_Footprints:USB_C_Receptacle_G-Switch_GT-USB-7051A_Vertical",
        48.26, 63.50,
        mfr="G-Switch", mpn="GT-USB-7051A", lcsc="C2843970",
    )
    sb.stub(j1, "A1", "GND")
    sb.stub(j1, "S1", "GND")
    sb.stub(j1, "A4", "VBUS_USB")
    sb.stub(j1, "A5", "USB_CC1")
    sb.stub(j1, "B5", "USB_CC2")
    sb.stub(j1, "A6", "USB_DP_RAW")
    sb.stub(j1, "B6", "USB_DP_RAW")
    sb.stub(j1, "A7", "USB_DN_RAW")
    sb.stub(j1, "B7", "USB_DN_RAW")
    sb.add_nc(j1, "A8")
    sb.add_nc(j1, "B8")

    r1 = place_r("R1", "5.1k", 33.02, 104.14, mpn="0603WAF5101T5E", lcsc="C23186")
    sb.stub(r1, "1", "USB_CC1"); sb.stub(r1, "2", "GND")
    r2 = place_r("R2", "5.1k", 48.26, 104.14, mpn="0603WAF5101T5E", lcsc="C23186")
    sb.stub(r2, "1", "USB_CC2"); sb.stub(r2, "2", "GND")

    u4 = sb.place(
        "Power_Protection:USBLC6-2SC6",
        "U4", "USBLC6-2SC6", "Package_TO_SOT_SMD:SOT-23-6",
        88.90, 63.50,
        mfr="STMicroelectronics", mpn="USBLC6-2SC6", lcsc="C7519",
    )
    sb.stub(u4, "1", "USB_DP_RAW"); sb.stub(u4, "2", "GND"); sb.stub(u4, "3", "USB_DN_RAW")
    sb.stub(u4, "4", "USB_D-"); sb.stub(u4, "5", "VBUS_USB"); sb.stub(u4, "6", "USB_D+")

    # Schottky OR-ing: USB 5V + External 3.3V-9V -> VIN_RAW
    d1 = sb.place("Device:D_Schottky", "D1", "MBR0520", "Diode_SMD:D_SOD-123", 121.92, 43.18,
                  mfr="ON Semiconductor", mpn="MBR0520LT1G", lcsc="C125972")
    sb.stub(d1, "2", "VBUS_USB"); sb.stub(d1, "1", "VIN_RAW")

    d2 = sb.place("Device:D_Schottky", "D2", "MBR0520", "Diode_SMD:D_SOD-123", 121.92, 58.42,
                  mfr="ON Semiconductor", mpn="MBR0520LT1G", lcsc="C125972")
    sb.stub(d2, "2", "VIN_EXT"); sb.stub(d2, "1", "VIN_RAW")

    # Stage 1: TI TPS62160DGKR (3.0V-17V Wide-Input 100%-Duty Buck -> 3.68V VBUCK)
    u7 = sb.place(
        "Regulator_Switching:TPS62160DGK",
        "U7", "TPS62160DGKR", "Package_SO:MSOP-8_3x3mm_P0.65mm",
        152.40, 88.90,
        mfr="Texas Instruments", mpn="TPS62160DGKR", lcsc="C132292",
    )
    sb.stub(u7, "1", "GND")
    sb.stub(u7, "2", "VIN_RAW")
    sb.stub(u7, "3", "VIN_RAW")
    sb.stub(u7, "4", "GND")
    sb.stub(u7, "5", "BUCK_FB")
    sb.stub(u7, "6", "VBUCK_3V7")
    sb.stub(u7, "7", "BUCK_SW")
    sb.add_nc(u7, "8")

    # Shielded 2.2uH power inductor (SWPA3015S2R2NT, magnetically shielded for compass!)
    l1 = sb.place(
        "Device:L", "L1", "2.2uH", "Inductor_SMD:L_Wuerth_MAPI-3015",
        182.88, 88.90, rot=90,
        mfr="Sunlord", mpn="SWPA3015S2R2NT", lcsc="C492412",
    )
    sb.stub(l1, "1", "BUCK_SW"); sb.stub(l1, "2", "VBUCK_3V7")

    # Buck Input/Output caps (16V rated!) & Feedback Divider (360k/100k -> 3.68V)
    c38 = place_c("C38", "10uF_16V", 121.92, 88.90, mpn="CL10A106MO8NQNC", lcsc="C19702")
    sb.stub(c38, "1", "VIN_RAW"); sb.stub(c38, "2", "GND")
    c39 = place_c("C39", "100nF", 134.62, 88.90, mpn="CL10B104KB8NNNC", lcsc="C14663")
    sb.stub(c39, "1", "VIN_RAW"); sb.stub(c39, "2", "GND")
    c40 = place_c("C40", "10uF", 200.66, 88.90, mpn="CL10A106KP8NNNC", lcsc="C19702")
    sb.stub(c40, "1", "VBUCK_3V7"); sb.stub(c40, "2", "GND")
    c41 = place_c("C41", "10uF", 213.36, 88.90, mpn="CL10A106KP8NNNC", lcsc="C19702")
    sb.stub(c41, "1", "VBUCK_3V7"); sb.stub(c41, "2", "GND")

    r26 = place_r("R26", "360k", 162.56, 114.30, mpn="0603WAF3603T5E", lcsc="C23149")
    sb.stub(r26, "1", "VBUCK_3V7"); sb.stub(r26, "2", "BUCK_FB")
    r27 = place_r("R27", "100k", 177.80, 114.30, mpn="0603WAF1003T5E", lcsc="C25803")
    sb.stub(r27, "1", "BUCK_FB"); sb.stub(r27, "2", "GND")

    # Power flags for ERC
    for lbl, px in [("VBUS_USB", 33.02), ("VIN_EXT", 53.34), ("VIN_RAW", 73.66),
                    ("VBUCK_3V7", 93.98), ("VIN_ANA", 114.30), ("VDDA_MCU", 134.62)]:
        sb.add_label(lbl, px, 175.26)
        sb.add_pwr_flag(px, 175.26)
    sb.add_pwr("GND", 154.94, 175.26)
    sb.add_pwr_flag(154.94, 175.26)

    # Stage 2A: Digital LDO AP2112K-3.3 (3.68V -> +3V3)
    u1 = sb.place("Regulator_Linear:AP2112K-3.3", "U1", "AP2112K-3.3", "Package_TO_SOT_SMD:SOT-23-5",
                  198.12, 48.26, mfr="Diodes Incorporated", mpn="AP2112K-3.3TRG1", lcsc="C51118")
    sb.stub(u1, "1", "VBUCK_3V7"); sb.stub(u1, "2", "GND"); sb.stub(u1, "3", "VBUCK_3V7")
    sb.add_nc(u1, "4"); sb.stub(u1, "5", "+3V3")

    c1 = place_c("C1", "10uF", 180.34, 68.58, mpn="CL10A106KP8NNNC", lcsc="C19702")
    sb.stub(c1, "1", "VBUCK_3V7"); sb.stub(c1, "2", "GND")
    c3 = place_c("C3", "10uF", 210.82, 68.58, mpn="CL10A106KP8NNNC", lcsc="C19702")
    sb.stub(c3, "1", "+3V3"); sb.stub(c3, "2", "GND")
    c4 = place_c("C4", "100nF", 223.52, 68.58, mpn="CL10B104KB8NNNC", lcsc="C14663")
    sb.stub(c4, "1", "+3V3"); sb.stub(c4, "2", "GND")

    # Stage 2B: Ferrite + Ultra-Low-Noise Acoustic LDO LP5907MFX-3.3 (82 dB PSRR -> +3.3VA)
    fb1 = sb.place("Device:FerriteBead", "FB1", "120R@100MHz", FB_FP, 152.40, 142.24, rot=90,
                   mfr="Murata Electronics", mpn="BLM18PG121SN1D", lcsc="C14709")
    sb.stub(fb1, "1", "VBUCK_3V7"); sb.stub(fb1, "2", "VIN_ANA")

    u2 = sb.place("Regulator_Linear:LP5907MFX-3.3", "U2", "LP5907MFX-3.3", "Package_TO_SOT_SMD:SOT-23-5",
                  198.12, 142.24, mfr="Texas Instruments", mpn="LP5907MFX-3.3/NOPB", lcsc="C80670")
    sb.stub(u2, "1", "VIN_ANA"); sb.stub(u2, "2", "GND"); sb.stub(u2, "3", "VIN_ANA")
    sb.add_nc(u2, "4"); sb.stub(u2, "5", "+3.3VA")

    c5 = place_c("C5", "1uF", 177.80, 165.10, mpn="CL10A105KB8NNNC", lcsc="C15849")
    sb.stub(c5, "1", "VIN_ANA"); sb.stub(c5, "2", "GND")
    c6 = place_c("C6", "1uF", 205.74, 165.10, mpn="CL10A105KB8NNNC", lcsc="C15849")
    sb.stub(c6, "1", "+3.3VA"); sb.stub(c6, "2", "GND")
    c7 = place_c("C7", "100nF", 218.44, 165.10, mpn="CL10B104KB8NNNC", lcsc="C14663")
    sb.stub(c7, "1", "+3.3VA"); sb.stub(c7, "2", "GND")

    # MCU Analog VDDA Ferrite Filter
    fb2 = sb.place("Device:FerriteBead", "FB2", "120R@100MHz", FB_FP, 48.26, 142.24, rot=90,
                   mfr="Murata Electronics", mpn="BLM18PG121SN1D", lcsc="C14709")
    sb.stub(fb2, "1", "+3V3"); sb.stub(fb2, "2", "VDDA_MCU")
    c8 = place_c("C8", "1uF", 76.20, 142.24, mpn="CL10A105KB8NNNC", lcsc="C15849")
    sb.stub(c8, "1", "VDDA_MCU"); sb.stub(c8, "2", "GND")
    c9 = place_c("C9", "100nF", 88.90, 142.24, mpn="CL10B104KB8NNNC", lcsc="C14663")
    sb.stub(c9, "1", "VDDA_MCU"); sb.stub(c9, "2", "GND")

    # =========================================================================
    # BLOCK 2: 8x INFINEON IM69D130 MEMS MICROPHONES (7+1 PRIME-RING)
    # =========================================================================
    sb.add_box(20.32, 193.04, 236.22, 388.62, "2. 8x INFINEON IM69D130 MEMS ARRAY (7+1 PRIME-RING, BOTTOM-PORT)")

    c10 = place_c("C10", "10uF", 38.10, 215.90, mpn="CL10A106KP8NNNC", lcsc="C19702")
    sb.stub(c10, "1", "+3.3VA"); sb.stub(c10, "2", "GND")

    mic_cfg = [
        ("MK1", "PDM_D1", "PDM_CLK1", "GND",    "C11", 71.12,  226.06),
        ("MK2", "PDM_D1", "PDM_CLK1", "+3.3VA", "C12", 167.64, 226.06),
        ("MK3", "PDM_D2", "PDM_CLK2", "GND",    "C13", 71.12,  266.70),
        ("MK4", "PDM_D2", "PDM_CLK2", "+3.3VA", "C14", 167.64, 266.70),
        ("MK5", "PDM_D3", "PDM_CLK3", "GND",    "C15", 71.12,  307.34),
        ("MK6", "PDM_D3", "PDM_CLK3", "+3.3VA", "C16", 167.64, 307.34),
        ("MK7", "PDM_D4", "PDM_CLK4", "GND",    "C17", 71.12,  347.98),
        ("MK8", "PDM_D4", "PDM_CLK4", "+3.3VA", "C18", 167.64, 347.98),
    ]
    for mref, dnet, clknet, selnet, cref, mx, my in mic_cfg:
        mk = sb.place("EchoVector_Symbols:IM69D130", mref, "IM69D130",
                      "EchoVector_Footprints:Infineon_IM69D130_AcousticPort", mx, my,
                      mfr="Infineon Technologies", mpn="IM69D130V01XTSA1", lcsc="C2918207")
        sb.stub(mk, "1", dnet); sb.stub(mk, "2", "+3.3VA"); sb.stub(mk, "3", clknet)
        sb.stub(mk, "4", selnet); sb.stub(mk, "5", "GND")
        cm = place_c(cref, "100nF", mx + 33.02, my, mpn="CL10B104KB8NNNC", lcsc="C14663")
        sb.stub(cm, "1", "+3.3VA"); sb.stub(cm, "2", "GND")

    # =========================================================================
    # BLOCK 3: TI PCMD3180IRTW 8-CH PDM-TO-TDM CONVERTER
    # =========================================================================
    sb.add_box(246.38, 20.32, 439.42, 228.60, "3. TI PCMD3180IRTW 8-CH SYNCHRONOUS PDM-TO-TDM CONVERTER")

    u3 = sb.place(
        "EchoVector_Symbols:PCMD3180IRTW", "U3", "PCMD3180IRTW",
        "Package_DFN_QFN:Texas_RTW_WQFN-24-1EP_4x4mm_P0.5mm_EP2.7x2.7mm_ThermalVias",
        335.28, 101.60,
        mfr="Texas Instruments", mpn="PCMD3180IRTW", lcsc="C2827254",
    )
    sb.stub(u3, "1", "+3.3VA"); sb.stub(u3, "19", "+3V3"); sb.stub(u3, "4", "GND"); sb.stub(u3, "25", "GND")
    sb.stub(u3, "2", "PCMD_AREG"); sb.stub(u3, "3", "PCMD_VREF"); sb.stub(u3, "5", "PCMD_MBIAS"); sb.stub(u3, "24", "PCMD_DREG")
    sb.stub(u3, "6", "PDM_D1"); sb.stub(u3, "7", "PDM_CLK1_SRC")
    sb.stub(u3, "8", "PDM_D2"); sb.stub(u3, "9", "PDM_CLK2_SRC")
    sb.stub(u3, "10", "PDM_D3"); sb.stub(u3, "11", "PDM_CLK3_SRC")
    sb.stub(u3, "12", "PDM_D4"); sb.stub(u3, "13", "PDM_CLK4_SRC")
    sb.stub(u3, "14", "ADC_SHDNZ"); sb.stub(u3, "15", "GND"); sb.stub(u3, "16", "GND")
    sb.stub(u3, "17", "INT_SCL"); sb.stub(u3, "18", "INT_SDA"); sb.add_nc(u3, "20")
    sb.stub(u3, "21", "TDM_DOUT_SRC"); sb.stub(u3, "22", "TDM_BCLK_SRC"); sb.stub(u3, "23", "TDM_FSYNC_SRC")

    for cref, val, net, cx, mpn, lcsc in [
        ("C19", "100nF", "+3.3VA",     254.00, "CL10B104KB8NNNC", "C14663"),
        ("C20", "1uF",   "+3.3VA",     264.16, "CL10A105KB8NNNC", "C15849"),
        ("C21", "100nF", "+3V3",       274.32, "CL10B104KB8NNNC", "C14663"),
        ("C22", "10uF",  "PCMD_AREG",  284.48, "CL10A106KP8NNNC", "C19702"),
        ("C23", "10uF",  "PCMD_DREG",  294.64, "CL10A106KP8NNNC", "C19702"),
        ("C36", "1uF",   "PCMD_VREF",  304.80, "CL10A105KB8NNNC", "C15849"),
        ("C37", "1uF",   "PCMD_MBIAS", 314.96, "CL10A105KB8NNNC", "C15849"),
    ]:
        cc = place_c(cref, val, cx, 198.12, mpn=mpn, lcsc=lcsc)
        sb.stub(cc, "1", net); sb.stub(cc, "2", "GND")

    for rref, n1, n2, rx, ry in [
        ("R10", "PDM_CLK1_SRC",  "PDM_CLK1",  335.28, 175.26),
        ("R11", "PDM_CLK2_SRC",  "PDM_CLK2",  353.06, 175.26),
        ("R12", "PDM_CLK3_SRC",  "PDM_CLK3",  370.84, 175.26),
        ("R13", "PDM_CLK4_SRC",  "PDM_CLK4",  388.62, 175.26),
        ("R14", "TDM_BCLK_SRC",  "TDM_BCLK",  335.28, 203.20),
        ("R15", "TDM_FSYNC_SRC", "TDM_FSYNC", 353.06, 203.20),
        ("R16", "TDM_DOUT_SRC",  "TDM_DOUT",  370.84, 203.20),
    ]:
        rr = place_r(rref, "33R", rx, ry, mpn="0603WAF330JT5E", lcsc="C23140")
        sb.stub(rr, "1", n1); sb.stub(rr, "2", n2)

    r17 = place_r("R17", "4.7k", 406.40, 175.26, mpn="0603WAF4701T5E", lcsc="C23162")
    sb.stub(r17, "1", "+3V3"); sb.stub(r17, "2", "INT_SCL")
    r18 = place_r("R18", "4.7k", 421.64, 175.26, mpn="0603WAF4701T5E", lcsc="C23162")
    sb.stub(r18, "1", "+3V3"); sb.stub(r18, "2", "INT_SDA")
    r19 = place_r("R19", "10k", 406.40, 203.20, mpn="0603WAF1002T5E", lcsc="C25804")
    sb.stub(r19, "1", "+3V3"); sb.stub(r19, "2", "ADC_SHDNZ")

    # =========================================================================
    # BLOCK 4: STM32H723VGT6 DSP MCU (BUTTONLESS, USB AUDIO + CDC + SAI TDM-8)
    # =========================================================================
    sb.add_box(452.12, 20.32, 746.76, 388.62, "4. STM32H723VGT6 (550 MHz CORTEX-M7, USB AUDIO MIC + DOA/COMPASS FUSION)")

    u5 = sb.place(
        "MCU_ST_STM32H7:STM32H723VGTx", "U5", "STM32H723VGT6",
        "Package_QFP:LQFP-100_14x14mm_P0.5mm",
        599.44, 177.80,
        mfr="STMicroelectronics", mpn="STM32H723VGT6", lcsc="C2847506",
    )
    stm_nets = {
        "3": "TDM_FSYNC",       # PE4 = SAI1_FS_A
        "4": "TDM_BCLK",        # PE5 = SAI1_SCK_A
        "5": "TDM_DOUT",        # PE6 = SAI1_SD_A
        "6": "+3V3",            # VBAT
        "10": "GND",            # VSS
        "11": "+3V3",           # VDD
        "12": "HSE_IN",         # PH0
        "13": "HSE_OUT",        # PH1
        "14": "MCU_NRST",       # NRST
        "15": "HOST_INT_3V3",   # PC0
        "16": "ADC_SHDNZ",      # PC1
        "17": "STATUS_LED",     # PC2_C
        "19": "GND",            # VSSA
        "20": "VDDA_MCU",       # VREF+
        "21": "VDDA_MCU",       # VDDA
        "22": "IMU_INT",        # PA0 = ICM-20948 INT1
        "26": "GND",            # VSS
        "27": "+3V3",           # VDD
        "46": "HOST_SCL_3V3",   # PB10 = I2C2_SCL
        "47": "HOST_SDA_3V3",   # PB11 = I2C2_SDA
        "48": "STM_VCAP1",      # VCAP1
        "49": "GND",            # VSS
        "50": "+3V3",           # VDD
        "70": "USB_D-",         # PA11
        "71": "USB_D+",         # PA12
        "72": "SWDIO",          # PA13
        "73": "STM_VCAP2",      # VCAP2
        "74": "GND",            # VSS
        "75": "+3V3",           # VDD
        "76": "SWCLK",          # PA14
        "92": "INT_SCL",        # PB6 = I2C1_SCL (PCMD3180 + ICM-20948)
        "93": "INT_SDA",        # PB7 = I2C1_SDA
        "94": "MCU_BOOT0",      # BOOT0 (10k pulldown, buttonless!)
        "99": "GND",            # VSS
        "100": "+3V3",          # VDD
    }
    for pnum in sorted(u5.pins.keys(), key=lambda s: int(s)):
        if pnum in stm_nets:
            sb.stub(u5, pnum, stm_nets[pnum], length=7.62)
        else:
            sb.add_nc(u5, pnum)

    for cref, val, net, cx, mpn, lcsc in [
        ("C24", "100nF", "+3V3",      472.44, "CL10B104KB8NNNC", "C14663"),
        ("C25", "100nF", "+3V3",      485.14, "CL10B104KB8NNNC", "C14663"),
        ("C26", "100nF", "+3V3",      497.84, "CL10B104KB8NNNC", "C14663"),
        ("C27", "100nF", "+3V3",      510.54, "CL10B104KB8NNNC", "C14663"),
        ("C28", "100nF", "+3V3",      523.24, "CL10B104KB8NNNC", "C14663"),
        ("C29", "4.7uF", "+3V3",      535.94, "CL10A475KP8NNNC", "C19666"),
        ("C30", "2.2uF", "STM_VCAP1", 553.72, "CL10A225KP8NNNC", "C23630"),
        ("C31", "2.2uF", "STM_VCAP2", 566.42, "CL10A225KP8NNNC", "C23630"),
    ]:
        cc = place_c(cref, val, cx, 340.36, mpn=mpn, lcsc=lcsc)
        sb.stub(cc, "1", net); sb.stub(cc, "2", "GND")

    y1 = sb.place("Device:Crystal_GND24", "Y1", "25MHz", "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm",
                  604.52, 340.36, mfr="Yangxing Tech", mpn="X322525MLB4SI", lcsc="C9006")
    sb.stub(y1, "1", "HSE_IN"); sb.stub(y1, "2", "GND"); sb.stub(y1, "3", "HSE_OUT"); sb.stub(y1, "4", "GND")

    c32 = place_c("C32", "18pF", 589.28, 365.76, mpn="CL10C180JB8NNNC", lcsc="C1647")
    sb.stub(c32, "1", "HSE_IN"); sb.stub(c32, "2", "GND")
    c33 = place_c("C33", "18pF", 619.76, 365.76, mpn="CL10C180JB8NNNC", lcsc="C1647")
    sb.stub(c33, "1", "HSE_OUT"); sb.stub(c33, "2", "GND")

    c34 = place_c("C34", "100nF", 647.70, 340.36, mpn="CL10B104KB8NNNC", lcsc="C14663")
    sb.stub(c34, "1", "MCU_NRST"); sb.stub(c34, "2", "GND")
    r20 = place_r("R20", "10k", 662.94, 340.36, mpn="0603WAF1002T5E", lcsc="C25804")
    sb.stub(r20, "1", "MCU_BOOT0"); sb.stub(r20, "2", "GND")

    r21 = place_r("R21", "1k", 688.34, 340.36, mpn="0603WAF1001T5E", lcsc="C21190")
    sb.stub(r21, "1", "STATUS_LED"); sb.stub(r21, "2", "STATUS_LED_A")
    d4 = sb.place("Device:LED", "D4", "GREEN_0603", "LED_SMD:LED_0603_1608Metric",
                  708.66, 340.36, mfr="Hubei KENTO Elec", mpn="KT-0603G", lcsc="C72043")
    sb.stub(d4, "2", "STATUS_LED_A"); sb.stub(d4, "1", "GND")

    # Flush B.Cu SMD SWD Test Pads (zero holes on top baffle, zero header bulk!)
    for tpref, tpnet, tx in [("TP1", "SWDIO", 647.70), ("TP2", "SWCLK", 665.48),
                             ("TP3", "MCU_NRST", 683.26), ("TP4", "GND", 701.04)]:
        tp = sb.place("Connector:TestPoint", tpref, tpnet, "TestPoint:TestPoint_Pad_D1.5mm",
                      tx, 368.30, in_bom=False)
        sb.stub(tp, "1", tpnet)

    # =========================================================================
    # BLOCK 5: 9-DoF COMPASS/IMU (ICM-20948) & SINGLE LOCKING JST-GH 6P DATA/PWR PORT
    # =========================================================================
    sb.add_box(246.38, 241.30, 439.42, 388.62, "5. 9-DoF COMPASS/IMU (ICM-20948) & LOCKING JST-GH 6P (3.3-9V + I2C + INT)")

    # TDK ICM-20948 (3-axis Gyro + 3-axis Accel + 3-axis Magnetometer/Compass, I2C addr 0x68)
    u8 = sb.place(
        "Sensor_Motion:ICM-20948", "U8", "ICM-20948",
        "Sensor_Motion:InvenSense_QFN-24_3x3mm_P0.4mm",
        294.64, 304.80,
        mfr="TDK InvenSense", mpn="ICM-20948", lcsc="C2655148",
    )
    for nc_p in ["1", "2", "3", "4", "5", "6", "7", "14", "15", "16", "17", "19", "21"]:
        sb.add_nc(u8, nc_p)
    sb.stub(u8, "8", "+3V3")        # VDDIO
    sb.stub(u8, "9", "IMU_AD0")     # SDO/AD0 -> 10k pulldown -> I2C addr 0x68
    sb.stub(u8, "10", "IMU_REGOUT") # REGOUT -> 100nF
    sb.stub(u8, "11", "GND")        # FSYNC unused -> GND
    sb.stub(u8, "12", "IMU_INT")    # INT1 -> STM32 PA0
    sb.stub(u8, "13", "+3V3")       # VDD
    sb.stub(u8, "18", "GND")        # GND
    sb.stub(u8, "20", "GND")        # GND
    sb.stub(u8, "22", "+3V3")       # ~CS = HIGH -> I2C mode
    sb.stub(u8, "23", "INT_SCL")    # I2C1_SCL
    sb.stub(u8, "24", "INT_SDA")    # I2C1_SDA

    c42 = place_c("C42", "100nF", 264.16, 360.68, mpn="CL10B104KB8NNNC", lcsc="C14663")
    sb.stub(c42, "1", "+3V3"); sb.stub(c42, "2", "GND")
    c43 = place_c("C43", "100nF", 279.40, 360.68, mpn="CL10B104KB8NNNC", lcsc="C14663")
    sb.stub(c43, "1", "IMU_REGOUT"); sb.stub(c43, "2", "GND")
    r30 = place_r("R30", "10k", 294.64, 360.68, mpn="0603WAF1002T5E", lcsc="C25804")
    sb.stub(r30, "1", "IMU_AD0"); sb.stub(r30, "2", "GND")

    # 3.3V / 5V-Safe Bidirectional Level Shifters (Q2=SDA, Q3=SCL, Q4=INT)
    for rref, net, rx in [("R22", "HOST_SDA_3V3", 345.44), ("R23", "HOST_SCL_3V3", 358.14), ("R28", "HOST_INT_3V3", 370.84)]:
        rr = place_r(rref, "4.7k", rx, 264.16, mpn="0603WAF4701T5E", lcsc="C23162")
        sb.stub(rr, "1", "+3V3"); sb.stub(rr, "2", net)

    for qref, lo, hi, qy in [("Q2", "HOST_SDA_3V3", "HOST_SDA_5V", 294.64),
                             ("Q3", "HOST_SCL_3V3", "HOST_SCL_5V", 320.04),
                             ("Q4", "HOST_INT_3V3", "HOST_INT_5V", 345.44)]:
        qq = sb.place("Transistor_FET:BSS138", qref, "BSS138", "Package_TO_SOT_SMD:SOT-23",
                      355.60, qy, mfr="Changjiang Electronics Tech", mpn="BSS138", lcsc="C78284")
        sb.stub(qq, "1", "+3V3"); sb.stub(qq, "2", lo); sb.stub(qq, "3", hi)

    for rref, net, rx in [("R24", "HOST_SDA_5V", 386.08), ("R25", "HOST_SCL_5V", 398.78), ("R29", "HOST_INT_5V", 411.48)]:
        rr = place_r(rref, "4.7k", rx, 264.16, mpn="0603WAF4701T5E", lcsc="C23162")
        sb.stub(rr, "1", "+3V3"); sb.stub(rr, "2", net)

    # J2: Single Locking JST-GH 6-Pin SMD Connector (Power 3.3-9V + I2C + INT + 3V3)
    j2 = sb.place(
        "Connector_Generic:Conn_01x06", "J2", "JST_GH_6P_PWR_I2C",
        "Connector_JST:JST_GH_SM06B-GHS-TB_1x06-1MP_P1.25mm_Horizontal",
        416.56, 327.66,
        mfr="JST Sales America", mpn="SM06B-GHS-TB(LF)(SN)", lcsc="C160390",
    )
    sb.stub(j2, "1", "VIN_EXT")
    sb.stub(j2, "2", "GND")
    sb.stub(j2, "3", "HOST_SDA_5V")
    sb.stub(j2, "4", "HOST_SCL_5V")
    sb.stub(j2, "5", "HOST_INT_5V")
    sb.stub(j2, "6", "+3V3")

    os.makedirs(PROJ_DIR, exist_ok=True)
    with open(OUT_SCH, "w", encoding="utf-8") as f:
        f.write(sb.render())
    print(f"Generated {OUT_SCH} with {len([s for s in sb.symbols if s.in_bom])} BOM components.")


if __name__ == "__main__":
    build()
