# architect-tr-mcp

**Mimari proje çizen ve Türk yönetmeliklerine göre hesap yapan MCP sunucusu.**

Claude, Cursor ya da MCP destekleyen başka bir asistana bağlayınca asistan:

- **Proje çizer:** plan, kesit, merdiven, temel planı, döşeme kalıp planı, ahşap döşeme, karkas duvar, çatı makası.
  Çıktılar katmanlı **DXF** dosyalarıdır (AutoCAD, ArchiCAD, Rhino, LibreCAD) ve yanında SVG/PNG önizleme gelir.
- **Taşıyıcı sistemleri bilir:** tekil, sürekli, radye ve kazıklı temeller; kirişli plak, dişli, kaset ve kirişsiz
  döşemeler; kiriş, kolon, perde; masif, lamine, CLT ve karkas ahşap sistemler. **TS 500** ve **TBDY 2018**
  sınırlarıyla ön boyutlandırır.
- **İmar ve mekân kurallarını uygular:** emsal, TAKS, bahçe mesafeleri, merdiven, rampa, asgari oda ölçüleri, kat
  yükseklikleri (**Planlı Alanlar İmar Yönetmeliği**), güneş ve gölge, ölçek ve pafta.

Dil modelleri yönetmelik sayılarını sık sık uydurur ve çizim yapamaz. Bu sunucuda hesaplar ve çizimler kodla yapılıyor,
her sonuçta madde numarası yazıyor.

## Yeni: karmaşık formları gerçeğe dönüştürme

Bir arazi ve aklındaki yapının eskizini ver. Asistan eskizi yorumlar, araziye sığan **üç farklı konsept** sunar.
Sen birini seçersin; seçtiğin form **inşa edilebilir hale getirilir**: tekrar eden parçalara indirgenir, geometrisi
kontrol edilir, AutoCAD ve Revit'te açılacak dosyalar olarak teslim edilir.

İlk uzmanlık alanı **kabuklar**: Sydney Opera Binası'nın çözümü. Utzon'un serbest kabukları yıllarca inşa
edilemedi. 1961'de bulunan çözüm, bütün kabukları **aynı yarıçaplı tek bir kürenin parçalarından** türetmekti. Böylece
her kaburga aynı eğrilikte bir daire yayı oldu ve aynı kalıptan dökülen prefabrik segmentlerle kuruldu.
`kabuk_rasyonellestir` aracı bu yöntemi herhangi bir kabuk kurgusuna uygular.

| 1. Üç konsept (`kabuk_secenekleri`) |
|---|
| ![seçenekler](docs/ornekler/kabuk_secenekleri.png) |

| 2. Seçilen formun 3B modeli (tarayıcıda döndürülebilir) | 3. Pafta: çatı planı, görünüş, kaburga kalıbı |
|---|---|
| ![3B](docs/ornekler/sydney_3b.png) | ![pafta](docs/ornekler/sydney_pafta.png) |

Sydney örneğinde (4 kabuk, R = 75 m) sonuç: 192 kaburga, 2060 prefabrik segment, bunların 1870'i aynı 4.50 m'lik
standart parça; bütün segmentler tek eğrilikte bir kalıptan. Her noktanın küreden sapması 0.000 mm, kabuk yarıları
mahyada çatlaksız birleşiyor.

**Çıktılar:** `_3b.dxf` (AutoCAD: kabuk yüzeyleri MESH, kaburgalar 3B çizgi, kabuk başına katman) · `.ifc`
(IFC4, Revit/ArchiCAD: kabuklar `IfcRoof`, kaburgalar `IfcMember`) · `.html` (3B görüntüleyici) · `_pafta.dxf`
(2B pafta) · `_rapor.json` (üretilebilirlik raporu ve kontroller).

**Sıradaki form aileleri:** form bulma ile sadece basınç çalışan kabuklar (Gaudí, Isler) · hiperbolik paraboloidler
(Candela, düz kalıp tahtasıyla dökülen eğri yüzey) · konsollar (Şelale Evi: arka açıklık oranı, sehim, ard-germe) ·
serbest yüzey panelleme (düz cam/sac panele bölme, panel tipi sayımı).

> "Hatasız" burada geometrik olarak kapalı, ölçülü ve üretilebilir form demektir. Kaburga kesitleri, birleşimler ve
> kabuk stabilitesi mühendis hesabıyla belirlenir.

## Örnek paftalar

| Plan (1/50) | Kaset döşeme kalıp planı (1/100) |
|---|---|
| ![plan](docs/ornekler/plan.png) | ![kaset](docs/ornekler/kaset.png) |
| **Bina kesiti** | **Merdiven planı ve kesiti** |
| ![kesit](docs/ornekler/kesit.png) | ![merdiven](docs/ornekler/merdiven.png) |
| **Tekil temel + bağ kirişleri** | **Kazıklı radye** |
| ![temel](docs/ornekler/temel_tekil.png) | ![kazik](docs/ornekler/temel_kazikli.png) |
| **Kirişsiz kaset (kolon başlıklı)** | **Dişli döşeme** |
| ![kaset2](docs/ornekler/kaset_kirissiz.png) | ![disli](docs/ornekler/disli.png) |
| **Ahşap karkas duvar** | **Ahşap çatı makası (W)** |
| ![karkas](docs/ornekler/karkas_duvar.png) | ![makas](docs/ornekler/cati_makasi.png) |

Örnek planda sunucu banyonun net dar kenarını 1.40 m buldu ve yönetmelikteki 1.50 m sınırının altında olduğunu
uyardı (Md. 29).

## Nasıl konuşulur

```
Sen:    Samsun'da 820 m² parsel, emsal 1.50, TAKS 0.35. Bodrumlu 5 katlı konut, aks aralıkları 5-5-4 m.
        Kat planını, A-A kesitini, temel planını ve kaset döşeme kalıp planını çiz.

Claude: [emsal_hesapla] [bahce_mesafeleri] [temel_sec → radye] [kolon_on_boyut → 40/40]
        [doseme_on_boyut] [plan_ciz] [kesit_ciz] [temel_ciz] [doseme_ciz]
        Taban alanın en fazla 287 m², emsale esas alan 1230 m²... Radye kalınlığı ön boyutta 0.70 m...
        Dosyalar: architect-cizimler/kat_plani.dxf, a-a_kesiti.dxf, temel_radye.dxf, doseme_kaset.dxf
```

`proje_ciz` hazır istemi bu akışı baştan sona yürütür.

## Araçlar (31)

**Çizim** (DXF + SVG + PNG, önizleme asistana görüntü olarak da döner)

| Araç | Çizer |
|---|---|
| `plan_ciz` | Odaları aks dikdörtgeni olarak alır; duvarları (poşe), kapı açılışlarını, pencereleri, aksları, zincir ölçüleri, oda adı ve net alanı, kuzey okunu, anteti çizer; oda ölçülerini yönetmelikle kontrol eder |
| `kesit_ciz` | Temel, bodrum perdesi, döşemeler, kirişler, kolonlar, düz/eğik çatı, kotlar, kat yükseklikleri |
| `merdiven_ciz` | U ya da tek kollu merdiven: plan (basamak no, çıkış oku, sahanlık) ve kesit (plak, küpeşte, kotlar) |
| `temel_ciz` | Tekil + bağ kirişi, sürekli (ters T), radye, kazıklı; tipik temel kesiti 1/25 |
| `doseme_ciz` | Kirişli plak, dişli (dağıtma nervürlü), kaset (kirişli ya da kirişsiz, kolon başlıklı), kirişsiz; nervür detayı 1/20, kalıp adedi |
| `ahsap_doseme_ciz` | Ahşap kirişleme planı + katmanlı döşeme kesiti 1/10 |
| `karkas_duvar_ciz` | Platform karkas duvar: başlıklar, dikmeler, lentolar, kuşaklar |
| `cati_makasi_ciz` | Babalı (≤ 8 m) ya da W/Fink makas |

**Karmaşık form**

| Araç | Ne yapar |
|---|---|
| `kabuk_secenekleri` | Arazi ölçüsü ve hedef yükseklikten üç kabuk kurgusu üretir (kademeli dizi, karşılıklı gruplar, ikiz salon), araziye sığdırır, yan yana 3B önizleme döndürür |
| `kabuk_rasyonellestir` | Seçilen kabukları ortak küreden türetir; kaburgalar, prefabrik segmentler, kaplama alanı, geometri kontrolleri; 3B DXF, IFC, HTML ve pafta üretir. `onayar="sydney"` hazır örnek |

**Taşıyıcı sistem** (TS 500, TBDY 2018 sınırları + pratik oranlar)

| Araç | Ne yapar |
|---|---|
| `tasiyici_sistem_oner` | Açıklığa uygun döşeme/çatı sistemlerini (betonarme, çelik, ahşap) ekonomik açıklık ve yükseklik oranlarıyla listeler |
| `doseme_on_boyut` | Kirişli plak, dişli, kaset ve kirişsiz döşeme kalınlığı; nervür aralığı, genişliği, üst plak ve dağıtma nervürü kontrolü |
| `kiris_on_boyut` | Kiriş kesiti; genişlik ≥ 25 cm, yükseklik ≥ 30 cm ve ≥ 3 × döşeme, h ≤ 3.5 b kontrolü |
| `kolon_on_boyut` | Etki alanı ve kat sayısından eksenel yük; en küçük boyut 30 cm ve Ndm ≤ 0.40·Ac·fck ile kolon kesiti |
| `perde_on_boyut` | Perde kalınlığı (≥ kat yüksekliği/16 ve ≥ 25 cm) |
| `temel_sec` | Zemin, kat sayısı, bodrum ve yeraltı suyuna göre tekil / sürekli / radye / kazıklı önerisi |
| `temel_on_boyut` | Temel taban ölçüleri, yükseklik, bağ kirişi, radye kalınlığı, kazık aralığı ve adedi |
| `ahsap_on_boyut` | Ahşap kiriş, CLT döşeme, karkas dikme ve çatı makası için pratik kesitler |

**İmar ve mekân** (Planlı Alanlar İmar Yönetmeliği)

| Araç | Ne yapar |
|---|---|
| `emsal_hesapla` | Parsel alanı + KAKS + TAKS → en fazla taban alanı, toplam alan, emsal harici sınır; tasarımını kontrol eder |
| `bahce_mesafeleri` | Kat sayısına göre ön, yan, arka bahçe mesafeleri |
| `merdiven_tasarla` | Kat yüksekliğinden rıht sayısı, rıht/basamak ölçüsü, eğim, kol uzunlukları; genişlik kontrolü |
| `rampa_tasarla` | Kot farkına göre en fazla engelli rampası eğimi ve gereken yatay uzunluk |
| `piyes_kontrol` | Oda listesini asgari alan ve dar kenar ölçüleriyle karşılaştırır |
| `kat_yuksekligi_kontrol` | Konut, ticaret, karma bölgede kat yüksekliği ve iç yükseklik kontrolü |
| `ihtiyac_programi` | Mekân listesi → net alan, grup yüzdeleri, sirkülasyon ve duvar payıyla brüt alan; hedef alana sığıyor mu |

**Güneş, ölçek, maket**

| Araç | Ne yapar |
|---|---|
| `gunes_konumu` | Bir yer ve saatte güneşin yükseklik açısı, yönü, gölge boyu ve yönü |
| `gun_boyu_golge` | Bir gün boyunca saat saat gölge tablosu, gün doğumu ve batımı |
| `kritik_gunler_golge` | 21 Haziran, 21 Aralık ve ekinokslarda öğle açısı ve gölgeler (gölge etüdü için) |
| `olcek_cevir` | Gerçek ölçü ↔ çizim/maket ölçüsü |
| `pafta_sec` | Plan verilen ölçekte A4–A0'dan hangisine sığar, her kağıda sığan en büyük ölçek ne |
| `maket_malzeme` | Duvar, döşeme, kolon kalınlıklarının maketteki karşılığı ve en yakın plaka kalınlığı |

Bir **kaynak** `architect://tasiyici-sistemler` (temel, döşeme ve ahşap sistemler için başvuru notu), bir **kaynak**
`architect://yonetmelik-ozeti` (sık kullanılan imar sayılarının madde numaralı özeti) ve iki **hazır istem** var:
`proje_ciz` (ihtiyaç programından paftalara kadar proje üretir) ve `proje_kontrol` (projeyi baştan sona kontrol eder).

## Kurulum

Python 3.10+ ve [uv](https://docs.astral.sh/uv/) yeterli. PNG önizleme için `onizleme` eki (cairosvg) önerilir.

### Claude Desktop

`claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "architect": {
      "command": "uvx",
      "args": ["--from", "architect-tr-mcp[onizleme] @ git+https://github.com/ErenBedir/architect-tr-mcp", "architect-tr-mcp"],
      "env": { "ARCHITECT_TR_CIKTI": "C:/Users/SEN/Desktop/architect-cizimler" }
    }
  }
}
```

`ARCHITECT_TR_CIKTI` çizimlerin kaydedileceği klasördür.

### Claude Code

```bash
claude mcp add architect -- uvx --from "architect-tr-mcp[onizleme] @ git+https://github.com/ErenBedir/architect-tr-mcp" architect-tr-mcp
```

### Geliştirme

```bash
git clone https://github.com/ErenBedir/architect-tr-mcp
cd architect-tr-mcp
pip install -e ".[test]"
pytest            # 51 test
```

## DXF katmanları

`AKS`, `DUVAR`, `BETONARME`, `KOLON`, `KIRIS`, `DOSEME`, `NERVUR`, `TEMEL`, `KAZIK`, `GROBETON`, `ZEMIN`, `AHSAP`,
`KAPI`, `PENCERE`, `MERDIVEN`, `OLCU`, `YAZI`, `KOT`, `ANTET`. Birim metre; kesilen elemanlar taralıdır.

## Kaynaklar ve sınırlar

- İmar: Planlı Alanlar İmar Yönetmeliği (RG 03.07.2017/30113, 1 Temmuz 2026 itibarıyla). Sayılar
  [`yonetmelik.py`](src/architect_tr/yonetmelik.py) dosyasında madde numaralarıyla duruyor.
- Taşıyıcı: TS 500 (2000) ve TBDY 2018 alt/üst sınırları, [`tasiyici.py`](src/architect_tr/tasiyici.py). Her sonuç
  "yönetmelik" ve "pratik" değerleri ayrı gösterir.
- Ahşap: Ahşap Binaların Tasarım, Hesap ve Yapım Esaslarına Dair Yönetmelik ile TS EN 1995 esastır. Buradaki ahşap
  oranları pratik başlangıç değerleridir.
- **Bu bir ön tasarım aracıdır.** Statik hesap yapmaz. Kesin kesitler inşaat mühendisinin hesabıyla, temel türü zemin
  etüdüyle belirlenir. Plan notları ve yerel imar yönetmelikleri önceliklidir.
- Henüz yok: yangın ve otopark yönetmelikleri, çelik birleşim detayları; kabuk dışındaki karmaşık form aileleri.

## Katkı

Issue ve pull request'e açık. Özellikle aranan katkılar: IFC/3B çıktı, yangın kaçış hesabı, otopark yönetmeliği,
çelik sistemler, büyükşehir imar farkları. Yeni bir yönetmelik sayısı eklerken kaynağını ve maddesini yaz, test ekle.

## Lisans

MIT
