#!/usr/bin/env python3
"""
Convert the AutoCAD-exported vector PDF (Zemin Kat Planı) into a 1:1 cm-scaled
architectural DXF file (`zemin_kat_mimari.dxf`), preserving original AutoCAD layers
and text labels.
"""
import math
import pymupdf
import ezdxf
from ezdxf.enums import TextEntityAlignment

PDF_PATH = "/home/antigravity/upload/355336ff-8655-4ff0-9fb3-f9f04ba56718/2414714202-Model-c0g019.pdf"
OUT_DXF = "/home/antigravity/zemin_kat_mimari.dxf"

# Calibrated from the building exterior (1000 cm x 900 cm) and AKS grid (980 cm x 880 cm)
# Rotated PDF coords of building exterior: x in [68.91, 129.36] (60.45 pt = 1000 cm),
# y in [322.99, 377.41] (54.42 pt = 900 cm).
X0_PT = 68.91
Y0_PT = 377.41
SCALE_CM_PER_PT = (1000.0 / 60.45 + 900.0 / 54.42) / 2.0  # 16.54032 cm/pt

# Clean AutoCAD ACI colors for architectural layers (so background reads clearly)
LAYER_COLORS = {
    "DUVAR": 7,          # White/Black
    "duvar-kesim": 7,    # White/Black
    "siva": 8,           # Dark gray
    "kapi": 30,          # Brown/Orange
    "pencere": 4,        # Cyan
    "baca": 8,           # Dark gray
    "balkonlar": 8,      # Dark gray
    "AKS": 9,            # Light gray
    "alan": 252,         # Very subtle gray (tile hatch)
    "tefriş": 251,       # Subtle gray
    "YAZı": 7,           # White/Black
    "ÇİM": 8,            # Gray
    "herhangi": 8,       # Gray
    "mekan isimleri": 7, # White/Black
    "ÖLÇÜ": 8,           # Gray
    "0": 7,
}


def pt_to_cm(p: pymupdf.Point) -> tuple[float, float]:
    return (round((p.x - X0_PT) * SCALE_CM_PER_PT, 3),
            round((Y0_PT - p.y) * SCALE_CM_PER_PT, 3))


def sample_cubic_bezier(p0, p1, p2, p3, n=12):
    pts = []
    for i in range(n + 1):
        t = i / n
        mt = 1.0 - t
        x = (mt**3)*p0[0] + 3*(mt**2)*t*p1[0] + 3*mt*(t**2)*p2[0] + (t**3)*p3[0]
        y = (mt**3)*p0[1] + 3*(mt**2)*t*p1[1] + 3*mt*(t**2)*p2[1] + (t**3)*p3[1]
        pts.append((round(x, 3), round(y, 3)))
    return pts


def convert():
    pdf = pymupdf.open(PDF_PATH)
    page = pdf[0]
    rot = page.rotation_matrix

    doc = ezdxf.new("R2010", setup=True)
    doc.header["$INSUNITS"] = 5  # 5 = Centimeters
    doc.header["$MEASUREMENT"] = 1  # 1 = Metric
    msp = doc.modelspace()

    # Ensure layers exist
    def ensure_layer(name: str):
        safe = name if name else "0"
        if safe not in doc.layers:
            color = LAYER_COLORS.get(safe, 8)
            doc.layers.add(safe, color=color)
        return safe

    # Convert vector drawings belonging to ZEMİN KAT PLANI (rotated x1 < 148)
    count_lines = 0
    count_polys = 0
    for d in page.get_drawings():
        r = d["rect"] * rot
        if r.x1 >= 148.0:
            continue
        layer = ensure_layer(d.get("layer") or "0")
        items = d["items"]
        if not items:
            continue

        # Collect connected path segments or individual primitives
        for item in items:
            kind = item[0]
            if kind == "l":
                p1 = pt_to_cm(item[1] * rot)
                p2 = pt_to_cm(item[2] * rot)
                if math.hypot(p2[0] - p1[0], p2[1] - p1[1]) > 0.05:
                    msp.add_line(p1, p2, dxfattribs={"layer": layer})
                    count_lines += 1
            elif kind == "re":
                rr = item[1] * rot
                c1 = pt_to_cm(pymupdf.Point(rr.x0, rr.y0))
                c2 = pt_to_cm(pymupdf.Point(rr.x1, rr.y0))
                c3 = pt_to_cm(pymupdf.Point(rr.x1, rr.y1))
                c4 = pt_to_cm(pymupdf.Point(rr.x0, rr.y1))
                msp.add_lwpolyline([c1, c2, c3, c4], close=True, dxfattribs={"layer": layer})
                count_polys += 1
            elif kind == "c":
                p0 = pt_to_cm(item[1] * rot)
                p1 = pt_to_cm(item[2] * rot)
                p2 = pt_to_cm(item[3] * rot)
                p3 = pt_to_cm(item[4] * rot)
                pts = sample_cubic_bezier(p0, p1, p2, p3, n=10)
                msp.add_lwpolyline(pts, close=False, dxfattribs={"layer": layer})
                count_polys += 1
            elif kind == "qu":
                q = item[1]
                pts = [pt_to_cm(p * rot) for p in [q.ul, q.ur, q.lr, q.ll]]
                msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": layer})
                count_polys += 1

    # Convert text spans belonging to ZEMİN KAT PLANI (rotated x1 < 148)
    count_texts = 0
    text_dict = page.get_text("dict")
    for b in text_dict["blocks"]:
        if b["type"] != 0:
            continue
        for l in b["lines"]:
            dir_v = l["dir"]
            # In unrotated space, dir_v=(0,1) corresponds to horizontal left-to-right after 270 deg rotation!
            # Transform direction vector through rotation_matrix linear part (0, -1; 1, 0)
            dx_rot = dir_v[1]
            dy_rot = -dir_v[0]
            # Flip Y for CAD (+Y up)
            angle_deg = math.degrees(math.atan2(-dy_rot, dx_rot))
            if abs(angle_deg) < 1e-3 or abs(abs(angle_deg) - 360) < 1e-3:
                angle_deg = 0.0
            elif abs(angle_deg - 90) < 1.0 or abs(angle_deg + 90) < 1.0:
                angle_deg = 90.0 if angle_deg > 0 else 270.0

            for s in l["spans"]:
                t = s["text"].strip()
                if not t:
                    continue
                bb = pymupdf.Rect(s["bbox"]) * rot
                if bb.x1 >= 148.0:
                    continue
                cx, cy = pt_to_cm(pymupdf.Point((bb.x0 + bb.x1) / 2.0, (bb.y0 + bb.y1) / 2.0))
                height_cm = max(4.0, round(s["size"] * SCALE_CM_PER_PT * 0.72, 2))
                # Classify layer for texts
                t_up = t.upper()
                if any(k in t_up for k in ["ANTRE", "MUTFAK", "WC", "LAV", "BANYO", "ODASI", "DÖŞ:", "ALAN:"]):
                    tlayer = ensure_layer("mekan isimleri")
                elif t.replace(".", "").replace("/", "").replace(" ", "").isdigit():
                    tlayer = ensure_layer("ÖLÇÜ")
                else:
                    tlayer = ensure_layer("YAZı")

                txt = msp.add_text(
                    t,
                    height=height_cm,
                    rotation=angle_deg,
                    dxfattribs={"layer": tlayer},
                )
                txt.set_placement((cx, cy), align=TextEntityAlignment.MIDDLE_CENTER)
                count_texts += 1

    doc.saveas(OUT_DXF)
    print(f"Saved {OUT_DXF}: {count_lines} lines, {count_polys} polylines, {count_texts} texts, INSUNITS=5 (cm)")


if __name__ == "__main__":
    convert()
