"""Taşıyıcı sistemler bilgi notu (MCP kaynağı olarak sunulur)."""

TASIYICI_SISTEMLER = """# Taşıyıcı sistemler: mimar için başvuru notu

> Ön tasarım içindir. Kesin boyutlar inşaat mühendisinin TS 500, TBDY 2018 ve ilgili yönetmeliklere göre
> yaptığı hesapla belirlenir. "Yönetmelik" etiketli değerler alt/üst sınırdır; "pratik" değerler başlangıç oranıdır.

## 1. Temeller

| Tür | Ne zaman | Yönetmelik sınırları | Pratik |
|---|---|---|---|
| Tekil (münferit) | İyi zemin, az kat, dengeli yükler | h ≥ 250 mm ve ≥ konsol/4 (TS 500 10.3); iki yönde bağ kirişi, en az 300×300 mm (TBDY 16.8.5); ZA zeminde bağ kirişi zorunlu değil | h ≈ konsolun yarısı; bağ kirişi 30/50 |
| Sürekli (mütemadi, ters T) | Orta zemin, kolonlar yakın, farklı oturma riski | Kiriş yüksekliği (plak dahil) ≥ serbest açıklık/10; plak ≥ 200 mm (TS 500 10.4) | Taban genişliği = hat yükü / zemin emniyeti |
| Radye (kirişsiz ya da kirişli) | Zayıf zemin, bodrum, yüksek yeraltı suyu | Kirişsiz plak ≥ 300 mm (TS 500 10.4.2); zımbalama donatısı gerektirmeyecek kalınlık (TBDY) | Kat başına ~10 cm + 10 cm; 50-100 cm yaygın |
| Kazıklı / kazıklı radye | Çok zayıf üst tabaka, yüksek yapı, sıvılaşma | Zemin etüdü ve TBDY bölüm 16 | Kazık aralığı 2.5-3 D; Ø65-Ø100 yaygın |

Ortak: zemine bakan yüzde paspayı ≥ 50 mm (TS 500 10.1), altta 10 cm grobeton, radyede su yalıtımı + koruma betonu.

## 2. Betonarme döşemeler

| Sistem | Ekonomik açıklık | Kural |
|---|---|---|
| Kirişli plak, tek doğrultu (uzun/kısa > 2) | 3-5 m | h ≥ ln/25 basit, ln/30 sürekli, ln/12 konsol; h ≥ 80 mm (TS 500) |
| Kirişli plak, iki doğrultu | 4-7 m | h ≥ lsn/(15+20/m)·(1−αs/4), h ≥ 80 mm (TS 500) |
| Dişli (tek yönlü nervürlü, asmolen) | 5-10 m | Nervürler arası net ≤ 70 cm; nervür ≥ 10 cm; plak ≥ 50 mm ve ≥ net/10 (deprem bölgesinde uygulamada 70 mm); nervür yüksekliği ≥ ln/20 basit, ln/25 sürekli, ln/10 konsol; 4-7 m açıklıkta 1, 7 m üstünde en az 2 dağıtma nervürü |
| Kaset (iki yönlü nervürlü, ızgara) | 8-15 m | Dişli döşeme nervür kuralları; modül genellikle 60-90 cm kalıp; toplam yükseklik pratikte L/20-L/25 |
| Kirişsiz plak (flat slab) | 5-8 m | h ≥ ln/30 ve ≥ 180 mm; zımbalama donatısı gerektirmeyecek kalınlık (TBDY 7.11.2) |
| Kirişsiz kaset (waffle) | 8-12 m | Kolon çevresinde dolu (başlık) bölge bırakılır |

Kiriş (TBDY 7.4.1): b ≥ 250 mm; h ≥ 300 mm ve ≥ 3 × döşeme kalınlığı; h ≤ 3.5 b; h ≤ serbest açıklık/4. Pratik h ≈ L/10-L/12.
Kolon (TBDY 7.3.1): en küçük boyut 300 mm (dairesel Ø350), Ndm ≤ 0.40·Ac·fck.
Perde (TBDY 7.6.1): kalınlık ≥ kat yüksekliği/16 ve ≥ 250 mm; uzun kenar ≥ 6 × kalınlık.

## 3. Ahşap sistemler

Türkiye'de esas: "Ahşap Binaların Tasarım, Hesap ve Yapım Esaslarına Dair Yönetmelik" ve TS EN 1995 (Eurocode 5).

| Sistem | Nerede | Pratik oranlar |
|---|---|---|
| Platform (hafif) karkas | 1-4 katlı konut | Dikme 5×10 / 5×15 cm, aks 40 ya da 60 cm (levha modülü 120 cm); alt tek, üst çift başlık; boşlukta lento + taşıyıcı dikme; OSB perdeleme |
| Masif ahşap döşeme kirişi | 3-5 m | h ≈ L/18, aralık 40-60 cm, 3 m üstü açıklıkta ara kuşak |
| Lamine (glulam) kiriş/çerçeve | 8-30 m | h ≈ L/17 |
| CLT panel | Çok katlı ahşap, döşeme 4-7 m | h ≈ L/30, panel eni 1.2-3.0 m |
| Ahşap çatı makası | 6-20 m | ≤8 m babalı, 8-14 m W (Fink), daha büyükte kafes/kemer |
| Geleneksel: hımış, bağdadi, yığma ahşap | Restorasyon | Hatıllar yaklaşık 1 m aralıkla |

## 4. Sistem seçimi için kısa yol

- Konut, 4-6 m aks: kirişli plak ya da dişli + tekil/sürekli temel.
- Açık plan, 8-12 m: kaset ya da kirişsiz (kaset), kolon başlıklı.
- Spor salonu, sergi, 20 m+: çelik kafes, lamine ahşap kemer/çerçeve, uzay kafes.
- Zayıf zemin ya da bodrum: radye; çok zayıfsa kazıklı radye.
"""
