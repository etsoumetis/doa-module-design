#!/usr/bin/env python3
"""
Creates the portable local footprint and dimensionally accurate 3D VRML model
for the G-Switch GT-USB-7051A (LCSC C2843970) Vertical SMD USB-C 2.0 Receptacle.
"""
import math
import os

PROJ_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WRL_DIR = os.path.join(PROJ_DIR, "libs", "3dmodels")
FP_DIR = os.path.join(PROJ_DIR, "libs", "EchoVector_Footprints.pretty")
KICAD_FP_SRC = r"C:\Program Files\KiCad\9.0\share\kicad\footprints\Connector_USB.pretty\USB_C_Receptacle_G-Switch_GT-USB-7051x.kicad_mod"

os.makedirs(WRL_DIR, exist_ok=True)
os.makedirs(FP_DIR, exist_ok=True)

S = 1.0 / 2.54  # KiCad VRML 2.0 unit = 2.54 mm (0.1 inch)


def box_vrml(cx, cy, cz, sx, sy, sz, rgb, spec=(0.4, 0.4, 0.4), shine=0.4):
    return (
        f"Transform {{\n"
        f"  translation {cx*S:.5f} {cy*S:.5f} {cz*S:.5f}\n"
        f"  children [ Shape {{\n"
        f"    appearance Appearance {{ material Material {{ "
        f"diffuseColor {rgb[0]} {rgb[1]} {rgb[2]} "
        f"specularColor {spec[0]} {spec[1]} {spec[2]} shininess {shine} }} }}\n"
        f"    geometry Box {{ size {sx*S:.5f} {sy*S:.5f} {sz*S:.5f} }}\n"
        f"  }} ]\n"
        f"}}\n"
    )


def cyl_vrml(cx, cy, cz, r, h, rgb, spec=(0.7, 0.7, 0.7), shine=0.6):
    return (
        f"Transform {{\n"
        f"  translation {cx*S:.5f} {cy*S:.5f} {cz*S:.5f}\n"
        f"  rotation 1 0 0 {math.pi/2:.6f}\n"
        f"  children [ Shape {{\n"
        f"    appearance Appearance {{ material Material {{ "
        f"diffuseColor {rgb[0]} {rgb[1]} {rgb[2]} "
        f"specularColor {spec[0]} {spec[1]} {spec[2]} shininess {shine} }} }}\n"
        f"    geometry Cylinder {{ radius {r*S:.5f} height {h*S:.5f} }}\n"
        f"  }} ]\n"
        f"}}\n"
    )


def main():
    steel = (0.76, 0.78, 0.81)
    dark = (0.07, 0.07, 0.09)
    gold = (0.85, 0.68, 0.22)
    black = (0.14, 0.14, 0.16)

    parts = ["#VRML V2.0 utf8\n"]
    # Lower black LCP housing collar (0..2.0 mm)
    parts.append(box_vrml(0, 0, 1.0, 8.30, 3.80, 2.0, black, (0.2, 0.2, 0.2), 0.2))
    # Vertical stainless steel capsule shell (8.94 x 3.20 x 10.50 mm)
    parts.append(box_vrml(0, 0, 5.5, 5.74, 3.20, 10.0, steel, (0.8, 0.8, 0.8), 0.7))
    parts.append(cyl_vrml(-2.87, 0, 5.5, 1.60, 10.0, steel, (0.8, 0.8, 0.8), 0.7))
    parts.append(cyl_vrml(2.87, 0, 5.5, 1.60, 10.0, steel, (0.8, 0.8, 0.8), 0.7))
    # Dark inner receptacle opening at top (z=10.42 mm)
    parts.append(box_vrml(0, 0, 10.42, 5.60, 2.50, 0.25, dark, (0.1, 0.1, 0.1), 0.1))
    parts.append(cyl_vrml(-2.80, 0, 10.42, 1.25, 0.25, dark, (0.1, 0.1, 0.1), 0.1))
    parts.append(cyl_vrml(2.80, 0, 10.42, 1.25, 0.25, dark, (0.1, 0.1, 0.1), 0.1))
    # Central black USB-C contact tongue + gold contact strips
    parts.append(box_vrml(0, 0, 9.55, 6.60, 0.65, 2.1, black, (0.2, 0.2, 0.2), 0.3))
    parts.append(box_vrml(0, 0.34, 9.75, 5.80, 0.08, 1.4, gold, (0.9, 0.8, 0.3), 0.8))
    parts.append(box_vrml(0, -0.34, 9.75, 5.80, 0.08, 1.4, gold, (0.9, 0.8, 0.3), 0.8))
    # 4 shield mounting legs
    for sx in (-2.4, 2.4):
        for sy in (-2.15, 2.15):
            parts.append(box_vrml(sx, sy, 0.5, 0.7, 0.4, 1.6, steel, (0.8, 0.8, 0.8), 0.6))

    wrl_path = os.path.join(WRL_DIR, "USB_C_Receptacle_G-Switch_GT-USB-7051A_Vertical.wrl")
    with open(wrl_path, "w", encoding="utf-8") as f:
        f.writelines(parts)

    dst_fp = os.path.join(FP_DIR, "USB_C_Receptacle_G-Switch_GT-USB-7051A_Vertical.kicad_mod")
    with open(KICAD_FP_SRC, "r", encoding="utf-8") as f:
        txt = f.read()
    txt = txt.replace(
        '(footprint "USB_C_Receptacle_G-Switch_GT-USB-7051x"',
        '(footprint "USB_C_Receptacle_G-Switch_GT-USB-7051A_Vertical"',
    )
    txt = txt.replace(
        "${KICAD9_3DMODEL_DIR}/Connector_USB.3dshapes/USB_C_Receptacle_G-Switch_GT-USB-7051x.step",
        "${KIPRJMOD}/libs/3dmodels/USB_C_Receptacle_G-Switch_GT-USB-7051A_Vertical.wrl",
    )
    with open(dst_fp, "w", encoding="utf-8") as f:
        f.write(txt)

    print(f"OK: {wrl_path}")
    print(f"OK: {dst_fp}")


if __name__ == "__main__":
    main()
