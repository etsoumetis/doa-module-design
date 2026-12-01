#!/usr/bin/env python3
"""
Generates the 4-Layer Single-Sided SMT Circular Acoustic Baffle PCB (EchoVector_v2.kicad_pcb):
  - Pure Ø 90.000 mm circle (no antenna overhang, 100% flat F.Cu acoustic baffle)
  - 100% Single-Sided SMT (all 87 components on B.Cu for low-cost PCBWay / JLCPCB Turnkey PCBA)
  - 7+1 Prime-Ring bottom-port Infineon IM69D130 MEMS array (R = 35.0 mm + center reference)
  - STM32H723VGT6 (LQFP-100, 550 MHz Cortex-M7) + TI PCMD3180IRTW (WQFN-24)
  - 100% topologically routed via open-source Freerouting CLI v2.6.0 (Specctra DSN/SES)
  - 4-Layer Copper Planes poured via KiCad's native Clipper ZONE_FILLER:
      F.Cu  : Solid Acoustic Shield GND (flat baffle, zero components)
      In1.Cu: Solid Reference GND Plane
      In2.Cu: Split +3.3VA (Acoustic) & +3V3 (Digital) Power Plane
      B.Cu  : Single-Sided SMT Components + Signal Routing + GND Pour
"""
import math
import os
import re
import subprocess
import time
import xml.etree.ElementTree as ET
import wx
import pcbnew

wx.DisableAsserts()

PROJ_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO_ROOT = os.path.dirname(PROJ_DIR)
NETLIST_XML = os.path.join(PROJ_DIR, "exports", "EchoVector_v2_netlist.xml")
OUT_PCB = os.path.join(PROJ_DIR, "EchoVector_v2.kicad_pcb")
DSN_PATH = os.path.join(PROJ_DIR, "exports", "EchoVector_v2.dsn")
SES_PATH = os.path.join(PROJ_DIR, "exports", "EchoVector_v2.ses")
FREEROUTING_EXE = os.path.join(REPO_ROOT, "1st_atmp", "tools", "freerouting-cli", "freerouting-cli.exe")
KICAD_FP_DIR = r"C:\Program Files\KiCad\9.0\share\kicad\footprints"
LOCAL_FP_DIR = os.path.join(PROJ_DIR, "libs", "EchoVector_Footprints.pretty")

CX, CY = 100.0, 100.0
BOARD_R = 45.0


def mm(v: float) -> int:
    return pcbnew.FromMM(float(v))


def pt(x: float, y: float):
    return pcbnew.VECTOR2I(mm(x), mm(y))


def parse_netlist(xml_path: str):
    tree = ET.parse(xml_path)
    root = tree.getroot()
    comps = {}
    for c in root.findall("./components/comp"):
        ref = c.attrib["ref"]
        val = c.findtext("value", "")
        fp = c.findtext("footprint", "")
        props = {}
        for p in c.findall("property"):
            props[p.attrib.get("name", "")] = p.attrib.get("value", "")
        comps[ref] = {"val": val, "fp": fp, "props": props}

    nets = {}
    pin_to_net = {}
    for n in root.findall("./nets/net"):
        code = int(n.attrib["code"])
        name = n.attrib["name"]
        nets[name] = code
        for nd in n.findall("node"):
            pin_to_net[(nd.attrib["ref"], nd.attrib["pin"])] = name
    return comps, nets, pin_to_net


def load_fp(fp_id: str):
    lib_nick, fp_name = fp_id.split(":", 1)
    if lib_nick == "EchoVector_Footprints":
        lib_dir = LOCAL_FP_DIR
    else:
        lib_dir = os.path.join(KICAD_FP_DIR, f"{lib_nick}.pretty")
    fp = pcbnew.FootprintLoad(lib_dir, fp_name)
    if fp is None:
        raise RuntimeError(f"Failed to load footprint {fp_id} from {lib_dir}")
    return fp


def add_arc(board, x1, y1, xm, ym, x2, y2, layer, width=0.15):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_ARC)
    s.SetLayer(layer)
    s.SetWidth(mm(width))
    s.SetArcGeometry(pt(x1, y1), pt(xm, ym), pt(x2, y2))
    board.Add(s)


def add_circle(board, cx, cy, r, layer, width=0.15):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_CIRCLE)
    s.SetLayer(layer)
    s.SetWidth(mm(width))
    s.SetCenter(pt(cx, cy))
    s.SetEnd(pt(cx + r, cy))
    board.Add(s)


def add_line(board, x1, y1, x2, y2, layer, width=0.15):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetLayer(layer)
    s.SetWidth(mm(width))
    s.SetStart(pt(x1, y1))
    s.SetEnd(pt(x2, y2))
    board.Add(s)


def add_text(board, text, x, y, layer, size=1.4, thickness=0.22, mirrored=False):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(text)
    t.SetPosition(pt(x, y))
    t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
    t.SetTextThickness(mm(thickness))
    t.SetMirrored(mirrored)
    board.Add(t)


def add_mounting_hole(board, x, y, idx):
    fp = pcbnew.FootprintLoad(
        os.path.join(KICAD_FP_DIR, "MountingHole.pretty"),
        "MountingHole_3.2mm_M3_Pad_Via",
    )
    fp.SetReference(f"H{idx}")
    fp.SetValue("M3_Mount")
    fp.SetPosition(pt(x, y))
    fp.Reference().SetVisible(False)
    fp.Value().SetVisible(False)
    board.Add(fp)
    gnd_net = board.FindNet("GND")
    for p in fp.Pads():
        p.SetNet(gnd_net)


def add_zone(board, layer, net_name, poly_pts, priority=0, full_connect=True):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(board.FindNet(net_name))
    z.SetAssignedPriority(priority)
    z.SetMinThickness(mm(0.20))
    z.SetLocalClearance(mm(0.20))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    z.SetPadConnection(
        pcbnew.ZONE_CONNECTION_FULL if full_connect else pcbnew.ZONE_CONNECTION_THERMAL
    )
    z.SetThermalReliefGap(mm(0.22))
    z.SetThermalReliefSpokeWidth(mm(0.28))
    ol = z.Outline()
    ol.NewOutline()
    for x, y in poly_pts:
        ol.Append(mm(x), mm(y))
    board.Add(z)
    return z


def add_gnd_via(board, x, y, dia=0.50, drill=0.25):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(pt(x, y))
    v.SetWidth(mm(dia))
    v.SetDrill(mm(drill))
    v.SetViaType(pcbnew.VIATYPE_THROUGH)
    v.SetNet(board.FindNet("GND"))
    board.Add(v)
    return v


def circle_poly(cx, cy, r, n=72):
    return [
        (cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n))
        for i in range(n)
    ]


def build_placement():
    """
    Returns dict: ref -> (x_mm, y_mm, rot_deg) on B.Cu (100% Single-Sided SMT).
    Note: All coordinates are inside the Ø 90 mm circle (CX=100, CY=100, R=45).
    """
    pos = {}

    # 1. 7+1 Prime-Ring MEMS Microphones (R = 35.0 mm + center reference MK8)
    for k in range(7):
        ang = math.radians(-90.0 + k * (360.0 / 7.0))
        mx = CX + 35.0 * math.cos(ang)
        my = CY + 35.0 * math.sin(ang)
        pos[f"MK{k+1}"] = (mx, my, 0.0)
        # Local 100nF decoupling cap 4.8 mm radially inward from each outer mic
        cx = CX + 30.0 * math.cos(ang)
        cy = CY + 30.0 * math.sin(ang)
        pos[f"C{11+k}"] = (cx, cy, 0.0)

    pos["MK8"] = (CX, CY, 0.0)
    pos["C18"] = (CX + 4.8, CY, 90.0)
    pos["C10"] = (CX - 5.2, CY, 90.0)

    # 2. TI PCMD3180IRTW (4x4mm WQFN-24) just North of center with generous 5mm fanout halo
    pos["U3"] = (CX, 88.0, 0.0)
    # PCMD3180 decoupling & regulator caps around U3 (5-7mm clear for clean via fanout)
    pos["C19"] = (91.5, 81.0, 0.0)
    pos["C20"] = (96.0, 80.5, 0.0)
    pos["C21"] = (104.0, 80.5, 0.0)
    pos["C22"] = (108.5, 81.0, 0.0)
    pos["C23"] = (108.5, 86.5, 90.0)
    pos["C36"] = (91.5, 86.5, 90.0)
    pos["C37"] = (91.5, 92.0, 90.0)

    # Series 33R damping resistors (PDM clocks & TDM bus) + I2C1/SHDNZ pullups
    pos["R10"] = (89.0, 75.5, 0.0)
    pos["R11"] = (94.0, 75.5, 0.0)
    pos["R12"] = (99.0, 75.5, 0.0)
    pos["R13"] = (104.0, 75.5, 0.0)
    pos["R14"] = (108.5, 93.0, 90.0)
    pos["R15"] = (111.5, 93.0, 90.0)
    pos["R16"] = (114.5, 93.0, 90.0)
    pos["R17"] = (109.0, 75.5, 0.0)
    pos["R18"] = (114.0, 75.5, 0.0)
    pos["R19"] = (114.0, 81.0, 0.0)

    # 3. STM32H723VGT6 (LQFP-100, 14x14mm) centered cleanly South of center with 4mm fanout halo
    pos["U5"] = (CX, 116.5, 0.0)
    # 25 MHz HSE Crystal + 2x 18pF load caps right on West side of U5
    pos["Y1"] = (87.0, 116.5, 90.0)
    pos["C32"] = (87.0, 111.5, 0.0)
    pos["C33"] = (87.0, 121.5, 0.0)

    # STM32 VDD decoupling (5x 100nF + 1x 4.7uF) & VCAP (2x 2.2uF) with clean fanout space
    pos["C24"] = (92.0, 104.5, 0.0)
    pos["C25"] = (96.0, 104.5, 0.0)
    pos["C26"] = (104.0, 104.5, 0.0)
    pos["C27"] = (108.0, 104.5, 0.0)
    pos["C28"] = (112.0, 110.5, 90.0)
    pos["C29"] = (112.0, 114.0, 90.0)
    pos["C30"] = (96.5, 127.0, 0.0)
    pos["C31"] = (103.5, 127.0, 0.0)

    # Buttonless NRST cap, BOOT0 pulldown, Status LED (B.Cu) & Flush SWD SMD Test Pads
    pos["C34"] = (88.0, 104.5, 0.0)
    pos["R20"] = (112.0, 106.5, 90.0)
    pos["R21"] = (112.0, 117.5, 90.0)
    pos["D4"] = (112.0, 121.0, 90.0)
    pos["TP1"] = (76.0, 95.0, 0.0)
    pos["TP2"] = (76.0, 97.54, 0.0)
    pos["TP3"] = (76.0, 100.08, 0.0)
    pos["TP4"] = (76.0, 102.62, 0.0)

    # 4. Vertical Recessed SMD USB-C Receptacle (J1, GT-USB-7051A) + ESD (U4) + CC resistors (R1, R2)
    # Recessed 5.3 mm INSIDE the Ø 90 mm perimeter (zero overhang, vertical cable exit downward)
    pos["J1"] = (CX, 136.5, 0.0)
    pos["U4"] = (CX, 130.5, 0.0)
    pos["R1"] = (92.5, 136.5, 90.0)
    pos["R2"] = (107.5, 136.5, 90.0)

    # 5. Wide-Range 3.3V-9V Buck (TPS62160 U7 + Shielded L1) + Dual LDO Power Tree (East Zone)
    pos["D1"] = (116.5, 125.0, 90.0)
    pos["D2"] = (120.5, 125.0, 90.0)
    pos["U7"] = (120.0, 118.0, 0.0)
    pos["L1"] = (126.5, 118.0, 0.0)
    pos["C38"] = (116.5, 112.5, 0.0)
    pos["C39"] = (120.5, 112.5, 0.0)
    pos["C40"] = (125.0, 112.5, 0.0)
    pos["C41"] = (129.0, 112.5, 0.0)
    pos["R26"] = (124.5, 123.5, 0.0)
    pos["R27"] = (124.5, 126.5, 0.0)

    pos["U1"] = (120.5, 105.5, 0.0)
    pos["C1"] = (116.0, 105.5, 90.0)
    pos["C3"] = (124.5, 106.0, 90.0)
    pos["C4"] = (124.5, 101.0, 90.0)

    pos["FB1"] = (120.5, 100.5, 0.0)
    pos["U2"] = (120.5, 95.0, 0.0)
    pos["C5"] = (116.0, 95.0, 90.0)
    pos["C6"] = (125.0, 95.0, 90.0)
    pos["C7"] = (128.5, 95.0, 90.0)

    pos["FB2"] = (117.5, 89.0, 0.0)
    pos["C8"] = (122.0, 89.0, 0.0)
    pos["C9"] = (126.0, 89.0, 0.0)

    # 6. 9-DoF Compass / IMU (ICM-20948 U8) in Magnetically Quiet North-West Zone (45mm+ from L1 & J1!)
    pos["U8"] = (82.5, 86.5, 0.0)
    pos["C42"] = (77.5, 86.5, 90.0)
    pos["C43"] = (82.5, 91.5, 0.0)
    pos["R30"] = (87.5, 86.5, 90.0)

    # 7. Single Locking JST-GH 6-Pin SMD Connector (3.3-9V Power + I2C + INT) + BSS138 Shifters
    pos["J2"] = (72.5, 121.0, 135.0)
    pos["Q2"] = (80.5, 108.5, 0.0)
    pos["Q3"] = (80.5, 114.5, 0.0)
    pos["Q4"] = (80.5, 120.5, 0.0)
    pos["R22"] = (75.5, 107.5, 0.0)
    pos["R23"] = (75.5, 110.5, 0.0)
    pos["R24"] = (75.5, 113.5, 0.0)
    pos["R25"] = (75.5, 116.5, 0.0)
    pos["R28"] = (83.0, 125.0, 0.0)
    pos["R29"] = (91.5, 127.0, 0.0)

    return pos


def generate_pcb():
    comps, nets, pin_to_net = parse_netlist(NETLIST_XML)
    placement = build_placement()

    missing = set(comps.keys()) - set(placement.keys())
    if missing:
        raise RuntimeError(f"Unplaced components: {sorted(missing)}")

    board = pcbnew.NewBoard(OUT_PCB)
    board.SetCopperLayerCount(4)

    # Configure Design Rules (PCBWay & JLCPCB 4-Layer Standard Spec: 0.127mm/5mil min track/gap, 0.25/0.50mm vias)
    board.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER)
    ds = board.GetDesignSettings()
    ds.SetCopperLayerCount(4)
    ds.SetBoardThickness(mm(1.6))
    ds.m_TrackMinWidth = mm(0.127)
    ds.m_MinClearance = mm(0.127)
    ds.m_ViasMinSize = mm(0.45)
    ds.m_ViasMinAnnularWidth = mm(0.125)
    ds.m_MinThroughDrill = mm(0.20)
    ds.m_CopperEdgeClearance = mm(0.25)
    ds.m_HoleToHoleMin = mm(0.25)
    ds.m_HoleClearance = mm(0.18)
    ds.m_SilkClearance = mm(0.12)
    ds.m_MinResolvedSpokes = 1

    default_nc = ds.m_NetSettings.GetDefaultNetclass()
    default_nc.SetClearance(mm(0.155))
    default_nc.SetTrackWidth(mm(0.14))
    default_nc.SetViaDiameter(mm(0.45))
    default_nc.SetViaDrill(mm(0.20))

    # Add Nets
    net_objs = {}
    for nname, ncode in sorted(nets.items(), key=lambda x: x[1]):
        ni = pcbnew.NETINFO_ITEM(board, nname, ncode)
        board.Add(ni)
        net_objs[nname] = ni

    # Circular Edge.Cuts (2 closed 180-deg arcs -> clean Specctra DSN export)
    add_arc(board, CX - BOARD_R, CY, CX, CY - BOARD_R, CX + BOARD_R, CY, pcbnew.Edge_Cuts, 0.15)
    add_arc(board, CX + BOARD_R, CY, CX, CY + BOARD_R, CX - BOARD_R, CY, pcbnew.Edge_Cuts, 0.15)

    # Clean Top Acoustic Baffle Silkscreen (F.SilkS) — zero components on F.Cu!
    add_circle(board, CX, CY, 42.5, pcbnew.F_SilkS, 0.20)
    add_circle(board, CX, CY, 35.0, pcbnew.F_SilkS, 0.12)
    add_line(board, CX, CY - 42.5, CX, CY - 38.0, pcbnew.F_SilkS, 0.30)
    add_text(board, "0 DEG (N)", CX, CY - 40.0, pcbnew.F_SilkS, size=1.4, thickness=0.22)
    add_text(board, "90 E", CX + 39.2, CY, pcbnew.F_SilkS, size=1.2, thickness=0.20)
    add_text(board, "180 S", CX, CY + 40.2, pcbnew.F_SilkS, size=1.2, thickness=0.20)
    add_text(board, "270 W", CX - 39.2, CY, pcbnew.F_SilkS, size=1.2, thickness=0.20)
    add_text(board, "EchoVector v2.2", CX, CY - 14.0, pcbnew.F_SilkS, size=2.0, thickness=0.30)
    add_text(board, "8-MIC DoA + USB MIC + 9-DoF COMPASS", CX, CY - 10.5, pcbnew.F_SilkS, size=1.0, thickness=0.17)
    add_text(board, "3.3-9V | STM32H723 + PCMD3180 + ICM-20948", CX, CY + 13.5, pcbnew.F_SilkS, size=0.95, thickness=0.16)

    # 3x M3 Mounting Holes (R = 39.0 mm, halfway between mics, clear of J2)
    for idx, deg in enumerate([25.7, 128.6, 282.9], start=1):
        rad = math.radians(-90.0 + deg)
        add_mounting_hole(board, CX + 39.0 * math.cos(rad), CY + 39.0 * math.sin(rad), idx)

    # Place ALL 87 Components on B.Cu (100% Single-Sided SMT!)
    mic_pad5_refs = []
    for ref, info in sorted(comps.items()):
        x, y, rot = placement[ref]
        fp = load_fp(info["fp"])
        fp.SetReference(ref)
        fp.SetValue(info["val"])
        fp.SetPosition(pt(x, y))
        board.Add(fp)
        # Flip onto B.Cu AFTER adding to board, then set exact position & rotation
        fp.Flip(pt(x, y), False)
        fp.SetPosition(pt(x, y))
        fp.SetOrientationDegrees(rot)
        fp.Reference().SetVisible(False)
        fp.Value().SetVisible(False)

        for pad in fp.Pads():
            pnum = pad.GetNumber()
            net_name = pin_to_net.get((ref, pnum), "")
            if ref.startswith("MK") and pnum == "5":
                # Temporarily detach IM69D130 GND acoustic seal ring during DSN routing
                mic_pad5_refs.append((ref, pad))
                pad.SetNetCode(0)
            elif net_name and net_name in net_objs:
                pad.SetNet(net_objs[net_name])

    # Save -> Reload BEFORE ExportSpecctraDSN so KiCad rebuilds all inner-layer PTH padstacks!
    pcbnew.SaveBoard(OUT_PCB, board)
    board = pcbnew.LoadBoard(OUT_PCB)
    print(f"Placed {len(comps)} single-sided B.Cu components -> {OUT_PCB}", flush=True)

    ok_dsn = pcbnew.ExportSpecctraDSN(board, DSN_PATH)
    if not ok_dsn:
        raise RuntimeError("ExportSpecctraDSN failed!")

    # Run Open-Source Freerouting CLI v2.6.0 (skip blind fanout so channels stay open!)
    print("Running Freerouting CLI v2.6.0...", flush=True)
    t0 = time.time()
    r = subprocess.run(
        [
            FREEROUTING_EXE,
            "-de", DSN_PATH,
            "-do", SES_PATH,
            "--router.fanout.enabled=false",
            "--router.autorouter.max_passes=30",
            "--router.max_threads=4",
            "-l", "en",
        ],
        capture_output=True,
        text=True,
    )
    print(f"Freerouting finished in {time.time() - t0:.1f}s (rc={r.returncode})", flush=True)
    for ln in r.stdout.splitlines()[-8:]:
        print("  FR:", ln, flush=True)
    if r.returncode != 0 or not os.path.exists(SES_PATH):
        print("STDERR:", r.stderr[-1000:])
        raise RuntimeError("Freerouting failed!")

    # Import routed SES back into board & clamp any degenerate/thin tracks
    ok_ses = pcbnew.ImportSpecctraSES(board, SES_PATH)
    if not ok_ses:
        raise RuntimeError("ImportSpecctraSES failed!")
    for trk in list(board.GetTracks()):
        if trk.GetClass() == "PCB_TRACK":
            if trk.GetLength() == 0:
                board.Remove(trk)
            elif trk.GetWidth() < mm(0.127):
                trk.SetWidth(mm(0.13))

    # Set final DRC clearance to PCBWay/JLCPCB standard 5 mil (0.127mm)
    board.GetDesignSettings().m_NetSettings.GetDefaultNetclass().SetClearance(mm(0.127))

    # Restore GND net on IM69D130 Pad 5 acoustic seal rings & add perimeter GND stitching vias
    gnd_net = board.FindNet("GND")
    for m_idx in range(1, 9):
        mfp = board.FindFootprintByReference(f"MK{m_idx}")
        for pad in mfp.Pads():
            if pad.GetNumber() == "5":
                pad.SetNet(gnd_net)
    for k in range(7):
        ang = math.radians(-90.0 + k * (360.0 / 7.0))
        add_gnd_via(board, CX + 39.2 * math.cos(ang), CY + 39.2 * math.sin(ang))
        add_gnd_via(board, CX + 37.8 * math.cos(ang + 0.07), CY + 37.8 * math.sin(ang + 0.07))
    for deg in [12, 38, 65, 90, 115, 142, 168, 192, 218, 245, 270, 295, 322, 348]:
        rad = math.radians(-90.0 + deg)
        add_gnd_via(board, CX + 42.0 * math.cos(rad), CY + 42.0 * math.sin(rad))

    # Add 4-Layer Copper Zones
    outer_poly = circle_poly(CX, CY, BOARD_R - 0.45, n=72)
    # F.Cu: Solid flat acoustic GND shield
    add_zone(board, pcbnew.F_Cu, "GND", outer_poly, priority=0, full_connect=True)
    # In1.Cu: Solid continuous GND reference plane
    add_zone(board, pcbnew.In1_Cu, "GND", outer_poly, priority=0, full_connect=True)
    # In2.Cu: Split +3.3VA (Acoustic North/Ring) & +3V3 (Digital South/MCU)
    add_zone(board, pcbnew.In2_Cu, "+3.3VA", outer_poly, priority=0, full_connect=True)
    digital_poly = [
        (72.0, 103.0),
        (128.0, 103.0),
        (128.0, 143.5),
        (72.0, 143.5),
    ]
    add_zone(board, pcbnew.In2_Cu, "+3V3", digital_poly, priority=1, full_connect=True)
    # B.Cu: GND copper pour around single-sided SMT routing
    add_zone(board, pcbnew.B_Cu, "GND", outer_poly, priority=0, full_connect=True)

    # Save -> Reload -> ZONE_FILLER (avoids KiCad SWIG segfault on unsaved board)
    pcbnew.SaveBoard(OUT_PCB, board)
    board = pcbnew.LoadBoard(OUT_PCB)
    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())
    pcbnew.SaveBoard(OUT_PCB, board)
    print(f"Saved routed & zone-filled 4-layer single-sided PCB -> {OUT_PCB}")


if __name__ == "__main__":
    generate_pcb()
