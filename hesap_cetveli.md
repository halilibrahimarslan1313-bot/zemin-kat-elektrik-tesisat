# Zemin Kat Elektrik İç Tesisat Hesap Cetveli ve Mimari Analiz Raporu

> **Standartlar:** Elektrik İç Tesisleri Yönetmeliği (EİTY), TS HD 60364, EMO Proje Hazırlama Esasları ve TurkÇİZİM-CAD Katman/Sembol Standartları  
> **Kaynak Çizim:** `2414714202-Model-c0g019.pdf` (AutoCAD 2026 vektörel 1/50 Zemin Kat Planı → 1:1 cm ölçekli `zemin_kat_mimari.dxf`)  
> **Üretilen Tesisat Çizimi:** `tesisat_projesi.dxf`

---

## 1. Mimari Analiz ve Birim Doğrulaması

- **Tespit Edilen Çizim Birimi:** `Santimetre (cm)` (`$INSUNITS = 5`, santimetre) — uygulanan ölçek katsayısı: `1.00`
- **Bina Dış Oturumu (Brüt):** `1000 cm × 900 cm = 90.00 m²` (Aks aralıkları: X = `150 + 300 + 180 + 350 = 980 cm`, Y = `380 + 170 + 330 = 880 cm`)
- **Toplam Net Oda Alanı (9 Kapalı Poligon):** **72.42 m²** (Duvar ve baca payı: `17.58 m²`, net/brüt oranı `%80.5`)

### 1.1. Tespit Edilen Odalar ve Kapalı Poligon Alanları

| # | Oda Adı (DXF TEXT) | Döşeme | İç Ölçüler (cm) | Poligon Alanı (m²) | Çizim Etiketi | Merkez (X, Y cm) | Analiz Notu |
|---:|---|---|---:|---:|---:|---|---|
| 1 | **ANTRE (Ana Koridor)** | Fayans | 940 × 150 | **14.10** | 14.10 m2 | `(500, 475)` | Birebir uyumlu |
| 2 | **OTURMA ODASI** | Ahşap | 420 × 350 | **14.70** | 10.78 m2 | `(240, 205)` | Çizim etiketinde '10.78 m2' kopya hatası var; gerçek poligon (420×350 cm) 14.70 m². |
| 3 | **MİSAFİR ODASI** | Ahşap | 500 × 350 | **17.50** | 10.78 m2 | `(720, 205)` | Çizim etiketinde '10.78 m2' kopya hatası var; gerçek poligon (500×350 cm) 17.50 m². |
| 4 | **MUTFAK** | Fayans | 280 × 300 | **8.40** | 8.40 m2 | `(310, 720)` | Tezgah/ocak hariç net boş döşeme 6.28 m², tam oda alanı 8.40 m² |
| 5 | **YATAK ODASI** | Ahşap | 320 × 300 | **9.60** | 9.60 m2 | `(810, 720)` | Birebir uyumlu |
| 6 | **BANYO** | Fayans | 160 × 180 | **2.88** | 2.88 m2 | `(550, 780)` | Birebir uyumlu |
| 7 | **ANTRE (Gece Holü)** | Fayans | 160 × 110 | **1.76** | 1.76 m2 | `(550, 625)` | Birebir uyumlu |
| 8 | **LAV. (Lavabo)** | Fayans | 120 × 170 | **2.04** | 2.04m2 | `(90, 655)` | Birebir uyumlu |
| 9 | **WC** | Fayans | 120 × 120 | **1.44** | 144m2 | `(90, 810)` | Mimari çizimde '144m2' yazılmış; kapalı poligon (120×120 cm) ile 1.44 m² doğrulandı. |
| — | **TOPLAM (9 Mahal)** | — | `1000 × 900` brüt | **72.42** | *(Hatalı etiketler düzeltildi)* | — | Net alan hesabı poligon geometrisine dayanır |

> **Kritik Mimari Tespit:** Orijinal mimari çizimde **WC** etiketi `144m2` (ondalık nokta düşmüş), **Oturma Odası** (`420×350 cm = 14.70 m²`) ve **Misafir Odası** (`500×350 cm = 17.50 m²`) alan etiketleri ise `10.78 m2` olarak hatalı kopyalanmıştır. Tüm elektrik aydınlatma ve priz hesaplarında kapalı duvar poligonlarından ölçülen **gerçek m² alanları** esas alınmıştır.

---

## 2. Oda Bazlı Aydınlatma (50 Lüks Temelinde), Anahtar ve Priz Tablosu

### 2.1. Hesap Kabulleri
- **Temel Aydınlık Düzeyi:** $E = 50\text{ lx}$ (konut genel hacimleri). Gerekli ışık akısı $\Phi_{\text{ger}} = \frac{E \cdot A}{u \cdot d}$ formülüyle (faydalanma katsayısı $u = 0.50$, bakım faktörü $d = 0.80 \Rightarrow u \cdot d = 0.40$, yani $\Phi_{\text{ger}} = 125 \cdot A\text{ lm}$) hesaplanmıştır.
- **Proje Tasarım Armatür Güçleri:** EİTY / TurkÇİZİM-CAD güvenlik katsayılı klasik proje güç kademeleri kullanılmıştır (Askı/Etanj `60 W`, Mutfak Floresan `2×36 W = 72 W`, 3'lü Avize `180 W`, 5'li Avize `300 W`). *Not: LED eşdeğeri kullanıldığında gerçek tüketim ~%80 daha düşük olup kesit/sigorta hesabı yönetmelik gereği emniyetli proje güçleriyle yapılmıştır.*
- **Priz ve Özel Cihaz Güçleri:** Genel topraklı prizler `300 W/adet`, fırın/bulaşık/çamaşır makinesi `2500 W/adet` bağımsız özel linye kabul edilmiştir.
- **Islak Hacim Güvenliği:** WC, Banyo ve Lavabo aydınlatmaları `IP44` etanj armatür seçilmiş; anahtarları kapı dışına, banyo/lavabo prizleri kapaklı `IP44` tipte ve duş hacminden güvenli mesafeye (Bölge 3) yerleştirilmiştir.

| Mahal | Alan (m²) | Gerekli Akı (50 lx, lm) | Armatür Tipi ve Gücü | Aydınlatma (W) | Anahtar Tipi | Ayd. Linyesi | Genel Priz (Adet / W) | Priz Linyesi | Özel Cihaz Linyesi (2500 W) | Zayıf Akım |
|---|---:|---:|---|---:|---|---|---:|---|---|---|
| **ANTRE (Ana Koridor)** | 14.10 | 1762 | 2 × 60 W Askı (Glop) | 120 | Vaviyen (2 nokta) | `L1` | 2 adet / 600 W | `P1` | - | TEL/Data (Modem) |
| **OTURMA ODASI** | 14.70 | 1838 | 1 × 3×60 W Avize | 180 | Komütatör | `L1` | 4 adet / 1200 W | `P1` | - | TV, TEL/Data |
| **MİSAFİR ODASI** | 17.50 | 2188 | 1 × 5×60 W Avize | 300 | Komütatör | `L1` | 4 adet / 1200 W | `P2` | - | TV, TEL/Data |
| **MUTFAK** | 8.40 | 1050 | 1 × 2×36 W Floresan | 72 | Adi | `L2` | 3 adet / 900 W | `P3` | Fırın / Ocak (2500W), Bulaşık Makinesi (2500W) | - |
| **YATAK ODASI** | 9.60 | 1200 | 1 × 3×60 W Avize | 180 | Komütatör | `L2` | 3 adet / 900 W | `P2` | - | TV |
| **BANYO** | 2.88 | 360 | 1 × 60 W Etanj IP44 | 60 | Adi (kapı dışı) | `L2` | 1 adet / 300 W | `P3` | Çamaşır Makinesi (IP44) (2500W) | - |
| **ANTRE (Gece Holü)** | 1.76 | 220 | 1 × 60 W Askı (Glop) | 60 | Adi | `L2` | 1 adet / 300 W | `P3` | - | - |
| **LAV. (Lavabo)** | 2.04 | 255 | 1 × 60 W Etanj IP44 | 60 | Adi (kapı dışı) | `L2` | 1 adet / 300 W | `P3` | - | - |
| **WC** | 1.44 | 180 | 1 × 60 W Etanj IP44 | 60 | Adi (kapı dışı) | `L2` | 0 / 0 W | `-` | - | - |
| **BİNA GİRİŞİ (Dış Kapı Üstü)** | 0.00 | 150 | 1 × 60 W Etanj Aplik IP44 | 60 | Adi (giriş içi) | `L1` | 0 / 0 W | `-` | - | - |
| **TOPLAM** | **72.42** | **9203** | **11 adet armatür** | **1152 W** | Adi + Komütatör + Vaviyen | `L1, L2` | **19 adet / 5700 W** | `P1, P2, P3` | **3 özel linye / 7500 W** | **3 TV + 3 TEL/Data** |

---

## 3. Pano Yükleme Cetveli, Faz/Linye Dağılımı, Sigorta ve Kablo Kesitleri

### 3.1. Daire / Kat Panosu (KP) Yükleme Cetveli

| Linye No | DXF Katmanı | Devre Tipi | Faz | Bağlı Mahaller | Sorti | Kurulu Güç $P_k$ (W) | $\cos\varphi$ | Akım $I$ (A) | Sigorta | Kablo Kesiti | Boru | Ort. Hat Boyu (m) | Gerilim Düşümü $\%e$ |
|---|---|---|---|---|---:|---:|---:|---:|---|---|---|---:|---:|
| **L1** | `002-Aydinlatma` | Aydınlatma | **R (L1)** | Oturma Od., Misafir Od., Ana Antre (2), Bina Girişi | 5 | 660 | 1.00 | 2.87 | 1×10 A (B10) | `NV (H07V-U) 3×1.5 mm²` | Ø18 mm PVC | 16.0 | %0.47 |
| **L2** | `002-Aydinlatma` | Aydınlatma | **S (L2)** | Yatak Od., Mutfak, Banyo, Gece Antre, Lavabo, WC | 6 | 492 | 0.98 | 2.18 | 1×10 A (B10) | `NV (H07V-U) 3×1.5 mm²` | Ø18 mm PVC | 18.0 | %0.40 |
| **P1** | `001-Priz` | Genel Priz | **R (L1)** | Oturma Odası (4), Ana Antre (2) | 6 | 1800 | 0.95 | 8.24 | 1×16 A (B16) | `NV (H07V-U) 3×2.5 mm²` | Ø18 mm PVC | 15.0 | %0.73 |
| **P2** | `001-Priz` | Genel Priz | **T (L3)** | Misafir Odası (4), Yatak Odası (3) | 7 | 2100 | 0.95 | 9.61 | 1×16 A (B16) | `NV (H07V-U) 3×2.5 mm²` | Ø18 mm PVC | 20.0 | %1.13 |
| **P3** | `001-Priz` | Genel Priz | **S (L2)** | Mutfak Genel (3), Banyo (1), Lavabo (1), Gece Antre (1) | 6 | 1800 | 0.95 | 8.24 | 1×16 A (B16) | `NV (H07V-U) 3×2.5 mm²` | Ø18 mm PVC | 16.0 | %0.78 |
| **K1** | `005-KuvvetHatti` | Özel Kuvvet | **R (L1)** | Mutfak — Elektrikli Fırın / Ocak | 1 | 2500 | 1.00 | 10.87 | 1×16 A (B16) | `NV (H07V-U) 3×2.5 mm²` | Ø18 mm PVC | 11.0 | %0.74 |
| **K2** | `005-KuvvetHatti` | Özel Kuvvet | **S (L2)** | Mutfak — Bulaşık Makinesi | 1 | 2500 | 0.95 | 11.44 | 1×16 A (B16) | `NV (H07V-U) 3×2.5 mm²` | Ø18 mm PVC | 10.5 | %0.71 |
| **K3** | `005-KuvvetHatti` | Özel Kuvvet | **T (L3)** | Banyo — Çamaşır Makinesi (IP44) | 1 | 2500 | 0.95 | 11.44 | 1×16 A (B16) | `NV (H07V-U) 3×2.5 mm²` | Ø18 mm PVC | 13.5 | %0.91 |
| **TOPLAM** | — | **8 Linye** | **3~ (R-S-T)** | **Tüm Zemin Kat** | **33** | **14352 W** | — | — | **Ana: 3×32 A + 4×40 A 30 mA RCD** | **Besleme: NYY 5×6 mm²** | **Ø32 mm** | **10.0** | **Besleme: %0.14** |

### 3.2. Faz Dağılımı ve Denge Kontrolü (Trifaze 3~ 400/230 V)

| Faz | Bağlı Linyeler | Toplam Kurulu Güç (W) | Yük Payı (%) |
|---|---|---:|---:|
| **R (L1)** | L1 (660 W) + P1 (1800 W) + K1 Fırın (2500 W) | **4960 W** | %34.6 |
| **S (L2)** | L2 (492 W) + P3 (1800 W) + K2 Bulaşık Mak. (2500 W) | **4792 W** | %33.4 |
| **T (L3)** | P2 (2100 W) + K3 Çamaşır Mak. (2500 W) | **4600 W** | %32.1 |
| **TOPLAM** | **8 Linye** | **14352 W** | **%100.0** |

- **Faz Dengesizliği:** En yüklü (`4960 W`) ve en hafif (`4600 W`) faz arasındaki fark **%7.53** olup EİTY/EMO <%10 faz dengesi şartını fazlasıyla sağlamaktadır.

### 3.3. Talep Gücü, Ana Besleme Kablosu (NYY) ve Gerilim Düşümü Doğrulaması

1. **Toplam Kurulu Güç ($P_k$):** `14352 W` (`14.352 kW`)
2. **EİTY Madde 57 Konut Talep Gücü ($P_t$):**
   - İlk `8,000 W` için eşzamanlılık `%60`: `8,000 × 0.60 = 4,800.0 W`
   - `8,000 W` üzeri `6352 W` için eşzamanlılık `%40`: `6352 × 0.40 = 2540.8 W`
   - **Toplam Talep Gücü:** **$P_t = 7340.8\text{ W} \approx 7.34\text{ kW}$** (Eşdeğer talep katsayısı $k = 0.511$)
3. **Ana Besleme Seçimi (Ana Pano `AP` → Kat Panosu `KP`, $L \approx 10\text{ m}$):**
   - **Önerilen (Trifaze 3~ 400/230 V):** Talep akımı $I_b = \frac{7340.8}{\sqrt{3} \times 400 \times 0.95} = 11.15\text{ A}$ → **Ana Sigorta: `3×32 A (C32)`**, **Kaçak Akım Koruma:** Kat panosunda **`4×40 A / 30 mA` (Hayat Koruma)**, Ana panoda **`4×40 A / 300 mA` (Yangın Koruma)**, **Besleme Kablosu: `NYY (YVV) 5×6 mm²`**.
   - **Alternatif (Monofaze 1~ 230 V Abonelik):** Talep akımı $I_b = \frac{7340.8}{230 \times 0.95} = 33.60\text{ A}$ → **Ana Sigorta: `1×40 A (C40)`**, **RCD: `2×40 A / 30 mA`**, **Besleme Kablosu: `NYY (YVV) 3×10 mm²`** (gerilim düşümü `%0.50`).
4. **Toplam Gerilim Düşümü Kontrolü (EİTY Sınırı $\le \%1.5$):**
   - Ana besleme (`NYY 5×6 mm²`, 10 m): **%0.137**
   - En kritik linye (`P2 — Misafir Odası (4), Yatak Odası (3)`, `NV (H07V-U) 3×2.5 mm²`, 20.0 m): **%1.134**
   - **Toplam Gerilim Düşümü:** **%1.27 ≤ %1.50 → UYGUN**
5. **Topraklama:** Temel topraklaması / eşpotansiyel bara üzerinden `PE` iletkeni kesintisiz olarak tüm priz ve armatür gövdelerine taşınacaktır ($R_a \le 2\,\Omega$ hedeflenir).

---

## 4. DXF Katman ve Sembol Özeti (`tesisat_projesi.dxf`)

| Katman Adı | Renk (ACI) | İçerik |
|---|---|---|
| `TesisatSembol` | Kırmızı (`1`) | Ana Pano (`AP`), Kat Panosu (`KP`), oda merkezi armatür blokları ve güç etiketleri, adi/komütatör/vaviyen anahtar blokları, duvar içi topraklı/kapaklı/özel priz blokları |
| `001-Priz` | Mavi (`5`) | Kat panosundan odalardaki prizlere giden şematik `P1`, `P2`, `P3` linye polilineleri |
| `002-Aydinlatma` | Yeşil (`3`) | Kat panosundan anahtarlara ve oda merkezi armatürlerine giden `L1`, `L2` linye polilineleri |
| `005-KuvvetHatti` | Eflatun (`6`) | `AP → KP` ana besleme hattı (`NYY 5×6 mm²`) ve `K1` (Fırın), `K2` (Bulaşık Mak.), `K3` (Çamaşır Mak.) özel linyeleri |
| `006-ZayifAkim` | Camgöbeği (`4`) | Zayıf akım dağıtım kutusu (`ZAK`), TV (3 adet) ve Telefon/Data (3 adet) prizleri ile şematik bağlantıları |
