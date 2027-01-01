# Zemin Kat Elektrik İç Tesisat Projesi (TurkÇİZİM-CAD / EİTY)

Bu depo, zemin kat mimari çiziminin Python + `ezdxf` ile analiz edilmesiyle üretilen mimari/elektrik tesisat çıktılarını içerir.

## Yüksek Çözünürlüklü Önizleme (300 DPI — Beyaz Arka Plan)

### Tam Pafta (Plan + TurkÇİZİM-CAD Lejantı)
![Zemin Kat Elektrik İç Tesisat Projesi - Tam Pafta](./tesisat_projesi.png)

### Yakınlaştırılmış Plan Detayı (Odalar, Semboller ve Linyeler)
![Zemin Kat Elektrik Tesisat Planı - Detay Görünüm](./tesisat_projesi_plan_detay.png)

---

## Dosya Listesi

| Dosya | Açıklama |
|---|---|
| [`tesisat_projesi.dxf`](./tesisat_projesi.dxf) | 5 tesisat katmanlı (`TesisatSembol`, `001-Priz`, `002-Aydinlatma`, `005-KuvvetHatti`, `006-ZayifAkim`), blok sembollü ve şematik linyeli elektrik projesi (1:1 cm) |
| [`hesap_cetveli.md`](./hesap_cetveli.md) | Mimari oda poligon analizi, 50 lüks aydınlatma hesabı, anahtar/priz tablosu, pano yükleme cetveli, faz dengesi ve gerilim düşümü raporu |
| [`tesisat_projesi.png`](./tesisat_projesi.png) | 300 DPI tam pafta PNG önizlemesi |
| [`tesisat_projesi_plan_detay.png`](./tesisat_projesi_plan_detay.png) | 300 DPI yakınlaştırılmış plan detay PNG önizlemesi |
| [`zemin_kat_mimari.dxf`](./zemin_kat_mimari.dxf) | Kaynak vektörel PDF'ten 1:1 cm ölçeğinde çıkarılan mimari DXF |
| [`pdf_to_dxf.py`](./pdf_to_dxf.py) | Vektörel AutoCAD PDF → cm ölçekli DXF dönüştürme betiği |
| [`analyze_and_generate.py`](./analyze_and_generate.py) | `ezdxf` + `shapely` mimari analiz, elektrik hesabı ve tesisat DXF üretim betiği |
