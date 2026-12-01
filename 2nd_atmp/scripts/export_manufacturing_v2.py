#!/usr/bin/env python3
"""
Exports the complete Turnkey PCBA & CAD package for EchoVector v2.0 (2nd_atmp):
  1. 4-Layer Gerbers + Excellon Drills + 1-click upload ZIP (PCBWay & JLCPCB compatible)
  2. Turnkey PCBA BOM CSV with Manufacturer, MPN, and LCSC Part # (PCBWay & JLCPCB compatible)
  3. SMT Pick-and-Place Centroid / CPL CSV (100% single-sided Bottom/B.Cu)
  4. 3D Mechanical Assembly STEP (.step)
  5. Schematic & PCB Layer PDFs
  6. 4 Ray-Traced 3D PNG Renders (Top Flat Baffle, Bottom Electronics, Iso Top, Iso Bottom)
"""
import csv
import os
import subprocess
import xml.etree.ElementTree as ET
import zipfile

PROJ_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXP_DIR = os.path.join(PROJ_DIR, "exports")
GERB_DIR = os.path.join(EXP_DIR, "gerbers")
SCH_PATH = os.path.join(PROJ_DIR, "EchoVector_v2.kicad_sch")
PCB_PATH = os.path.join(PROJ_DIR, "EchoVector_v2.kicad_pcb")
NETLIST_XML = os.path.join(EXP_DIR, "EchoVector_v2_netlist.xml")
KICAD_CLI = r"C:\Program Files\KiCad\9.0\bin\kicad-cli.exe"

os.makedirs(GERB_DIR, exist_ok=True)


def run_cli(args):
    cmd = [KICAD_CLI] + args
    print(">>", " ".join(cmd), flush=True)
    r = subprocess.run(cmd, cwd=PROJ_DIR, capture_output=True, text=True)
    if r.returncode != 0:
        print("STDOUT:", r.stdout)
        print("STDERR:", r.stderr)
        raise RuntimeError(f"kicad-cli failed with code {r.returncode}")


def export_turnkey_bom():
    """Generates grouped PCBWay & JLCPCB compatible BOM with Manufacturer, MPN, and LCSC Part #."""
    tree = ET.parse(NETLIST_XML)
    root = tree.getroot()
    groups = {}
    for c in root.findall("./components/comp"):
        ref = c.attrib["ref"]
        val = c.findtext("value", "")
        fp = c.findtext("footprint", "")
        fp_short = fp.split(":", 1)[-1] if ":" in fp else fp
        props = {p.attrib.get("name", ""): p.attrib.get("value", "") for p in c.findall("property")}
        mfr = props.get("Manufacturer", "")
        mpn = props.get("MPN", "")
        lcsc = props.get("LCSC", "")
        key = (val, fp_short, mfr, mpn, lcsc)
        groups.setdefault(key, []).append(ref)

    bom_path = os.path.join(EXP_DIR, "EchoVector_v2_BOM_Turnkey.csv")
    with open(bom_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "Quantity", "Manufacturer", "MPN", "LCSC Part #"])
        for (val, fp_short, mfr, mpn, lcsc), refs in sorted(groups.items(), key=lambda x: sorted(x[1])[0]):
            refs_sorted = sorted(refs)
            w.writerow([val, ",".join(refs_sorted), fp_short, len(refs_sorted), mfr, mpn, lcsc])
    print(f"Exported Turnkey PCBA BOM ({len(groups)} unique lines) -> {bom_path}", flush=True)


def export_all():
    # 1. 4-Layer Gerbers + Excellon Drills + 1-click ZIP
    run_cli([
        "pcb", "export", "gerbers",
        "--output", GERB_DIR + os.sep,
        "--layers", "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts",
        "--subtract-soldermask",
        "--use-drill-file-origin",
        PCB_PATH,
    ])
    run_cli([
        "pcb", "export", "drill",
        "--output", GERB_DIR + os.sep,
        "--format", "excellon",
        "--excellon-units", "mm",
        "--generate-map",
        "--map-format", "pdf",
        PCB_PATH,
    ])
    zip_path = os.path.join(EXP_DIR, "EchoVector_v2_Gerbers_PCBA.zip")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for fn in sorted(os.listdir(GERB_DIR)):
            if not fn.endswith(".pdf"):
                zf.write(os.path.join(GERB_DIR, fn), fn)
    print(f"Packaged 1-click Gerber ZIP -> {zip_path}", flush=True)

    # 2. Turnkey BOM (PCBWay & JLCPCB MPN + LCSC)
    export_turnkey_bom()

    # 3. Pick-and-Place CPL (CSV, mm, Bottom side)
    cpl_raw = os.path.join(EXP_DIR, "EchoVector_v2_CPL_raw.csv")
    run_cli([
        "pcb", "export", "pos",
        "--output", cpl_raw,
        "--format", "csv",
        "--units", "mm",
        "--side", "both",
        PCB_PATH,
    ])
    cpl_out = os.path.join(EXP_DIR, "EchoVector_v2_CPL_PickAndPlace.csv")
    with open(cpl_raw, encoding="utf-8") as fi, open(cpl_out, "w", newline="", encoding="utf-8") as fo:
        r = csv.DictReader(fi)
        w = csv.writer(fo)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for row in r:
            if row["Ref"].startswith("H"):
                continue  # skip M3 mounting holes in SMT CPL
            layer = "Bottom" if row["Side"].lower() == "bottom" else "Top"
            w.writerow([row["Ref"], f"{float(row['PosX']):.4f}mm", f"{float(row['PosY']):.4f}mm", layer, row["Rot"]])
    os.remove(cpl_raw)
    print(f"Exported JLCPCB/PCBWay CPL -> {cpl_out}", flush=True)

    # 4. Schematic & PCB PDFs
    run_cli(["sch", "export", "pdf", "--output", os.path.join(EXP_DIR, "EchoVector_v2_Schematic.pdf"), SCH_PATH])
    run_cli([
        "pcb", "export", "pdf",
        "--output", os.path.join(EXP_DIR, "EchoVector_v2_PCB_Layers.pdf"),
        "--layers", "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Silkscreen,B.Silkscreen,Edge.Cuts",
        PCB_PATH,
    ])

    # 5. Complete 3D Mechanical Assembly (.step)
    run_cli([
        "pcb", "export", "step",
        "--output", os.path.join(EXP_DIR, "EchoVector_v2_3D_Assembly.step"),
        "--subst-models",
        "--drill-origin",
        PCB_PATH,
    ])

    # 6. 4 Ray-Traced 3D Renders (Matte-Black + ENIG)
    renders = [
        ("EchoVector_v2_3D_Top_Baffle.png",        "top",    "0,0,0",     "1.12"),
        ("EchoVector_v2_3D_Bottom_Electronics.png", "bottom", "0,0,0",     "1.12"),
        ("EchoVector_v2_3D_Iso_Top.png",           "top",    "318,0,28",  "1.08"),
        ("EchoVector_v2_3D_Iso_Bottom.png",        "bottom", "42,0,-28",  "1.08"),
    ]
    for fname, side, rot, zoom in renders:
        run_cli([
            "pcb", "render",
            "--output", os.path.join(EXP_DIR, fname),
            "--width", "1600",
            "--height", "1200",
            "--side", side,
            f"--rotate={rot}",
            "--zoom", zoom,
            "--quality", "high",
            "--preset", "follow_plot_settings",
            "--background", "opaque",
            PCB_PATH,
        ])
    print("ALL EchoVector v2.0 manufacturing & CAD exports completed!", flush=True)


if __name__ == "__main__":
    export_all()
