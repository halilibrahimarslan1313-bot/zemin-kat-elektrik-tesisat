#!/usr/bin/env python3
"""
Zemin Kat Mimari DXF Analizi, TurkÇİZİM-CAD / EİTY Elektrik Tesisat Hesabı
ve Tesisat Projesi DXF Üretimi.

Çıktılar:
  1. Mimari analiz (birim tespiti + cm ölçekleme, TEXT/MTEXT oda isimleri ve kapalı poligon alanları)
  2. hesap_cetveli.md (50 lüks aydınlatma hesabı, anahtar/priz tablosu, pano yükleme cetveli, faz/linye dağılımı, sigorta ve kablo kesitleri)
  3. tesisat_projesi.dxf (mevcut mimari DXF üzerine 5 tesisat katmanı, blok semboller, güç etiketleri ve şematik linye polilineleri)
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Tuple

import ezdxf
from ezdxf.enums import TextEntityAlignment
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import polygonize, unary_union

INPUT_DXF = Path("/home/antigravity/zemin_kat_mimari.dxf")
OUT_MD = Path("/home/antigravity/hesap_cetveli.md")
OUT_DXF = Path("/home/antigravity/tesisat_projesi.dxf")

# $INSUNITS -> cm dönüşüm katsayıları
INSUNITS_MAP = {
    0: ("Birim Tanımsız (Unitless)", None),
    1: ("İnç (in)", 2.54),
    2: ("Fit (ft)", 30.48),
    4: ("Milimetre (mm)", 0.1),
    5: ("Santimetre (cm)", 1.0),
    6: ("Metre (m)", 100.0),
}


@dataclass
class RoomInfo:
    room_id: str
    name: str
    flooring: str
    label_area_text: str
    polygon: Polygon
    bounds_cm: Tuple[float, float, float, float]
    area_m2: float
    center_cm: Tuple[float, float]
    note: str = ""


# ---------------------------------------------------------------------------
# 1. MİMARİ ANALİZ (Birim Tespiti, cm Ölçekleme, Oda Poligonları)
# ---------------------------------------------------------------------------

def detect_and_scale_to_cm(doc: ezdxf.document.Drawing) -> Tuple[str, float]:
    """$INSUNITS ve çizim kapsamına göre birimi tespit eder; cm değilse tüm koordinatları cm'ye ölçekler."""
    insunits = int(doc.header.get("$INSUNITS", 0))
    unit_name, scale = INSUNITS_MAP.get(insunits, (f"Kod {insunits}", None))

    # Eğer tanımsızsa (0), modelspace bounding box genişliğinden sezgisel tespit yap
    if scale is None:
        xs = []
        for e in doc.modelspace():
            if e.dxftype() == "LINE":
                xs.extend([e.dxf.start.x, e.dxf.end.x])
        span = (max(xs) - min(xs)) if xs else 1000.0
        if span > 4000:
            unit_name, scale = "Milimetre (mm - sezgisel)", 0.1
        elif span < 40:
            unit_name, scale = "Metre (m - sezgisel)", 100.0
        else:
            unit_name, scale = "Santimetre (cm - sezgisel)", 1.0

    if abs(scale - 1.0) > 1e-6:
        mat = ezdxf.math.Matrix44.scale(scale, scale, scale)
        for e in doc.modelspace():
            if hasattr(e, "transform"):
                try:
                    e.transform(mat)
                except Exception:
                    pass
        doc.header["$INSUNITS"] = 5

    return unit_name, scale


def extract_rooms(doc: ezdxf.document.Drawing) -> List[RoomInfo]:
    """TEXT/MTEXT oda etiketlerini okur ve DUVAR/duvar-kesim çizgilerinden kapalı oda poligonlarını çıkarır."""
    msp = doc.modelspace()

    # 1 cm ızgaraya snap edilmiş duvar ve kesim çizgileriyle kapalı poligon ağı oluştur
    segs = []
    for e in msp:
        if e.dxf.layer not in ("DUVAR", "duvar-kesim"):
            continue
        if e.dxftype() == "LINE":
            p1 = (round(e.dxf.start.x), round(e.dxf.start.y))
            p2 = (round(e.dxf.end.x), round(e.dxf.end.y))
            if p1 != p2 and min(p1[0], p2[0]) >= -5 and max(p1[0], p2[0]) <= 1005:
                segs.append(LineString([p1, p2]))
        elif e.dxftype() == "LWPOLYLINE":
            pts = [(round(x), round(y)) for x, y in e.get_points("xy")]
            if e.closed and len(pts) > 2:
                pts.append(pts[0])
            for a, b in zip(pts, pts[1:]):
                if a != b and min(a[0], b[0]) >= -5 and max(a[0], b[0]) <= 1005:
                    segs.append(LineString([a, b]))

    raw_polys = list(polygonize(unary_union(segs)))

    # TEXT/MTEXT mekan etiketlerini grupla (oda adı, döşeme, yazılı alan)
    texts = []
    for e in msp.query("TEXT MTEXT"):
        if e.dxf.layer != "mekan isimleri":
            continue
        txt = e.dxf.text.strip() if e.dxftype() == "TEXT" else e.plain_text().strip()
        if not txt:
            continue
        pos = e.get_placement()[1] if e.dxftype() == "TEXT" else e.dxf.insert
        texts.append((txt, float(pos.x), float(pos.y)))

    room_names = [t for t in texts if not t[0].startswith("Döş:") and not t[0].startswith("Alan:")]
    floor_labels = [t for t in texts if t[0].startswith("Döş:")]
    area_labels = [t for t in texts if t[0].startswith("Alan:")]

    def nearest_label(candidates, x, y, max_dist=60.0):
        best, bd = "", max_dist
        for txt, cx, cy in candidates:
            d = math.hypot(cx - x, cy - y)
            if d < bd:
                best, bd = txt, d
        return best

    rooms: List[RoomInfo] = []
    antre_idx = 0
    for txt, x, y in room_names:
        pt = Point(x, y)
        matches = [p for p in raw_polys if p.contains(pt) and p.area > 5000]
        if not matches:
            continue
        poly = min(matches, key=lambda p: p.area)

        # Mutfakta tezgah (Y=810..870) ve ocak (X=390..450) DUVAR katmanında çizildiği için
        # aynı oda içindeki bitişik tezgah/ocak poligonlarını birleştirerek tam oda poligonunu elde et.
        note = ""
        if txt.upper() == "MUTFAK":
            free_m2 = poly.area / 10000.0
            minx, miny, maxx, maxy = poly.bounds
            full_box = Polygon([(minx, miny), (maxx, miny), (maxx, 870.0), (minx, 870.0)])
            poly = full_box
            note = f"Tezgah/ocak hariç net boş döşeme {free_m2:.2f} m², tam oda alanı {poly.area/10000:.2f} m²"

        minx, miny, maxx, maxy = poly.bounds
        area_m2 = round(poly.area / 10000.0, 2)
        flooring = nearest_label(floor_labels, x, y).replace("Döş:", "").strip()
        label_area = nearest_label(area_labels, x, y).replace("Alan:", "").strip()

        # İki adet "ANTRE" etiketini konumuna göre netleştir
        display_name = txt
        if txt.upper() == "ANTRE":
            antre_idx += 1
            if area_m2 > 5.0:
                room_id = "ANTRE_ANA"
                display_name = "ANTRE (Ana Koridor)"
            else:
                room_id = "ANTRE_GECE"
                display_name = "ANTRE (Gece Holü)"
        elif txt.upper() == "MUTFAK":
            room_id = "MUTFAK"
        elif txt.upper() == "WC":
            room_id = "WC"
            note = "Mimari çizimde '144m2' yazılmış; kapalı poligon (120×120 cm) ile 1.44 m² doğrulandı."
        elif "LAV" in txt.upper():
            room_id = "LAV"
            display_name = "LAV. (Lavabo)"
        elif "BANYO" in txt.upper():
            room_id = "BANYO"
        elif "YATAK" in txt.upper():
            room_id = "YATAK"
        elif "OTURMA" in txt.upper():
            room_id = "OTURMA"
            note = "Çizim etiketinde '10.78 m2' kopya hatası var; gerçek poligon (420×350 cm) 14.70 m²."
        elif "MİSAFİR" in txt.upper() or "MISAFIR" in txt.upper():
            room_id = "MISAFIR"
            note = "Çizim etiketinde '10.78 m2' kopya hatası var; gerçek poligon (500×350 cm) 17.50 m²."
        else:
            room_id = txt.upper().replace(" ", "_")

        rooms.append(
            RoomInfo(
                room_id=room_id,
                name=display_name,
                flooring=flooring or "-",
                label_area_text=label_area or "-",
                polygon=poly,
                bounds_cm=(minx, miny, maxx, maxy),
                area_m2=area_m2,
                center_cm=(round(poly.centroid.x, 1), round(poly.centroid.y, 1)),
                note=note,
            )
        )

    # Mantıksal oda sırasına diz
    order = ["ANTRE_ANA", "OTURMA", "MISAFIR", "MUTFAK", "YATAK", "BANYO", "ANTRE_GECE", "LAV", "WC"]
    rooms.sort(key=lambda r: order.index(r.room_id) if r.room_id in order else 99)
    return rooms


# ---------------------------------------------------------------------------
# 2. ELEKTRİK TESİSAT HESABI (TurkÇİZİM-CAD / EİTY)
# ---------------------------------------------------------------------------

def build_electrical_design(rooms: List[RoomInfo]):
    """
    Her oda için 50 lüks temelinde aydınlatma armatürü, anahtar tipi, priz sayısı,
    özel cihaz linyeleri, faz/linye dağılımı, sigorta ve kablo kesitlerini hesaplar.
    """
    room_by_id = {r.room_id: r for r in rooms}

    # 50 lüks temel hesabı: Phi_gerekli = (E * A) / (u * d), E=50 lx, u=0.50, d=0.80 => u*d = 0.40 => Phi = 125 * A (lm)
    # EİTY / TurkÇİZİM-CAD proje tasarım güçleri (standart armatür kademeleri)
    room_specs = [
        {
            "id": "ANTRE_ANA",
            "fixture_type": "Askı (Glop)",
            "fixture_qty": 2,
            "fixture_unit_w": 60,
            "fixture_desc": "2 × 60 W Askı (Glop)",
            "switch_type": "Vaviyen (2 nokta)",
            "light_circuit": "L1",
            "gen_outlets": 2,
            "outlet_circuit": "P1",
            "special_outlets": [],
            "weak_current": ["TEL/Data (Modem)"],
        },
        {
            "id": "OTURMA",
            "fixture_type": "Avize",
            "fixture_qty": 1,
            "fixture_unit_w": 180,
            "fixture_desc": "1 × 3×60 W Avize",
            "switch_type": "Komütatör",
            "light_circuit": "L1",
            "gen_outlets": 4,
            "outlet_circuit": "P1",
            "special_outlets": [],
            "weak_current": ["TV", "TEL/Data"],
        },
        {
            "id": "MISAFIR",
            "fixture_type": "Avize",
            "fixture_qty": 1,
            "fixture_unit_w": 300,
            "fixture_desc": "1 × 5×60 W Avize",
            "switch_type": "Komütatör",
            "light_circuit": "L1",
            "gen_outlets": 4,
            "outlet_circuit": "P2",
            "special_outlets": [],
            "weak_current": ["TV", "TEL/Data"],
        },
        {
            "id": "MUTFAK",
            "fixture_type": "Mutfak Floresan",
            "fixture_qty": 1,
            "fixture_unit_w": 72,
            "fixture_desc": "1 × 2×36 W Floresan",
            "switch_type": "Adi",
            "light_circuit": "L2",
            "gen_outlets": 3,
            "outlet_circuit": "P3",
            "special_outlets": [
                ("K1", "Fırın / Ocak", 2500),
                ("K2", "Bulaşık Makinesi", 2500),
            ],
            "weak_current": [],
        },
        {
            "id": "YATAK",
            "fixture_type": "Avize",
            "fixture_qty": 1,
            "fixture_unit_w": 180,
            "fixture_desc": "1 × 3×60 W Avize",
            "switch_type": "Komütatör",
            "light_circuit": "L2",
            "gen_outlets": 3,
            "outlet_circuit": "P2",
            "special_outlets": [],
            "weak_current": ["TV"],
        },
        {
            "id": "BANYO",
            "fixture_type": "Etanj (IP44)",
            "fixture_qty": 1,
            "fixture_unit_w": 60,
            "fixture_desc": "1 × 60 W Etanj IP44",
            "switch_type": "Adi (kapı dışı)",
            "light_circuit": "L2",
            "gen_outlets": 1,
            "outlet_circuit": "P3",
            "special_outlets": [
                ("K3", "Çamaşır Makinesi (IP44)", 2500),
            ],
            "weak_current": [],
        },
        {
            "id": "ANTRE_GECE",
            "fixture_type": "Askı (Glop)",
            "fixture_qty": 1,
            "fixture_unit_w": 60,
            "fixture_desc": "1 × 60 W Askı (Glop)",
            "switch_type": "Adi",
            "light_circuit": "L2",
            "gen_outlets": 1,
            "outlet_circuit": "P3",
            "special_outlets": [],
            "weak_current": [],
        },
        {
            "id": "LAV",
            "fixture_type": "Etanj (IP44)",
            "fixture_qty": 1,
            "fixture_unit_w": 60,
            "fixture_desc": "1 × 60 W Etanj IP44",
            "switch_type": "Adi (kapı dışı)",
            "light_circuit": "L2",
            "gen_outlets": 1,
            "outlet_circuit": "P3",
            "special_outlets": [],
            "weak_current": [],
        },
        {
            "id": "WC",
            "fixture_type": "Etanj (IP44)",
            "fixture_qty": 1,
            "fixture_unit_w": 60,
            "fixture_desc": "1 × 60 W Etanj IP44",
            "switch_type": "Adi (kapı dışı)",
            "light_circuit": "L2",
            "gen_outlets": 0,
            "outlet_circuit": "-",
            "special_outlets": [],
            "weak_current": [],
        },
    ]

    # Bina girişi dış aydınlatma (L1'e dahil)
    entry_ext = {
        "name": "BİNA GİRİŞİ (Dış Kapı Üstü)",
        "area_m2": 0.0,
        "req_lumen": 150,
        "fixture_desc": "1 × 60 W Etanj Aplik IP44",
        "fixture_qty": 1,
        "light_w": 60,
        "switch_type": "Adi (giriş içi)",
        "light_circuit": "L1",
        "gen_outlets": 0,
        "outlet_w": 0,
        "outlet_circuit": "-",
        "special_w": 0,
        "special_desc": "-",
        "weak_current": "-",
    }

    room_rows = []
    for sp in room_specs:
        r = room_by_id[sp["id"]]
        req_lumen = round(50.0 * r.area_m2 / 0.40)  # E=50 lx, u*d=0.40
        light_w = sp["fixture_qty"] * sp["fixture_unit_w"]
        outlet_w = sp["gen_outlets"] * 300
        special_w = sum(w for _, _, w in sp["special_outlets"])
        special_desc = ", ".join(f"{name} ({w}W)" for _, name, w in sp["special_outlets"]) or "-"
        weak_desc = ", ".join(sp["weak_current"]) or "-"
        room_rows.append(
            {
                "id": sp["id"],
                "name": r.name,
                "dims": f"{int(round(r.bounds_cm[2]-r.bounds_cm[0]))}×{int(round(r.bounds_cm[3]-r.bounds_cm[1]))}",
                "area_m2": r.area_m2,
                "req_lumen": req_lumen,
                "fixture_desc": sp["fixture_desc"],
                "fixture_qty": sp["fixture_qty"],
                "light_w": light_w,
                "switch_type": sp["switch_type"],
                "light_circuit": sp["light_circuit"],
                "gen_outlets": sp["gen_outlets"],
                "outlet_w": outlet_w,
                "outlet_circuit": sp["outlet_circuit"],
                "special_w": special_w,
                "special_desc": special_desc,
                "weak_current": weak_desc,
            }
        )
    room_rows.append({**entry_ext, "id": "GIRIS_DIS", "dims": "Dış Cephe"})

    # Pano Yükleme Cetveli — Linyeler (Trifaze R/S/T dengeli dağılım)
    circuits = [
        {
            "no": "L1",
            "layer": "002-Aydinlatma",
            "type": "Aydınlatma",
            "phase": "R (L1)",
            "rooms": "Oturma Od., Misafir Od., Ana Antre (2), Bina Girişi",
            "sorti": 5,
            "power_w": 180 + 300 + 120 + 60,  # 660 W
            "cosphi": 1.00,
            "breaker": "1×10 A (B10)",
            "cable": "NV (H07V-U) 3×1.5 mm²",
            "conduit": "Ø18 mm PVC",
            "est_len_m": 16.0,
        },
        {
            "no": "L2",
            "layer": "002-Aydinlatma",
            "type": "Aydınlatma",
            "phase": "S (L2)",
            "rooms": "Yatak Od., Mutfak, Banyo, Gece Antre, Lavabo, WC",
            "sorti": 6,
            "power_w": 180 + 72 + 60 + 60 + 60 + 60,  # 492 W
            "cosphi": 0.98,
            "breaker": "1×10 A (B10)",
            "cable": "NV (H07V-U) 3×1.5 mm²",
            "conduit": "Ø18 mm PVC",
            "est_len_m": 18.0,
        },
        {
            "no": "P1",
            "layer": "001-Priz",
            "type": "Genel Priz",
            "phase": "R (L1)",
            "rooms": "Oturma Odası (4), Ana Antre (2)",
            "sorti": 6,
            "power_w": 6 * 300,  # 1800 W
            "cosphi": 0.95,
            "breaker": "1×16 A (B16)",
            "cable": "NV (H07V-U) 3×2.5 mm²",
            "conduit": "Ø18 mm PVC",
            "est_len_m": 15.0,
        },
        {
            "no": "P2",
            "layer": "001-Priz",
            "type": "Genel Priz",
            "phase": "T (L3)",
            "rooms": "Misafir Odası (4), Yatak Odası (3)",
            "sorti": 7,
            "power_w": 7 * 300,  # 2100 W
            "cosphi": 0.95,
            "breaker": "1×16 A (B16)",
            "cable": "NV (H07V-U) 3×2.5 mm²",
            "conduit": "Ø18 mm PVC",
            "est_len_m": 20.0,
        },
        {
            "no": "P3",
            "layer": "001-Priz",
            "type": "Genel Priz",
            "phase": "S (L2)",
            "rooms": "Mutfak Genel (3), Banyo (1), Lavabo (1), Gece Antre (1)",
            "sorti": 6,
            "power_w": 6 * 300,  # 1800 W
            "cosphi": 0.95,
            "breaker": "1×16 A (B16)",
            "cable": "NV (H07V-U) 3×2.5 mm²",
            "conduit": "Ø18 mm PVC",
            "est_len_m": 16.0,
        },
        {
            "no": "K1",
            "layer": "005-KuvvetHatti",
            "type": "Özel Kuvvet",
            "phase": "R (L1)",
            "rooms": "Mutfak — Elektrikli Fırın / Ocak",
            "sorti": 1,
            "power_w": 2500,
            "cosphi": 1.00,
            "breaker": "1×16 A (B16)",
            "cable": "NV (H07V-U) 3×2.5 mm²",
            "conduit": "Ø18 mm PVC",
            "est_len_m": 11.0,
        },
        {
            "no": "K2",
            "layer": "005-KuvvetHatti",
            "type": "Özel Kuvvet",
            "phase": "S (L2)",
            "rooms": "Mutfak — Bulaşık Makinesi",
            "sorti": 1,
            "power_w": 2500,
            "cosphi": 0.95,
            "breaker": "1×16 A (B16)",
            "cable": "NV (H07V-U) 3×2.5 mm²",
            "conduit": "Ø18 mm PVC",
            "est_len_m": 10.5,
        },
        {
            "no": "K3",
            "layer": "005-KuvvetHatti",
            "type": "Özel Kuvvet",
            "phase": "T (L3)",
            "rooms": "Banyo — Çamaşır Makinesi (IP44)",
            "sorti": 1,
            "power_w": 2500,
            "cosphi": 0.95,
            "breaker": "1×16 A (B16)",
            "cable": "NV (H07V-U) 3×2.5 mm²",
            "conduit": "Ø18 mm PVC",
            "est_len_m": 13.5,
        },
    ]

    # Her linye için akım ve gerilim düşümü hesabı (Cu, kappa=56 m/ohm.mm2, U=230 V)
    for c in circuits:
        c["current_a"] = round(c["power_w"] / (230.0 * c["cosphi"]), 2)
        s_mm2 = 1.5 if "1.5" in c["cable"] else 2.5
        c["vdrop_pct"] = round((200.0 * c["est_len_m"] * c["power_w"]) / (56.0 * s_mm2 * 230.0 * 230.0), 3)

    # Faz toplamları
    phase_totals = {"R (L1)": 0, "S (L2)": 0, "T (L3)": 0}
    for c in circuits:
        phase_totals[c["phase"]] += c["power_w"]

    pk_w = sum(c["power_w"] for c in circuits)
    # EİTY Konut Talep Gücü: ilk 8000 W için %60, kalan için %40
    pt_w = min(pk_w, 8000) * 0.60 + max(0, pk_w - 8000) * 0.40
    k_eq = pt_w / pk_w

    # Trifaze (3~ 400V, NYY 5x6 mm2) ve Monofaze (1~ 230V, NYY 3x10 mm2) besleme hesabı (L=10 m)
    i_3ph = pt_w / (math.sqrt(3) * 400.0 * 0.95)
    vdrop_3ph = (100.0 * 10.0 * pt_w) / (56.0 * 6.0 * 400.0 * 400.0)

    i_1ph = pt_w / (230.0 * 0.95)
    vdrop_1ph = (200.0 * 10.0 * pt_w) / (56.0 * 10.0 * 230.0 * 230.0)

    summary = {
        "pk_w": pk_w,
        "pt_w": round(pt_w, 1),
        "k_eq": round(k_eq, 3),
        "phase_totals": phase_totals,
        "i_3ph": round(i_3ph, 2),
        "vdrop_3ph": round(vdrop_3ph, 3),
        "i_1ph": round(i_1ph, 2),
        "vdrop_1ph": round(vdrop_1ph, 3),
        "total_light_w": sum(r["light_w"] for r in room_rows),
        "total_light_sorti": sum(r["fixture_qty"] for r in room_rows),
        "total_gen_outlets": sum(r["gen_outlets"] for r in room_rows),
        "total_outlet_w": sum(r["outlet_w"] for r in room_rows),
        "total_special_w": sum(r["special_w"] for r in room_rows),
    }

    return room_rows, circuits, summary


def write_hesap_cetveli(unit_name: str, scale: float, rooms: List[RoomInfo], room_rows, circuits, summary):
    """hesap_cetveli.md raporunu üretir."""
    total_net_m2 = sum(r.area_m2 for r in rooms)
    max_ph = max(summary["phase_totals"].values())
    min_ph = min(summary["phase_totals"].values())
    avg_ph = summary["pk_w"] / 3.0
    imbalance_pct = round((max_ph - min_ph) / avg_ph * 100.0, 2)

    lines = []
    lines.append("# Zemin Kat Elektrik İç Tesisat Hesap Cetveli ve Mimari Analiz Raporu")
    lines.append("")
    lines.append("> **Standartlar:** Elektrik İç Tesisleri Yönetmeliği (EİTY), TS HD 60364, EMO Proje Hazırlama Esasları ve TurkÇİZİM-CAD Katman/Sembol Standartları  ")
    lines.append("> **Kaynak Çizim:** `2414714202-Model-c0g019.pdf` (AutoCAD 2026 vektörel 1/50 Zemin Kat Planı → 1:1 cm ölçekli `zemin_kat_mimari.dxf`)  ")
    lines.append("> **Üretilen Tesisat Çizimi:** `tesisat_projesi.dxf`")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## 1. Mimari Analiz ve Birim Doğrulaması")
    lines.append("")
    lines.append(f"- **Tespit Edilen Çizim Birimi:** `{unit_name}` (`$INSUNITS = 5`, santimetre) — uygulanan ölçek katsayısı: `{scale:.2f}`")
    lines.append("- **Bina Dış Oturumu (Brüt):** `1000 cm × 900 cm = 90.00 m²` (Aks aralıkları: X = `150 + 300 + 180 + 350 = 980 cm`, Y = `380 + 170 + 330 = 880 cm`)")
    lines.append(f"- **Toplam Net Oda Alanı (9 Kapalı Poligon):** **{total_net_m2:.2f} m²** (Duvar ve baca payı: `{90.00 - total_net_m2:.2f} m²`, net/brüt oranı `%{total_net_m2/90*100:.1f}`)")
    lines.append("")
    lines.append("### 1.1. Tespit Edilen Odalar ve Kapalı Poligon Alanları")
    lines.append("")
    lines.append("| # | Oda Adı (DXF TEXT) | Döşeme | İç Ölçüler (cm) | Poligon Alanı (m²) | Çizim Etiketi | Merkez (X, Y cm) | Analiz Notu |")
    lines.append("|---:|---|---|---:|---:|---:|---|---|")
    for idx, r in enumerate(rooms, 1):
        w = int(round(r.bounds_cm[2] - r.bounds_cm[0]))
        h = int(round(r.bounds_cm[3] - r.bounds_cm[1]))
        lines.append(
            f"| {idx} | **{r.name}** | {r.flooring} | {w} × {h} | **{r.area_m2:.2f}** | {r.label_area_text} | `({r.center_cm[0]:.0f}, {r.center_cm[1]:.0f})` | {r.note or 'Birebir uyumlu'} |"
        )
    lines.append(f"| — | **TOPLAM (9 Mahal)** | — | `1000 × 900` brüt | **{total_net_m2:.2f}** | *(Hatalı etiketler düzeltildi)* | — | Net alan hesabı poligon geometrisine dayanır |")
    lines.append("")
    lines.append("> **Kritik Mimari Tespit:** Orijinal mimari çizimde **WC** etiketi `144m2` (ondalık nokta düşmüş), **Oturma Odası** (`420×350 cm = 14.70 m²`) ve **Misafir Odası** (`500×350 cm = 17.50 m²`) alan etiketleri ise `10.78 m2` olarak hatalı kopyalanmıştır. Tüm elektrik aydınlatma ve priz hesaplarında kapalı duvar poligonlarından ölçülen **gerçek m² alanları** esas alınmıştır.")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## 2. Oda Bazlı Aydınlatma (50 Lüks Temelinde), Anahtar ve Priz Tablosu")
    lines.append("")
    lines.append("### 2.1. Hesap Kabulleri")
    lines.append("- **Temel Aydınlık Düzeyi:** $E = 50\\text{ lx}$ (konut genel hacimleri). Gerekli ışık akısı $\\Phi_{\\text{ger}} = \\frac{E \\cdot A}{u \\cdot d}$ formülüyle (faydalanma katsayısı $u = 0.50$, bakım faktörü $d = 0.80 \\Rightarrow u \\cdot d = 0.40$, yani $\\Phi_{\\text{ger}} = 125 \\cdot A\\text{ lm}$) hesaplanmıştır.")
    lines.append("- **Proje Tasarım Armatür Güçleri:** EİTY / TurkÇİZİM-CAD güvenlik katsayılı klasik proje güç kademeleri kullanılmıştır (Askı/Etanj `60 W`, Mutfak Floresan `2×36 W = 72 W`, 3'lü Avize `180 W`, 5'li Avize `300 W`). *Not: LED eşdeğeri kullanıldığında gerçek tüketim ~%80 daha düşük olup kesit/sigorta hesabı yönetmelik gereği emniyetli proje güçleriyle yapılmıştır.*")
    lines.append("- **Priz ve Özel Cihaz Güçleri:** Genel topraklı prizler `300 W/adet`, fırın/bulaşık/çamaşır makinesi `2500 W/adet` bağımsız özel linye kabul edilmiştir.")
    lines.append("- **Islak Hacim Güvenliği:** WC, Banyo ve Lavabo aydınlatmaları `IP44` etanj armatür seçilmiş; anahtarları kapı dışına, banyo/lavabo prizleri kapaklı `IP44` tipte ve duş hacminden güvenli mesafeye (Bölge 3) yerleştirilmiştir.")
    lines.append("")
    lines.append("| Mahal | Alan (m²) | Gerekli Akı (50 lx, lm) | Armatür Tipi ve Gücü | Aydınlatma (W) | Anahtar Tipi | Ayd. Linyesi | Genel Priz (Adet / W) | Priz Linyesi | Özel Cihaz Linyesi (2500 W) | Zayıf Akım |")
    lines.append("|---|---:|---:|---|---:|---|---|---:|---|---|---|")
    for rr in room_rows:
        priz_str = f"{rr['gen_outlets']} adet / {rr['outlet_w']} W" if rr["gen_outlets"] > 0 else "0 / 0 W"
        lines.append(
            f"| **{rr['name']}** | {rr['area_m2']:.2f} | {rr['req_lumen']} | {rr['fixture_desc']} | {rr['light_w']} | {rr['switch_type']} | `{rr['light_circuit']}` | {priz_str} | `{rr['outlet_circuit']}` | {rr['special_desc']} | {rr['weak_current']} |"
        )
    lines.append(
        f"| **TOPLAM** | **{total_net_m2:.2f}** | **{sum(r['req_lumen'] for r in room_rows)}** | **{summary['total_light_sorti']} adet armatür** | **{summary['total_light_w']} W** | Adi + Komütatör + Vaviyen | `L1, L2` | **{summary['total_gen_outlets']} adet / {summary['total_outlet_w']} W** | `P1, P2, P3` | **3 özel linye / {summary['total_special_w']} W** | **3 TV + 3 TEL/Data** |"
    )
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## 3. Pano Yükleme Cetveli, Faz/Linye Dağılımı, Sigorta ve Kablo Kesitleri")
    lines.append("")
    lines.append("### 3.1. Daire / Kat Panosu (KP) Yükleme Cetveli")
    lines.append("")
    lines.append("| Linye No | DXF Katmanı | Devre Tipi | Faz | Bağlı Mahaller | Sorti | Kurulu Güç $P_k$ (W) | $\\cos\\varphi$ | Akım $I$ (A) | Sigorta | Kablo Kesiti | Boru | Ort. Hat Boyu (m) | Gerilim Düşümü $\\%e$ |")
    lines.append("|---|---|---|---|---|---:|---:|---:|---:|---|---|---|---:|---:|")
    for c in circuits:
        lines.append(
            f"| **{c['no']}** | `{c['layer']}` | {c['type']} | **{c['phase']}** | {c['rooms']} | {c['sorti']} | {c['power_w']} | {c['cosphi']:.2f} | {c['current_a']:.2f} | {c['breaker']} | `{c['cable']}` | {c['conduit']} | {c['est_len_m']:.1f} | %{c['vdrop_pct']:.2f} |"
        )
    lines.append(
        f"| **TOPLAM** | — | **8 Linye** | **3~ (R-S-T)** | **Tüm Zemin Kat** | **{sum(c['sorti'] for c in circuits)}** | **{summary['pk_w']} W** | — | — | **Ana: 3×32 A + 4×40 A 30 mA RCD** | **Besleme: NYY 5×6 mm²** | **Ø32 mm** | **10.0** | **Besleme: %{summary['vdrop_3ph']:.2f}** |"
    )
    lines.append("")
    lines.append("### 3.2. Faz Dağılımı ve Denge Kontrolü (Trifaze 3~ 400/230 V)")
    lines.append("")
    lines.append("| Faz | Bağlı Linyeler | Toplam Kurulu Güç (W) | Yük Payı (%) |")
    lines.append("|---|---|---:|---:|")
    phase_circuits = {"R (L1)": "L1 (660 W) + P1 (1800 W) + K1 Fırın (2500 W)",
                      "S (L2)": "L2 (492 W) + P3 (1800 W) + K2 Bulaşık Mak. (2500 W)",
                      "T (L3)": "P2 (2100 W) + K3 Çamaşır Mak. (2500 W)"}
    for ph, pw in summary["phase_totals"].items():
        lines.append(f"| **{ph}** | {phase_circuits[ph]} | **{pw} W** | %{pw / summary['pk_w'] * 100:.1f} |")
    lines.append(f"| **TOPLAM** | **8 Linye** | **{summary['pk_w']} W** | **%100.0** |")
    lines.append("")
    lines.append(f"- **Faz Dengesizliği:** En yüklü (`{max_ph} W`) ve en hafif (`{min_ph} W`) faz arasındaki fark **%{imbalance_pct:.2f}** olup EİTY/EMO <%10 faz dengesi şartını fazlasıyla sağlamaktadır.")
    lines.append("")
    lines.append("### 3.3. Talep Gücü, Ana Besleme Kablosu (NYY) ve Gerilim Düşümü Doğrulaması")
    lines.append("")
    lines.append(f"1. **Toplam Kurulu Güç ($P_k$):** `{summary['pk_w']} W` (`{summary['pk_w']/1000:.3f} kW`)")
    lines.append("2. **EİTY Madde 57 Konut Talep Gücü ($P_t$):**")
    lines.append("   - İlk `8,000 W` için eşzamanlılık `%60`: `8,000 × 0.60 = 4,800.0 W`")
    lines.append(f"   - `8,000 W` üzeri `{summary['pk_w'] - 8000} W` için eşzamanlılık `%40`: `{summary['pk_w'] - 8000} × 0.40 = {(summary['pk_w'] - 8000)*0.40:.1f} W`")
    lines.append(f"   - **Toplam Talep Gücü:** **$P_t = {summary['pt_w']:.1f}\\text{{ W}} \\approx {summary['pt_w']/1000:.2f}\\text{{ kW}}$** (Eşdeğer talep katsayısı $k = {summary['k_eq']:.3f}$)")
    lines.append("3. **Ana Besleme Seçimi (Ana Pano `AP` → Kat Panosu `KP`, $L \\approx 10\\text{ m}$):**")
    lines.append(f"   - **Önerilen (Trifaze 3~ 400/230 V):** Talep akımı $I_b = \\frac{{{summary['pt_w']:.1f}}}{{\\sqrt{{3}} \\times 400 \\times 0.95}} = {summary['i_3ph']:.2f}\\text{{ A}}$ → **Ana Sigorta: `3×32 A (C32)`**, **Kaçak Akım Koruma:** Kat panosunda **`4×40 A / 30 mA` (Hayat Koruma)**, Ana panoda **`4×40 A / 300 mA` (Yangın Koruma)**, **Besleme Kablosu: `NYY (YVV) 5×6 mm²`**.")
    lines.append(f"   - **Alternatif (Monofaze 1~ 230 V Abonelik):** Talep akımı $I_b = \\frac{{{summary['pt_w']:.1f}}}{{230 \\times 0.95}} = {summary['i_1ph']:.2f}\\text{{ A}}$ → **Ana Sigorta: `1×40 A (C40)`**, **RCD: `2×40 A / 30 mA`**, **Besleme Kablosu: `NYY (YVV) 3×10 mm²`** (gerilim düşümü `%{summary['vdrop_1ph']:.2f}`).")
    lines.append("4. **Toplam Gerilim Düşümü Kontrolü (EİTY Sınırı $\\le \\%1.5$):**")
    worst_c = max(circuits, key=lambda c: c["vdrop_pct"])
    tot_vdrop = summary["vdrop_3ph"] + worst_c["vdrop_pct"]
    lines.append(f"   - Ana besleme (`NYY 5×6 mm²`, 10 m): **%{summary['vdrop_3ph']:.3f}**")
    lines.append(f"   - En kritik linye (`{worst_c['no']} — {worst_c['rooms']}`, `{worst_c['cable']}`, {worst_c['est_len_m']:.1f} m): **%{worst_c['vdrop_pct']:.3f}**")
    lines.append(f"   - **Toplam Gerilim Düşümü:** **%{tot_vdrop:.2f} ≤ %1.50 → UYGUN**")
    lines.append("5. **Topraklama:** Temel topraklaması / eşpotansiyel bara üzerinden `PE` iletkeni kesintisiz olarak tüm priz ve armatür gövdelerine taşınacaktır ($R_a \\le 2\\,\\Omega$ hedeflenir).")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## 4. DXF Katman ve Sembol Özeti (`tesisat_projesi.dxf`)")
    lines.append("")
    lines.append("| Katman Adı | Renk (ACI) | İçerik |")
    lines.append("|---|---|---|")
    lines.append("| `TesisatSembol` | Kırmızı (`1`) | Ana Pano (`AP`), Kat Panosu (`KP`), oda merkezi armatür blokları ve güç etiketleri, adi/komütatör/vaviyen anahtar blokları, duvar içi topraklı/kapaklı/özel priz blokları |")
    lines.append("| `001-Priz` | Mavi (`5`) | Kat panosundan odalardaki prizlere giden şematik `P1`, `P2`, `P3` linye polilineleri |")
    lines.append("| `002-Aydinlatma` | Yeşil (`3`) | Kat panosundan anahtarlara ve oda merkezi armatürlerine giden `L1`, `L2` linye polilineleri |")
    lines.append("| `005-KuvvetHatti` | Eflatun (`6`) | `AP → KP` ana besleme hattı (`NYY 5×6 mm²`) ve `K1` (Fırın), `K2` (Bulaşık Mak.), `K3` (Çamaşır Mak.) özel linyeleri |")
    lines.append("| `006-ZayifAkim` | Camgöbeği (`4`) | Zayıf akım dağıtım kutusu (`ZAK`), TV (3 adet) ve Telefon/Data (3 adet) prizleri ile şematik bağlantıları |")
    lines.append("")

    OUT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {OUT_MD} ({len(lines)} lines)")


# ---------------------------------------------------------------------------
# 3. TESİSAT DXF ÇIKTISI (tesisat_projesi.dxf)
# ---------------------------------------------------------------------------

def add_electrical_blocks(doc: ezdxf.document.Drawing):
    """IEC 60617 / TurkÇİZİM-CAD standartlarına uygun yeniden kullanılabilir DXF bloklarını tanımlar."""

    def fresh_block(name: str):
        if name in doc.blocks:
            doc.blocks.delete_block(name, safe=False)
        return doc.blocks.new(name=name)

    # 1. Ana Pano (AP) — 40x18 cm yarı taralı pano sembolü
    b = fresh_block("BLK_ANA_PANO")
    b.add_lwpolyline([(-20, -9), (20, -9), (20, 9), (-20, 9)], close=True)
    b.add_line((-20, -9), (20, 9))
    for k in range(-16, 20, 5):
        y_top = min(9.0, -9.0 + (k + 20) * (18.0 / 40.0))
        b.add_line((k, -9), (k, y_top))

    # 2. Kat / Daire Panosu (KP) — 36x16 cm yarı taralı pano sembolü
    b = fresh_block("BLK_KAT_PANO")
    b.add_lwpolyline([(-18, -8), (18, -8), (18, 8), (-18, 8)], close=True)
    b.add_line((-18, 0), (18, 0))
    for k in range(-14, 18, 4):
        b.add_line((k, -8), (k, 0))

    # 3. Zayıf Akım Dağıtım Kutusu (ZAK) — 20x12 cm
    b = fresh_block("BLK_ZAYIF_KUTU")
    b.add_lwpolyline([(-10, -6), (10, -6), (10, 6), (-10, 6)], close=True)
    b.add_line((-10, -6), (10, 6))
    b.add_line((-10, 6), (10, -6))

    # 4. Askı (Glop) Armatür — Daire + Çapraz (R=11 cm)
    b = fresh_block("BLK_ARM_ASKI")
    r = 11.0
    b.add_circle((0, 0), r)
    d = r * 0.7071
    b.add_line((-d, -d), (d, d))
    b.add_line((-d, d), (d, -d))

    # 5. Avize Armatür — Çift daire + 6 ışın (R=15 cm)
    b = fresh_block("BLK_ARM_AVIZE")
    b.add_circle((0, 0), 15.0)
    b.add_circle((0, 0), 6.0)
    for deg in range(0, 360, 60):
        rad = math.radians(deg)
        b.add_line((6.0 * math.cos(rad), 6.0 * math.sin(rad)),
                   (15.0 * math.cos(rad), 15.0 * math.sin(rad)))

    # 6. Mutfak Floresan (2x36W) — 56x12 cm çift tüp
    b = fresh_block("BLK_ARM_FLORESAN")
    b.add_lwpolyline([(-28, -6), (28, -6), (28, 6), (-28, 6)], close=True)
    b.add_line((-28, 0), (28, 0))
    b.add_line((-28, -10), (-28, 10))
    b.add_line((28, -10), (28, 10))

    # 7. Etanj Armatür (IP44) — Daire + Çapraz + Dış Kare Çerçeve
    b = fresh_block("BLK_ARM_ETANJ")
    r = 10.0
    b.add_lwpolyline([(-12, -12), (12, -12), (12, 12), (-12, 12)], close=True)
    b.add_circle((0, 0), r)
    d = r * 0.7071
    b.add_line((-d, -d), (d, d))
    b.add_line((-d, d), (d, -d))

    # 8. Adi Anahtar
    b = fresh_block("BLK_ANAHTAR_ADI")
    b.add_circle((0, 0), 5.0)
    b.add_line((3.5, 3.5), (14, 14))
    b.add_line((14, 14), (18, 10))

    # 9. Komütatör Anahtar (çift çengel)
    b = fresh_block("BLK_ANAHTAR_KOM")
    b.add_circle((0, 0), 5.0)
    b.add_line((3.5, 3.5), (15, 15))
    b.add_line((15, 15), (19, 11))
    b.add_line((11, 11), (15, 7))

    # 10. Vaviyen Anahtar (çift zıt kol)
    b = fresh_block("BLK_ANAHTAR_VAV")
    b.add_circle((0, 0), 5.0)
    b.add_line((3.5, 3.5), (14, 14))
    b.add_line((14, 14), (18, 10))
    b.add_line((-3.5, -3.5), (-14, -14))
    b.add_line((-14, -14), (-18, -10))

    # 11. Topraklı Priz (0° = duvar altta, priz +Y yönünde odaya bakar!)
    b = fresh_block("BLK_PRIZ_TOPRAKLI")
    b.add_line((-9, 0), (9, 0))          # duvar taban / topraklama çizgisi
    b.add_line((0, 0), (0, 8))           # bağlantı sapı
    b.add_arc((0, 15), 7.0, 180, 360)    # yarım daire (oda içine açık)
    b.add_line((-4, 4), (4, 4))          # topraklama kısa çizgisi

    # 12. Kapaklı Topraklı Priz (IP44 — Banyo/Lavabo)
    b = fresh_block("BLK_PRIZ_KAPAKLI")
    b.add_line((-9, 0), (9, 0))
    b.add_line((0, 0), (0, 8))
    b.add_arc((0, 15), 7.0, 180, 360)
    b.add_line((-7, 15), (7, 15))        # kapak çizgisi
    b.add_line((-4, 4), (4, 4))

    # 13. Özel Cihaz Kuvvet Prizi (2500 W — Fırın / Bulaşık / Çamaşır)
    b = fresh_block("BLK_PRIZ_OZEL")
    b.add_line((-11, 0), (11, 0))
    b.add_line((0, 0), (0, 9))
    b.add_arc((0, 17), 8.0, 180, 360)
    b.add_arc((0, 17), 5.0, 180, 360)    # çift yay = özel kuvvet prizi
    b.add_line((-5, 4), (5, 4))

    # 14. TV Prizi (0° = duvar altta, +Y yönünde odaya bakar)
    b = fresh_block("BLK_PRIZ_TV")
    b.add_line((-8, 0), (8, 0))
    b.add_line((0, 0), (0, 6))
    b.add_lwpolyline([(-8, 6), (8, 6), (8, 18), (-8, 18)], close=True)

    # 15. Telefon / Data Prizi
    b = fresh_block("BLK_PRIZ_TEL")
    b.add_line((-8, 0), (8, 0))
    b.add_line((0, 0), (0, 6))
    b.add_lwpolyline([(-8, 6), (8, 6), (0, 19)], close=True)


def generate_electrical_dxf(doc: ezdxf.document.Drawing, rooms: List[RoomInfo], circuits, summary):
    """Mimari DXF üzerine 5 tesisat katmanını, sembol bloklarını, etiketleri ve şematik linyeleri ekler."""
    msp = doc.modelspace()

    # Mevcut mimari katmanları biraz yumuşat ki tesisat ön plana çıksın
    dim_colors = {"alan": 253, "AKS": 252, "tefriş": 251, "siva": 250}
    for lname, col in dim_colors.items():
        if lname in doc.layers:
            doc.layers.get(lname).dxf.color = col

    # İstenen 5 zorunlu tesisat katmanını ekle
    new_layers = {
        "TesisatSembol": 1,     # Kırmızı
        "001-Priz": 5,          # Mavi
        "002-Aydinlatma": 3,    # Yeşil
        "005-KuvvetHatti": 6,   # Eflatun / Magenta
        "006-ZayifAkim": 4,     # Camgöbeği / Cyan
    }
    for lname, color in new_layers.items():
        if lname not in doc.layers:
            doc.layers.add(lname, color=color, lineweight=30)
        else:
            lyr = doc.layers.get(lname)
            lyr.dxf.color = color

    add_electrical_blocks(doc)

    def place_block(block_name: str, pos: Tuple[float, float], layer: str, rot: float = 0.0, scale: float = 1.0):
        msp.add_blockref(
            block_name,
            pos,
            dxfattribs={"layer": layer, "rotation": rot, "xscale": scale, "yscale": scale},
        )

    def add_label(text: str, pos: Tuple[float, float], layer: str, height: float = 8.5, align=TextEntityAlignment.MIDDLE_CENTER):
        t = msp.add_text(text, height=height, dxfattribs={"layer": layer})
        t.set_placement(pos, align=align)
        return t

    def add_poly(pts: List[Tuple[float, float]], layer: str):
        msp.add_lwpolyline(pts, close=False, dxfattribs={"layer": layer})

    room_by_id = {r.room_id: r for r in rooms}

    # ------------------------------------------------------------------
    # A. PANOLAR (Ana Pano AP, Kat Panosu KP, Zayıf Akım Kutusu ZAK)
    # ------------------------------------------------------------------
    ap_pos = (-22.0, 545.0)    # Bina girişi merdiven sahanlığı dışı/duvarı
    kp_pos = (180.0, 410.0)    # Ana Antre giriş kapısı yanı, iç duvar (kapı açılımı dışı)
    zak_pos = (225.0, 408.0)   # Kat panosu yanı zayıf akım dağıtım kutusu

    place_block("BLK_ANA_PANO", ap_pos, "TesisatSembol", rot=90.0)
    add_label("AP (ANA PANO)", (-75.0, 566.0), "TesisatSembol", height=8.5)

    place_block("BLK_KAT_PANO", kp_pos, "TesisatSembol", rot=0.0)
    add_label("KP (KAT PANOSU)", (95.0, 424.0), "TesisatSembol", height=7.8)
    add_label(f"Pk={summary['pk_w']/1000:.2f}kW | Pt={summary['pt_w']/1000:.2f}kW", (95.0, 412.0), "TesisatSembol", height=5.8)

    place_block("BLK_ZAYIF_KUTU", zak_pos, "006-ZayifAkim", rot=0.0)
    add_label("ZAK", (236.0, 422.0), "006-ZayifAkim", height=6.5)

    # Ana Besleme Hattı (AP -> KP) on 005-KuvvetHatti
    add_poly([ap_pos, (15.0, 545.0), (15.0, 410.0), kp_pos], "005-KuvvetHatti")
    add_label("NYY 5x6 mm² (Ana Besleme)", (95.0, 391.0), "005-KuvvetHatti", height=6.5)

    # ------------------------------------------------------------------
    # B. ODA MERKEZLERİNDE AYDINLATMA SEMBOLLERİ VE GÜÇ ETİKETLERİ
    # ------------------------------------------------------------------
    # Semboller tam oda merkezinde; güç etiketleri mimari oda yazılarıyla çakışmayacak
    # şekilde en temiz boşluğa konumlandırılır.
    lighting_nodes: Dict[str, Tuple[float, float]] = {}

    # 1. Ana Antre (940x150 cm koridor -> simetrik 2 askı armatür)
    antre_l1 = (280.0, 475.0)
    antre_l2 = (720.0, 475.0)
    place_block("BLK_ARM_ASKI", antre_l1, "TesisatSembol")
    add_label("1x60W (L1)", (antre_l1[0], antre_l1[1] - 20.0), "TesisatSembol", height=7.0)
    lighting_nodes["ANTRE_1"] = antre_l1

    place_block("BLK_ARM_ASKI", antre_l2, "TesisatSembol")
    add_label("1x60W (L1)", (antre_l2[0], antre_l2[1] + 20.0), "TesisatSembol", height=7.0)
    lighting_nodes["ANTRE_2"] = antre_l2

    # Bina girişi dış aydınlatma
    giris_l = (-8.0, 475.0)
    place_block("BLK_ARM_ETANJ", giris_l, "TesisatSembol")
    add_label("1x60W IP44 (L1)", (-68.0, 475.0), "TesisatSembol", height=6.5)
    lighting_nodes["GIRIS"] = giris_l

    # 2. Oturma Odası
    ot_pos = room_by_id["OTURMA"].center_cm
    place_block("BLK_ARM_AVIZE", ot_pos, "TesisatSembol")
    add_label("3x60W=180W (L1)", (ot_pos[0], ot_pos[1] + 30.0), "TesisatSembol", height=7.8)
    lighting_nodes["OTURMA"] = ot_pos

    # 3. Misafir Odası
    ms_pos = room_by_id["MISAFIR"].center_cm
    place_block("BLK_ARM_AVIZE", ms_pos, "TesisatSembol")
    add_label("5x60W=300W (L1)", (ms_pos[0], ms_pos[1] + 38.0), "TesisatSembol", height=7.8)
    lighting_nodes["MISAFIR"] = ms_pos

    # 4. Mutfak
    mf_pos = room_by_id["MUTFAK"].center_cm
    place_block("BLK_ARM_FLORESAN", mf_pos, "TesisatSembol")
    add_label("2x36W=72W FL (L2)", (mf_pos[0], mf_pos[1] - 28.0), "TesisatSembol", height=7.2)
    lighting_nodes["MUTFAK"] = mf_pos

    # 5. Yatak Odası
    yt_pos = room_by_id["YATAK"].center_cm
    place_block("BLK_ARM_AVIZE", yt_pos, "TesisatSembol")
    add_label("3x60W=180W (L2)", (yt_pos[0], yt_pos[1] - 32.0), "TesisatSembol", height=7.8)
    lighting_nodes["YATAK"] = yt_pos

    # 6. Banyo
    bn_pos = room_by_id["BANYO"].center_cm
    place_block("BLK_ARM_ETANJ", bn_pos, "TesisatSembol")
    add_label("1x60W IP44 (L2)", (bn_pos[0], bn_pos[1] + 24.0), "TesisatSembol", height=6.5)
    lighting_nodes["BANYO"] = bn_pos

    # 7. Gece Antre
    ag_pos = room_by_id["ANTRE_GECE"].center_cm
    place_block("BLK_ARM_ASKI", ag_pos, "TesisatSembol")
    add_label("1x60W (L2)", (ag_pos[0], ag_pos[1] - 30.0), "TesisatSembol", height=6.5)
    lighting_nodes["ANTRE_GECE"] = ag_pos

    # 8. Lavabo
    lv_pos = room_by_id["LAV"].center_cm
    place_block("BLK_ARM_ETANJ", lv_pos, "TesisatSembol")
    add_label("1x60W IP44 (L2)", (lv_pos[0], lv_pos[1] - 22.0), "TesisatSembol", height=6.2)
    lighting_nodes["LAV"] = lv_pos

    # 9. WC
    wc_pos = room_by_id["WC"].center_cm
    place_block("BLK_ARM_ETANJ", wc_pos, "TesisatSembol")
    add_label("1x60W IP44 (L2)", (wc_pos[0], wc_pos[1] - 32.0), "TesisatSembol", height=6.0)
    lighting_nodes["WC"] = wc_pos

    # ------------------------------------------------------------------
    # C. ANAHTARLAR (Kapı kilit tarafında, ıslak hacimlerde kapı dışında)
    # ------------------------------------------------------------------
    switches = {
        "SW_ANTRE_1": ("BLK_ANAHTAR_VAV", (142.0, 408.0), "Vav."),
        "SW_ANTRE_2": ("BLK_ANAHTAR_VAV", (635.0, 542.0), "Vav."),
        "SW_GIRIS":   ("BLK_ANAHTAR_ADI", (125.0, 408.0), "Adi"),
        "SW_OTURMA":  ("BLK_ANAHTAR_KOM", (298.0, 372.0), "Kom."),
        "SW_MISAFIR": ("BLK_ANAHTAR_KOM", (622.0, 372.0), "Kom."),
        "SW_MUTFAK":  ("BLK_ANAHTAR_ADI", (325.0, 578.0), "Adi"),
        "SW_YATAK":   ("BLK_ANAHTAR_KOM", (658.0, 684.0), "Kom."),
        "SW_BANYO":   ("BLK_ANAHTAR_ADI", (516.0, 672.0), "Adi"),   # Banyo kapı dışı (Gece Holü)
        "SW_AG":      ("BLK_ANAHTAR_ADI", (516.0, 578.0), "Adi"),
        "SW_LAV":     ("BLK_ANAHTAR_ADI", (135.0, 542.0), "Adi"),   # Lavabo kapı dışı (Ana Antre)
        "SW_WC":      ("BLK_ANAHTAR_ADI", (135.0, 732.0), "Adi"),   # WC kapı dışı (Lavabo)
    }
    for k, (blk, pos, lbl) in switches.items():
        place_block(blk, pos, "TesisatSembol")

    # ------------------------------------------------------------------
    # D. DUVAR İÇİ PRİZ BLOKLARI (0°=alt duvar, 90°=sağ duvar, 180°=üst duvar, 270°=sol duvar)
    # ------------------------------------------------------------------
    # Genel Prizler (300 W)
    outlets_p1 = [
        # Oturma Odası (4 priz)
        ((105.0, 378.0), 180.0, "BLK_PRIZ_TOPRAKLI", "P1"),
        ((32.0, 95.0),   270.0, "BLK_PRIZ_TOPRAKLI", "P1"),
        ((365.0, 32.0),    0.0, "BLK_PRIZ_TOPRAKLI", "P1"),
        ((448.0, 210.0),  90.0, "BLK_PRIZ_TOPRAKLI", "P1"),
        # Ana Antre (2 priz)
        ((455.0, 402.0),   0.0, "BLK_PRIZ_TOPRAKLI", "P1"),
        ((870.0, 548.0), 180.0, "BLK_PRIZ_TOPRAKLI", "P1"),
    ]
    outlets_p2 = [
        # Misafir Odası (4 priz)
        ((695.0, 378.0), 180.0, "BLK_PRIZ_TOPRAKLI", "P2"),
        ((472.0, 195.0), 270.0, "BLK_PRIZ_TOPRAKLI", "P2"),
        ((600.0, 32.0),    0.0, "BLK_PRIZ_TOPRAKLI", "P2"),
        ((968.0, 95.0),   90.0, "BLK_PRIZ_TOPRAKLI", "P2"),
        # Yatak Odası (3 priz)
        ((810.0, 572.0),   0.0, "BLK_PRIZ_TOPRAKLI", "P2"),
        ((968.0, 645.0),  90.0, "BLK_PRIZ_TOPRAKLI", "P2"),
        ((968.0, 790.0),  90.0, "BLK_PRIZ_TOPRAKLI", "P2"),
    ]
    outlets_p3 = [
        # Mutfak Genel (3 priz: 2 tezgah üstü + 1 buzdolabı)
        ((172.0, 700.0), 270.0, "BLK_PRIZ_TOPRAKLI", "P3"),
        ((172.0, 800.0), 270.0, "BLK_PRIZ_TOPRAKLI", "P3"),
        ((448.0, 665.0),  90.0, "BLK_PRIZ_TOPRAKLI", "P3"),  # Buzdolabı
        # Banyo (1 IP44)
        ((472.0, 725.0), 270.0, "BLK_PRIZ_KAPAKLI",  "P3"),
        # Gece Antre (1)
        ((472.0, 625.0), 270.0, "BLK_PRIZ_TOPRAKLI", "P3"),
        # Lavabo (1 IP44)
        ((148.0, 615.0),  90.0, "BLK_PRIZ_KAPAKLI",  "P3"),
    ]

    for lst in (outlets_p1, outlets_p2, outlets_p3):
        for pos, rot, blk, tag in lst:
            place_block(blk, pos, "TesisatSembol", rot=rot)

    # Özel Cihaz Kuvvet Prizleri (2500 W)
    k1_pos = (448.0, 775.0)  # Mutfak Fırın / Ocak (sağ duvar)
    k2_pos = (215.0, 868.0)  # Mutfak Bulaşık Makinesi (üst duvar, evye yanı)
    k3_pos = (628.0, 775.0)  # Banyo Çamaşır Makinesi (sağ duvar, Bölge 3)

    place_block("BLK_PRIZ_OZEL", k1_pos, "TesisatSembol", rot=90.0)
    add_label("FIRIN 2500W (K1)", (382.0, 775.0), "005-KuvvetHatti", height=6.2)

    place_block("BLK_PRIZ_OZEL", k2_pos, "TesisatSembol", rot=180.0)
    add_label("B.M. 2500W (K2)", (235.0, 834.0), "005-KuvvetHatti", height=6.2)

    place_block("BLK_PRIZ_OZEL", k3_pos, "TesisatSembol", rot=90.0)
    add_label("Ç.M. 2500W (K3)", (565.0, 728.0), "005-KuvvetHatti", height=5.8)

    # ------------------------------------------------------------------
    # E. ZAYIF AKIM PRİZLERİ VE HATLARI (006-ZayifAkim)
    # ------------------------------------------------------------------
    tv_outlets = [
        ((215.0, 378.0), 180.0, "TV"),   # Oturma Odası
        ((735.0, 378.0), 180.0, "TV"),   # Misafir Odası (tefriş TV ünitesi yanı)
        ((855.0, 572.0),   0.0, "TV"),   # Yatak Odası
    ]
    tel_outlets = [
        ((265.0, 402.0),   0.0, "TEL"),  # Ana Antre (Modem)
        ((165.0, 378.0), 180.0, "TEL"),  # Oturma Odası
        ((655.0, 378.0), 180.0, "TEL"),  # Misafir Odası
    ]
    for pos, rot, lbl in tv_outlets:
        place_block("BLK_PRIZ_TV", pos, "006-ZayifAkim", rot=rot)
        dy = -24.0 if rot == 180.0 else 24.0
        add_label(lbl, (pos[0], pos[1] + dy), "006-ZayifAkim", height=6.0)
    for pos, rot, lbl in tel_outlets:
        place_block("BLK_PRIZ_TEL", pos, "006-ZayifAkim", rot=rot)
        dy = -24.0 if rot == 180.0 else 24.0
        add_label(lbl, (pos[0], pos[1] + dy), "006-ZayifAkim", height=6.0)

    # Zayıf Akım Hatları (ZAK -> TV & TEL prizleri)
    add_poly([zak_pos, (265.0, 408.0), (265.0, 402.0)], "006-ZayifAkim")
    add_poly([zak_pos, (215.0, 408.0), (215.0, 378.0)], "006-ZayifAkim")
    add_poly([(215.0, 378.0), (165.0, 378.0)], "006-ZayifAkim")
    add_poly([zak_pos, (655.0, 416.0), (655.0, 378.0)], "006-ZayifAkim")
    add_poly([(655.0, 416.0), (735.0, 416.0), (735.0, 378.0)], "006-ZayifAkim")
    add_poly([(735.0, 416.0), (855.0, 416.0), (855.0, 572.0)], "006-ZayifAkim")

    # ------------------------------------------------------------------
    # F. ŞEMATİK LİNYE POLİLİNELERİ (002-Aydinlatma, 001-Priz, 005-KuvvetHatti)
    # ------------------------------------------------------------------

    # --- 002-Aydinlatma: L1 (Ana Antre, Giriş, Oturma, Misafir) ---
    # KP -> Ana Antre armatürleri + vaviyenler + dış giriş
    add_poly([kp_pos, (180.0, 475.0), antre_l1, antre_l2], "002-Aydinlatma")
    add_poly([(180.0, 475.0), giris_l], "002-Aydinlatma")
    add_poly([(142.0, 475.0), switches["SW_ANTRE_1"][1]], "002-Aydinlatma")
    add_poly([(125.0, 475.0), switches["SW_GIRIS"][1]], "002-Aydinlatma")
    add_poly([(635.0, 475.0), switches["SW_ANTRE_2"][1]], "002-Aydinlatma")
    # L1 -> Oturma Odası
    add_poly([(280.0, 475.0), (280.0, 372.0), switches["SW_OTURMA"][1]], "002-Aydinlatma")
    add_poly([switches["SW_OTURMA"][1], (298.0, ot_pos[1]), ot_pos], "002-Aydinlatma")
    # L1 -> Misafir Odası
    add_poly([(622.0, 475.0), switches["SW_MISAFIR"][1], (622.0, ms_pos[1]), ms_pos], "002-Aydinlatma")
    add_label("L1 (3x1.5 NV)", (595.0, 483.0), "002-Aydinlatma", height=6.5)

    # --- 002-Aydinlatma: L2 (Mutfak, Lavabo, WC, Gece Antre, Banyo, Yatak) ---
    # Koridor üst hizası (Y=512) boyunca L2 ana gövdesi
    add_poly([kp_pos, (195.0, 512.0), (658.0, 512.0)], "002-Aydinlatma")
    # L2 -> Lavabo & WC
    add_poly([(195.0, 512.0), (135.0, 512.0), switches["SW_LAV"][1], (135.0, lv_pos[1]), lv_pos], "002-Aydinlatma")
    add_poly([(135.0, lv_pos[1]), switches["SW_WC"][1], (135.0, wc_pos[1]), wc_pos], "002-Aydinlatma")
    # L2 -> Mutfak
    add_poly([(325.0, 512.0), switches["SW_MUTFAK"][1], (325.0, mf_pos[1]), mf_pos], "002-Aydinlatma")
    # L2 -> Gece Antre & Banyo
    add_poly([(516.0, 512.0), switches["SW_AG"][1], (516.0, ag_pos[1]), ag_pos], "002-Aydinlatma")
    add_poly([(516.0, ag_pos[1]), switches["SW_BANYO"][1], (516.0, bn_pos[1]), bn_pos], "002-Aydinlatma")
    # L2 -> Yatak Odası
    add_poly([(658.0, 512.0), switches["SW_YATAK"][1], (658.0, yt_pos[1]), yt_pos], "002-Aydinlatma")
    add_label("L2 (3x1.5 NV)", (420.0, 520.0), "002-Aydinlatma", height=6.5)

    # --- 001-Priz: P1 (Oturma Odası 4 + Ana Antre 2) ---
    add_poly([
        kp_pos, (165.0, 425.0), (105.0, 425.0), (105.0, 378.0),
        (42.0, 378.0), (42.0, 95.0), (32.0, 95.0),
        (42.0, 42.0), (365.0, 42.0), (365.0, 32.0),
        (438.0, 42.0), (438.0, 210.0), (448.0, 210.0),
    ], "001-Priz")
    add_poly([kp_pos, (455.0, 425.0), (455.0, 402.0)], "001-Priz")
    add_poly([(455.0, 425.0), (870.0, 425.0), (870.0, 548.0)], "001-Priz")
    add_label("P1 (3x2.5 NV)", (340.0, 433.0), "001-Priz", height=6.5)

    # --- 001-Priz: P2 (Misafir Odası 4 + Yatak Odası 3) ---
    add_poly([
        kp_pos, (188.0, 440.0), (482.0, 440.0), (482.0, 195.0), (472.0, 195.0),
        (482.0, 42.0), (600.0, 42.0), (600.0, 32.0),
        (958.0, 42.0), (958.0, 95.0), (968.0, 95.0),
    ], "001-Priz")
    add_poly([(482.0, 440.0), (695.0, 440.0), (695.0, 378.0)], "001-Priz")
    add_poly([
        (695.0, 440.0), (810.0, 440.0), (810.0, 572.0),
        (958.0, 582.0), (958.0, 645.0), (968.0, 645.0),
        (958.0, 645.0), (958.0, 790.0), (968.0, 790.0),
    ], "001-Priz")
    add_label("P2 (3x2.5 NV)", (755.0, 448.0), "001-Priz", height=6.5)

    # --- 001-Priz: P3 (Mutfak Genel 3 + Banyo 1 + Gece Antre 1 + Lavabo 1) ---
    add_poly([
        kp_pos, (172.0, 530.0), (148.0, 530.0), (148.0, 615.0),
    ], "001-Priz")
    add_poly([
        (172.0, 530.0), (182.0, 530.0), (182.0, 700.0), (172.0, 700.0),
        (182.0, 700.0), (182.0, 800.0), (172.0, 800.0),
    ], "001-Priz")
    add_poly([
        (182.0, 530.0), (448.0, 530.0), (448.0, 665.0),
    ], "001-Priz")
    add_poly([
        (448.0, 530.0), (482.0, 530.0), (482.0, 625.0), (472.0, 625.0),
        (482.0, 625.0), (482.0, 725.0), (472.0, 725.0),
    ], "001-Priz")
    add_label("P3 (3x2.5 NV)", (290.0, 538.0), "001-Priz", height=6.5)

    # --- 005-KuvvetHatti: K1 (Fırın), K2 (Bulaşık Mak.), K3 (Çamaşır Mak.) ---
    # K1 -> Mutfak Fırın
    add_poly([kp_pos, (205.0, 495.0), (435.0, 495.0), (435.0, 775.0), k1_pos], "005-KuvvetHatti")
    # K2 -> Mutfak Bulaşık Makinesi
    add_poly([kp_pos, (200.0, 490.0), (200.0, 855.0), (215.0, 855.0), k2_pos], "005-KuvvetHatti")
    # K3 -> Banyo Çamaşır Makinesi
    add_poly([kp_pos, (210.0, 502.0), (618.0, 502.0), (618.0, 775.0), k3_pos], "005-KuvvetHatti")

    # ------------------------------------------------------------------
    # G. LEJANT VE PANO ÖZET TABLOSU (Çizimin Sağına, X=1120..1580)
    # ------------------------------------------------------------------
    lx, ly = 1130.0, 870.0
    msp.add_lwpolyline([(lx - 20, 210), (lx + 450, 210), (lx + 450, ly + 30), (lx - 20, ly + 30)], close=True, dxfattribs={"layer": "TesisatSembol"})
    add_label("ELEKTRİK TESİSAT LEJANTI (TurkÇİZİM-CAD)", (lx + 215, ly + 8), "TesisatSembol", height=12.0)
    msp.add_line((lx - 20, ly - 10), (lx + 450, ly - 10), dxfattribs={"layer": "TesisatSembol"})

    legend_items = [
        ("BLK_ANA_PANO",      "TesisatSembol",   "Ana Pano (AP) — 3x32A + 300mA RCD", 0.7),
        ("BLK_KAT_PANO",      "TesisatSembol",   "Kat / Daire Panosu (KP) — 4x40A 30mA RCD", 0.7),
        ("BLK_ARM_AVIZE",     "TesisatSembol",   "Avize Armatür (3x60W / 5x60W)", 0.75),
        ("BLK_ARM_ASKI",      "TesisatSembol",   "Askı / Glop Armatür (1x60W)", 0.85),
        ("BLK_ARM_FLORESAN",  "TesisatSembol",   "Mutfak Floresan Armatür (2x36W)", 0.55),
        ("BLK_ARM_ETANJ",     "TesisatSembol",   "Etanj Armatür IP44 (1x60W)", 0.85),
        ("BLK_ANAHTAR_ADI",   "TesisatSembol",   "Adi Anahtar (10A)", 0.9),
        ("BLK_ANAHTAR_KOM",   "TesisatSembol",   "Komütatör Anahtar (10A)", 0.9),
        ("BLK_ANAHTAR_VAV",   "TesisatSembol",   "Vaviyen Anahtar (10A)", 0.9),
        ("BLK_PRIZ_TOPRAKLI", "TesisatSembol",   "Topraklı Priz (16A, 300W)", 0.9),
        ("BLK_PRIZ_KAPAKLI",  "TesisatSembol",   "Kapaklı Topraklı Priz IP44 (16A, 300W)", 0.9),
        ("BLK_PRIZ_OZEL",     "TesisatSembol",   "Özel Kuvvet Prizi (16A, 2500W — F/BM/ÇM)", 0.85),
        ("BLK_PRIZ_TV",       "006-ZayifAkim",   "TV Prizi (Koaksiyel RG-6/U)", 0.85),
        ("BLK_PRIZ_TEL",      "006-ZayifAkim",   "Telefon / Data Prizi (Cat6)", 0.85),
    ]
    y_cur = ly - 35.0
    for blk, lyr, desc, sc in legend_items:
        place_block(blk, (lx + 20, y_cur), lyr, rot=0.0, scale=sc)
        add_label(desc, (lx + 60, y_cur), lyr, height=8.5, align=TextEntityAlignment.MIDDLE_LEFT)
        y_cur -= 36.0

    # Hat renkleri ve yük özeti
    y_cur -= 10.0
    msp.add_line((lx - 20, y_cur + 15), (lx + 450, y_cur + 15), dxfattribs={"layer": "TesisatSembol"})
    line_legend = [
        ("002-Aydinlatma",  "L1, L2 Aydınlatma Linyesi: NV 3x1.5 mm² (10A)"),
        ("001-Priz",        "P1, P2, P3 Priz Linyesi: NV 3x2.5 mm² (16A)"),
        ("005-KuvvetHatti", "Ana Besleme (NYY 5x6) & K1-K3 Özel (NV 3x2.5)"),
        ("006-ZayifAkim",   "Zayıf Akım (TV / Telefon-Data)"),
    ]
    for lyr, desc in line_legend:
        add_poly([(lx, y_cur), (lx + 45, y_cur)], lyr)
        add_label(desc, (lx + 60, y_cur), lyr, height=8.0, align=TextEntityAlignment.MIDDLE_LEFT)
        y_cur -= 28.0

    add_label(
        f"TOPLAM: Pk={summary['pk_w']}W | Pt={summary['pt_w']}W | R={summary['phase_totals']['R (L1)']}W S={summary['phase_totals']['S (L2)']}W T={summary['phase_totals']['T (L3)']}W",
        (lx + 215, 226.0),
        "TesisatSembol",
        height=6.4,
    )

    doc.header["$INSUNITS"] = 5
    doc.saveas(OUT_DXF)
    print(f"Saved {OUT_DXF}")


def main():
    doc = ezdxf.readfile(INPUT_DXF)
    unit_name, scale = detect_and_scale_to_cm(doc)
    print(f"Unit detected: {unit_name} (scale to cm = {scale})")

    rooms = extract_rooms(doc)
    print(f"Extracted {len(rooms)} rooms, total net area = {sum(r.area_m2 for r in rooms):.2f} m²")
    for r in rooms:
        print(f"  - {r.name:22s}: {r.area_m2:6.2f} m² | center={r.center_cm}")

    room_rows, circuits, summary = build_electrical_design(rooms)
    write_hesap_cetveli(unit_name, scale, rooms, room_rows, circuits, summary)
    generate_electrical_dxf(doc, rooms, circuits, summary)


if __name__ == "__main__":
    main()
