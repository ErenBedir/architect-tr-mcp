"""architect-tr-mcp: Türk yönetmeliklerine göre çizen ve hesaplayan mimarlık MCP sunucusu."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field

try:  # mcp >= 2
    from mcp.server.mcpserver import Image, MCPServer as _Sunucu
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP as _Sunucu, Image

import json
import os

from . import gunes, imar, mekan, merdiven, olcek, tasiyici
from . import yonetmelik as Y
from .cizim import cikti_klasoru, dosya_adi
from .cizimler import ahsap as c_ahsap, doseme as c_doseme, plan as c_plan, yapi as c_yapi

TALIMAT = """Bu sunucu mimari proje çizer ve Türk mevzuatına göre hesap yapar.

ÇİZİM (DXF + SVG + PNG önizleme): plan_ciz, kesit_ciz, merdiven_ciz, temel_ciz
(tekil/sürekli/radye/kazıklı), doseme_ciz (kirişli plak/dişli/kaset/kirişsiz),
ahsap_doseme_ciz, karkas_duvar_ciz, cati_makasi_ciz. DXF dosyaları metre
biriminde, katmanlıdır; AutoCAD, ArchiCAD, Rhino, LibreCAD'de açılır.

TAŞIYICI SİSTEM: tasiyici_sistem_oner, doseme_on_boyut, kiris_on_boyut,
kolon_on_boyut, perde_on_boyut, temel_sec, temel_on_boyut, ahsap_on_boyut
(TS 500, TBDY 2018 sınırları + pratik oranlar).

KARMAŞIK FORM (eskizden gerçeğe): kabuk_secenekleri → kullanıcı seçer → kabuk_rasyonellestir.
Kullanıcı arazi ve eskiz verirse önce eskizi yorumla, kabuk_secenekleri ile 3 seçenek sun, seçimi bekle,
sonra seçileni (isteğine göre değiştirerek) kabuk_rasyonellestir ile 3B DXF + IFC + pafta olarak üret.

İMAR VE MEKÂN: emsal, bahçe mesafesi, merdiven, rampa, piyes, kat yüksekliği,
ihtiyaç programı (Planlı Alanlar İmar Yönetmeliği). GÜNEŞ, ÖLÇEK, PAFTA.

Plan çizerken odaları aks (duvar ekseni) dikdörtgenleri olarak, birbirine değecek
şekilde ver; ortak kenarlar iç duvar olur. Önce ihtiyaç programı ve ön boyutla
ölçüleri belirle, sonra çiz. Çizim sonrası gelen önizlemeye bakıp çakışma ya da
eksik varsa düzeltip yeniden çiz. Sonuçlarda madde numaralarını ve 'ön tasarımdır,
statik hesap değildir; plan notları ve yerel yönetmelik önceliklidir' uyarısını koru.
Ölçüler metredir; merdiven ve rampa girdileri santimetredir."""

mcp = _Sunucu("architect-tr-mcp", instructions=TALIMAT)


def _cizim_sonucu(c, ozet: dict, ad: str, klasor: str | None):
    yol = klasor or cikti_klasoru()
    dosyalar = c.kaydet(yol, dosya_adi(ad))
    ozet = {"dosyalar": dosyalar, **ozet,
            "not": "DXF metre birimindedir. Ön tasarım çizimidir; statik hesap ve uygulama projesi yerine geçmez."}
    sonuc: list = [json.dumps(ozet, ensure_ascii=False, indent=1, default=str)]
    if "png" in dosyalar and os.path.exists(dosyalar["png"]):
        sonuc.append(Image(path=dosyalar["png"]))
    return sonuc


KLASOR = Annotated[str | None, Field(description="Çıktı klasörü; boşsa ARCHITECT_TR_CIKTI ya da ./architect-cizimler")]
OLCEK = Annotated[int, Field(description="Çizim ölçeği paydası (yazı ve ölçü boyutları buna göre ayarlanır)")]


# ---------------------------------------------------------------- imar
@mcp.tool()
def emsal_hesapla(
    parsel_alani: Annotated[float, Field(description="Net parsel alanı, m²")],
    kaks: Annotated[float, Field(description="KAKS / emsal, örn. 1.50")],
    taks: Annotated[float | None, Field(description="TAKS, örn. 0.30. Boşsa 0.40 kabul edilir")] = None,
    onerilen_taban_alani: Annotated[float | None, Field(description="Tasarımdaki taban alanı, m²")] = None,
    onerilen_toplam_alan: Annotated[float | None, Field(description="Tasarımdaki emsale esas toplam alan, m²")] = None,
    emsal_harici_alan: Annotated[float | None, Field(description="Tasarımdaki emsal harici alan, m²")] = None,
) -> dict:
    """Parselde yapılabilecek en fazla taban alanını, emsale esas toplam alanı ve
    emsal harici alan sınırını hesaplar; tasarım değerleri verilirse uygunluğunu kontrol eder."""
    return imar.emsal_hesapla(parsel_alani, kaks, taks, onerilen_taban_alani, onerilen_toplam_alan, emsal_harici_alan)


@mcp.tool()
def bahce_mesafeleri(
    kat_sayisi: Annotated[int, Field(description="Bina kat adedi", ge=1, le=60)],
) -> dict:
    """Kat sayısına göre ön, yan ve arka bahçe mesafelerini verir (Md. 23)."""
    return imar.bahce_mesafeleri(kat_sayisi)


# ---------------------------------------------------------------- merdiven / rampa
@mcp.tool()
def merdiven_tasarla(
    kat_yuksekligi_cm: Annotated[float, Field(description="Döşemeden döşemeye kat yüksekliği, cm (örn. 300)")],
    tur: Annotated[
        Literal["konut_ortak", "diger", "bagimsiz_bolum_ici"],
        Field(description="konut_ortak: apartman merdiveni; diger: konut dışı yapı; bagimsiz_bolum_ici: dubleks içi"),
    ] = "konut_ortak",
    asansor_var: Annotated[bool, Field(description="Binada asansör var mı (rıht sınırını değiştirir)")] = True,
    kol_sayisi: Annotated[int, Field(description="Kol sayısı: 1 tek kollu, 2 sahanlıklı U/L", ge=1, le=4)] = 2,
    genislik_cm: Annotated[float | None, Field(description="Düşünülen kol genişliği, cm")] = None,
) -> dict:
    """Kat yüksekliğinden rıht sayısı, rıht ve basamak ölçüsü (2a+b=60-64), eğim ve
    kol uzunluklarını önerir; yönetmelikteki genişlik ve rıht sınırlarını kontrol eder."""
    return merdiven.merdiven_tasarla(kat_yuksekligi_cm, tur, asansor_var, kol_sayisi, genislik_cm)


@mcp.tool()
def rampa_tasarla(
    yukseklik_cm: Annotated[float, Field(description="Rampanın aşacağı kot farkı, cm")],
    genislik_cm: Annotated[float | None, Field(description="Rampa genişliği, cm (alan hesabı için)")] = None,
) -> dict:
    """Engelli rampası için kot farkına göre en fazla eğimi ve gereken en kısa yatay uzunluğu verir."""
    return merdiven.rampa_tasarla(yukseklik_cm, genislik_cm)


# ---------------------------------------------------------------- mekan
@mcp.tool()
def piyes_kontrol(
    odalar: Annotated[
        list[dict],
        Field(description='Oda listesi. Her biri {"ad": "Yatak 1", "en": 2.8, "boy": 3.4} '
                          'ya da {"ad": "Mutfak", "alan": 6.2, "dar_kenar": 1.8}. '
                          'İsteğe bağlı "tur": oturma|yatak|mutfak|banyo|wc|koridor. Ölçüler metre.'),
    ],
) -> dict:
    """Konut odalarını yönetmelikteki asgari alan ve dar kenar ölçüleriyle karşılaştırır (Md. 29)."""
    return mekan.piyes_kontrol(odalar)


@mcp.tool()
def kat_yuksekligi_kontrol(
    bolge: Annotated[Literal["konut", "ticaret", "karma"], Field(description="Plan kullanım bölgesi")],
    kat: Annotated[
        str,
        Field(description="konut: zemin|normal|en_fazla_3_katli_bina; ticaret: zemin|zemin_asma_katli|normal; "
                          "karma: zemin|konut|konut_disi"),
    ],
    yukseklik_m: Annotated[float, Field(description="Döşemeden döşemeye kat yüksekliği, m")],
    ic_yukseklik_m: Annotated[float | None, Field(description="Net iç yükseklik, m")] = None,
) -> dict:
    """Kat yüksekliğini Md. 28'deki en fazla değerlerle, iç yüksekliği en az 2.60 m ile karşılaştırır."""
    return mekan.kat_yuksekligi_kontrol(bolge, kat, yukseklik_m, ic_yukseklik_m)


@mcp.tool()
def ihtiyac_programi(
    mekanlar: Annotated[
        list[dict],
        Field(description='Mekân listesi: {"ad": "Atölye", "alan": 60, "adet": 1, "grup": "Eğitim"}. Alan m².'),
    ],
    sirkulasyon_orani: Annotated[float, Field(description="Net alana eklenecek sirkülasyon payı (0.25 = %25)", ge=0, le=1)] = 0.25,
    duvar_orani: Annotated[float, Field(description="Duvar ve taşıyıcı payı (0.10 = %10)", ge=0, le=0.5)] = 0.10,
    hedef_brut_m2: Annotated[float | None, Field(description="Hedef brüt alan, m² (örn. proje sınırı 500)")] = None,
) -> dict:
    """Mekân listesinden net alan, grup dağılımı ve brüt alan çıkarır; hedef brüt alanla karşılaştırır."""
    return mekan.ihtiyac_programi(mekanlar, sirkulasyon_orani, duvar_orani, hedef_brut_m2)


# ---------------------------------------------------------------- güneş
@mcp.tool()
def gunes_konumu(
    tarih: Annotated[str, Field(description="YYYY-AA-GG, örn. 2026-12-21")],
    saat: Annotated[str, Field(description="Yerel saat SS:DD, örn. 14:30")] = "12:00",
    il: Annotated[str | None, Field(description="İl adı (listede olanlar için), örn. Samsun")] = None,
    enlem: Annotated[float | None, Field(description="Enlem, derece")] = None,
    boylam: Annotated[float | None, Field(description="Boylam, derece")] = None,
    nesne_yuksekligi_m: Annotated[float | None, Field(description="Gölgesi hesaplanacak bina/nesne yüksekliği, m")] = None,
    utc_farki: Annotated[float, Field(description="Saat dilimi farkı; Türkiye için 3")] = 3.0,
) -> dict:
    """Belirli yer ve saatte güneşin yükseklik açısını, yönünü ve gölge boyunu hesaplar."""
    return gunes.gunes_konumu(tarih, saat, il, enlem, boylam, nesne_yuksekligi_m, utc_farki)


@mcp.tool()
def gun_boyu_golge(
    tarih: Annotated[str, Field(description="YYYY-AA-GG")],
    il: Annotated[str | None, Field(description="İl adı")] = None,
    enlem: Annotated[float | None, Field(description="Enlem, derece")] = None,
    boylam: Annotated[float | None, Field(description="Boylam, derece")] = None,
    nesne_yuksekligi_m: Annotated[float, Field(description="Bina/nesne yüksekliği, m")] = 10.0,
    adim_dakika: Annotated[int, Field(description="Tablo aralığı, dakika", ge=10, le=240)] = 60,
) -> dict:
    """Bir gün boyunca gün doğumu, batımı, öğle açısı ve saat saat gölge boyu/yönü tablosu."""
    return gunes.gun_boyu_golge(tarih, il, enlem, boylam, nesne_yuksekligi_m, adim_dakika)


@mcp.tool()
def kritik_gunler_golge(
    il: Annotated[str | None, Field(description="İl adı")] = None,
    enlem: Annotated[float | None, Field(description="Enlem, derece")] = None,
    boylam: Annotated[float | None, Field(description="Boylam, derece")] = None,
    nesne_yuksekligi_m: Annotated[float, Field(description="Bina/nesne yüksekliği, m")] = 10.0,
    yil: Annotated[int | None, Field(description="Yıl; boşsa bu yıl")] = None,
) -> dict:
    """Gündönümleri ve ekinokslar için öğle açısı ve 09:00/12:00/15:00 gölgeleri (gölge etüdü için)."""
    return gunes.kritik_gunler(il, enlem, boylam, nesne_yuksekligi_m, yil)


# ---------------------------------------------------------------- ölçek
@mcp.tool()
def olcek_cevir(
    deger: Annotated[float, Field(description="Çevrilecek ölçü")],
    olcek: Annotated[int, Field(description="Ölçek paydası; 1/50 için 50")],
    yon: Annotated[Literal["gercekten_cizime", "cizimden_gercege"], Field(description="Dönüşüm yönü")] = "gercekten_cizime",
    birim: Annotated[Literal["m", "cm", "mm"], Field(description="Gerçek ölçünün birimi")] = "m",
) -> dict:
    """Gerçek ölçüyü çizim/maket ölçüsüne ya da çizimdeki milimetreyi gerçek ölçüye çevirir."""
    return olcek.olcek_cevir(deger, olcek, yon, birim)


@mcp.tool()
def pafta_sec(
    en_m: Annotated[float, Field(description="Çizilecek alanın gerçek eni, m")],
    boy_m: Annotated[float, Field(description="Çizilecek alanın gerçek boyu, m")],
    olcek: Annotated[int, Field(description="Ölçek paydası")],
    kenar_boslugu_mm: Annotated[float, Field(description="Kağıt kenar boşluğu, mm")] = 20.0,
) -> dict:
    """Bir planın verilen ölçekte A4-A0 kağıtlardan hangisine sığdığını ve her kağıda sığan en büyük ölçeği bulur."""
    return olcek.pafta_sec(en_m, boy_m, olcek, kenar_boslugu_mm)


@mcp.tool()
def maket_malzeme(
    olcek: Annotated[int, Field(description="Maket ölçeği paydası, örn. 50")],
    gercek_kalinliklar_cm: Annotated[
        dict[str, float] | None,
        Field(description='Eleman adı → gerçek kalınlık cm, örn. {"dış duvar": 30}. Boşsa yaygın elemanlar.'),
    ] = None,
) -> dict:
    """Duvar, döşeme, kolon gibi elemanların maketteki kalınlığını ve en yakın plaka kalınlığını verir."""
    return olcek.maket_malzeme(olcek, gercek_kalinliklar_cm)



# ================================================================ ÇİZİM
@mcp.tool(structured_output=False)
def plan_ciz(
    odalar: Annotated[list[dict], Field(description='Odalar, aks ölçüsüyle: [{"ad": "Salon", "x": 0, "y": 0, "en": 5, "boy": 4.5}, ...]. '
                                                    'x,y sol-alt köşe (m). Odalar kenar kenara değmeli; y yukarısı kuzey.')],
    acikliklar: Annotated[list[dict] | None, Field(description='Kapı/pencere: [{"oda": "Salon", "kenar": "guney|kuzey|dogu|bati", '
                                                              '"tip": "kapi|pencere", "genislik": 0.9, "konum": 1.2, "acilis": "ic|dis"}]. '
                                                              'konum: kenarın batı/güney ucundan açıklık ortasına (m); boşsa ortada. '
                                                              'İki oda arasındaki kapıyı tek odada tanımla.')] = None,
    ic_duvar_m: Annotated[float, Field(description="İç duvar kalınlığı, m")] = 0.10,
    dis_duvar_m: Annotated[float, Field(description="Dış duvar kalınlığı, m")] = 0.25,
    olcek: OLCEK = 50,
    baslik: Annotated[str, Field(description="Pafta başlığı")] = "Kat planı",
    klasor: KLASOR = None,
):
    """Mimari kat planı çizer: duvarları otomatik oluşturur (poşe), kapı açılışları, pencereler,
    akslar, zincir ölçüler, oda adı ve net alanı, kuzey oku, antet. Oda ölçülerini yönetmelikle de kontrol eder."""
    c, oz = c_plan.plan_ciz(odalar, acikliklar, ic_duvar_m, dis_duvar_m, olcek, baslik)
    return _cizim_sonucu(c, oz, baslik, klasor)


@mcp.tool(structured_output=False)
def kesit_ciz(
    aks_araliklari: Annotated[list[float], Field(description="Kesit doğrultusundaki aks aralıkları, m. Örn. [5, 5, 4]")],
    kat_yukseklikleri: Annotated[list[float], Field(description="Zemin kattan yukarı kat yükseklikleri, m. Örn. [3.6, 3, 3]")],
    bodrum_yukseklikleri: Annotated[list[float] | None, Field(description="Bodrum kat yükseklikleri (yukarıdan aşağı), m")] = None,
    doseme_m: Annotated[float, Field(description="Döşeme kalınlığı, m")] = 0.15,
    kiris_m: Annotated[list[float], Field(description="Kiriş [genişlik, yükseklik], m")] = [0.30, 0.50],
    kolon_m: Annotated[float, Field(description="Kolon boyutu, m")] = 0.40,
    temel_turu: Annotated[Literal["tekil", "surekli", "radye", "kazikli"], Field(description="Temel türü")] = "radye",
    cati: Annotated[Literal["duz", "egik"], Field(description="Düz (teras) ya da eğik ahşap çatı")] = "duz",
    cati_egimi_derece: Annotated[float, Field(description="Eğik çatı eğimi")] = 30,
    olcek: OLCEK = 100,
    baslik: Annotated[str, Field(description="Başlık")] = "A-A kesiti",
    klasor: KLASOR = None,
):
    """Şematik bina kesiti: temel (ön boyutlu), döşemeler, kirişler, kolonlar, bodrum perdesi, çatı,
    kotlar ve kat yükseklikleri. Kesilen betonarme taralı çizilir."""
    c, oz = c_yapi.kesit_ciz(aks_araliklari, kat_yukseklikleri, bodrum_yukseklikleri, doseme_m, kiris_m, kolon_m,
                             temel_turu, cati, cati_egimi_derece, olcek, baslik)
    return _cizim_sonucu(c, oz, baslik, klasor)


@mcp.tool(structured_output=False)
def merdiven_ciz(
    kat_yuksekligi_cm: Annotated[float, Field(description="Kat yüksekliği, cm")],
    genislik_cm: Annotated[float, Field(description="Kol genişliği, cm")] = 120,
    tur: Annotated[Literal["konut_ortak", "diger", "bagimsiz_bolum_ici"], Field(description="Merdiven türü")] = "konut_ortak",
    asansor_var: Annotated[bool, Field(description="Asansör var mı")] = True,
    kol_sayisi: Annotated[int, Field(description="1: tek kollu, 2: U (ara sahanlıklı)", ge=1, le=2)] = 2,
    goz_boslugu_cm: Annotated[float, Field(description="İki kol arası boşluk, cm")] = 10,
    olcek: OLCEK = 50,
    klasor: KLASOR = None,
):
    """Yönetmeliğe göre boyutlandırılmış merdivenin planını (basamak numaraları, çıkış oku, sahanlık)
    ve kesitini (rıht/basamak, merdiven plağı, kotlar, küpeşte) çizer."""
    c, oz = c_yapi.merdiven_ciz(kat_yuksekligi_cm, genislik_cm, tur, asansor_var, kol_sayisi, goz_boslugu_cm, olcek=olcek)
    return _cizim_sonucu(c, oz, f"merdiven_{kat_yuksekligi_cm:.0f}", klasor)


@mcp.tool(structured_output=False)
def temel_ciz(
    tur: Annotated[Literal["tekil", "surekli", "radye", "kazikli"], Field(description="Temel türü")],
    aks_x: Annotated[list[float], Field(description="x yönü aks aralıkları, m")],
    aks_y: Annotated[list[float], Field(description="y yönü aks aralıkları, m")],
    kolon_m: Annotated[float, Field(description="Kolon boyutu, m")] = 0.40,
    kat_sayisi: Annotated[int, Field(description="Bodrum dahil kat sayısı (yük tahmini için)")] = 4,
    zemin_emniyet_kpa: Annotated[float, Field(description="Zemin emniyet gerilmesi, kPa (zemin etüdünden)")] = 200,
    kolon_yuku_kn: Annotated[float | None, Field(description="Kolon yükü, kN; boşsa kaba tahmin")] = None,
    olcek: OLCEK = 100,
    klasor: KLASOR = None,
):
    """Temel planı ve tipik temel kesiti: tekil (bağ kirişli), sürekli (ters T), radye ya da kazıklı.
    Boyutlar TS 500 / TBDY 2018 alt sınırları ve pratik oranlarla ön boyutlandırılır."""
    c, oz = c_yapi.temel_ciz(tur, aks_x, aks_y, kolon_m, kat_sayisi, zemin_emniyet_kpa, kolon_yuku_kn, olcek)
    return _cizim_sonucu(c, oz, f"temel_{tur}", klasor)


@mcp.tool(structured_output=False)
def doseme_ciz(
    tur: Annotated[Literal["kirisli_plak", "disli", "kaset", "kirissiz"], Field(description="Döşeme sistemi")],
    aks_x: Annotated[list[float], Field(description="x yönü aks aralıkları, m")],
    aks_y: Annotated[list[float], Field(description="y yönü aks aralıkları, m")],
    kolon_m: Annotated[float, Field(description="Kolon boyutu, m")] = 0.40,
    kiris_genisligi_m: Annotated[float, Field(description="Kiriş genişliği, m")] = 0.30,
    kirisli: Annotated[bool, Field(description="Akslarda kiriş var mı (kaset için False: kirişsiz kaset)")] = True,
    nervur_aks_araligi_m: Annotated[float, Field(description="Dişli/kaset modülü (nervür aksları arası), m")] = 0.80,
    nervur_genisligi_m: Annotated[float, Field(description="Nervür genişliği, m")] = 0.12,
    disli_yonu: Annotated[Literal["x", "y"], Field(description="Dişli döşemede nervürlerin uzandığı yön")] = "x",
    olcek: OLCEK = 100,
    klasor: KLASOR = None,
):
    """Döşeme kalıp planı: kolonlar, kirişler (kesikli), kaset/dişli boşlukları, dağıtma nervürleri,
    kirişsiz kasette kolon başlığı dolu bölgeleri, döşeme adları ve kalınlıkları, nervür detayı (1/20)."""
    c, oz = c_doseme.doseme_ciz(tur, aks_x, aks_y, kolon_m, kiris_genisligi_m, kirisli, nervur_aks_araligi_m,
                                nervur_genisligi_m, disli_yonu, olcek=olcek)
    return _cizim_sonucu(c, oz, f"doseme_{tur}", klasor)


@mcp.tool(structured_output=False)
def ahsap_doseme_ciz(
    en_m: Annotated[float, Field(description="Döşeme eni, m")],
    boy_m: Annotated[float, Field(description="Döşeme boyu, m")],
    aralik_m: Annotated[float, Field(description="Kiriş aks aralığı, m (0.40-0.60)")] = 0.50,
    malzeme: Annotated[Literal["masif", "lamine"], Field(description="Masif ya da lamine (glulam)")] = "masif",
    olcek: OLCEK = 50,
    klasor: KLASOR = None,
):
    """Ahşap döşeme kirişlemesi planı (kısa yönde kirişler, bant kirişleri, kuşaklar) ve katmanlı döşeme kesiti."""
    c, oz = c_ahsap.ahsap_doseme_ciz(en_m, boy_m, aralik_m, malzeme, olcek)
    return _cizim_sonucu(c, oz, "ahsap_doseme", klasor)


@mcp.tool(structured_output=False)
def karkas_duvar_ciz(
    uzunluk_m: Annotated[float, Field(description="Duvar uzunluğu, m")],
    yukseklik_m: Annotated[float, Field(description="Duvar yüksekliği, m")] = 2.70,
    dikme_araligi_m: Annotated[float, Field(description="Dikme aks aralığı: 0.40 ya da 0.60")] = 0.60,
    bosluklar: Annotated[list[dict] | None, Field(description='Pencere/kapı: [{"x": 1.2, "en": 1.0, "alt": 0.9, "yukseklik": 1.4}], '
                                                             'x sol kenardan; kapı için alt=0')] = None,
    olcek: OLCEK = 50,
    klasor: KLASOR = None,
):
    """Ahşap platform karkas duvar görünüşü: alt/üst başlıklar, dikmeler, lentolar, taşıyıcı ve kısa dikmeler, kuşaklar."""
    c, oz = c_ahsap.karkas_duvar_ciz(uzunluk_m, yukseklik_m, dikme_araligi_m, (5, 15), bosluklar, olcek)
    return _cizim_sonucu(c, oz, "karkas_duvar", klasor)


@mcp.tool(structured_output=False)
def cati_makasi_ciz(
    aciklik_m: Annotated[float, Field(description="Makas açıklığı (mesnetler arası), m")],
    egim_derece: Annotated[float, Field(description="Çatı eğimi, derece")] = 30,
    sacak_m: Annotated[float, Field(description="Saçak taşması, m")] = 0.50,
    olcek: OLCEK = 50,
    klasor: KLASOR = None,
):
    """Ahşap çatı makası görünüşü: ≤8 m babalı, daha büyük açıklıkta W (Fink) makas."""
    c, oz = c_ahsap.cati_makasi_ciz(aciklik_m, egim_derece, sacak_m, olcek=olcek)
    return _cizim_sonucu(c, oz, f"cati_makasi_{aciklik_m:.0f}m", klasor)


# ================================================================ TAŞIYICI SİSTEM
@mcp.tool()
def tasiyici_sistem_oner(
    aciklik_m: Annotated[float, Field(description="Geçilecek açıklık, m")],
    kullanim: Annotated[str, Field(description="Kullanım: konut, okul, spor salonu...")] = "konut",
    malzeme: Annotated[str | None, Field(description="betonarme | çelik | ahşap; boşsa hepsi")] = None,
) -> dict:
    """Açıklığa uygun döşeme/çatı sistemlerini (betonarme, çelik, ahşap) yükseklik oranlarıyla listeler."""
    return tasiyici.sistem_oner(aciklik_m, kullanim, malzeme)


@mcp.tool()
def doseme_on_boyut(
    tur: Annotated[Literal["plak", "disli", "kaset", "kirissiz"], Field(description="Döşeme türü")],
    kisa_aciklik_m: Annotated[float, Field(description="Kısa serbest açıklık, m")],
    uzun_aciklik_m: Annotated[float | None, Field(description="Uzun serbest açıklık, m")] = None,
    mesnet: Annotated[Literal["basit", "surekli", "konsol"], Field(description="Mesnet durumu")] = "surekli",
    surekli_kenar_orani: Annotated[float, Field(description="İki yönlü plakta sürekli kenar/çevre (0-1)")] = 0.5,
    nervur_aks_araligi_m: Annotated[float, Field(description="Dişli/kaset modülü, m")] = 0.80,
    nervur_genisligi_m: Annotated[float, Field(description="Nervür genişliği, m")] = 0.12,
) -> dict:
    """Döşeme kalınlığı / nervür boyutları ön boyutu (TS 500, TBDY 2018)."""
    return tasiyici.doseme_on_boyut(tur, kisa_aciklik_m, uzun_aciklik_m, mesnet, surekli_kenar_orani,
                                    nervur_aks_araligi_m, nervur_genisligi_m)


@mcp.tool()
def kiris_on_boyut(
    aciklik_m: Annotated[float, Field(description="Serbest açıklık, m")],
    doseme_kalinligi_m: Annotated[float, Field(description="Döşeme kalınlığı, m")] = 0.15,
    genislik_m: Annotated[float, Field(description="İstenen kiriş genişliği, m")] = 0.30,
    mesnet: Annotated[Literal["basit", "surekli", "konsol"], Field(description="Mesnet durumu")] = "surekli",
) -> dict:
    """Betonarme kiriş kesiti ön boyutu ve TBDY 2018 kesit koşulları."""
    return tasiyici.kiris_on_boyut(aciklik_m, doseme_kalinligi_m, genislik_m, mesnet)


@mcp.tool()
def kolon_on_boyut(
    etki_alani_m2: Annotated[float, Field(description="Kolonun taşıdığı döşeme alanı (bir kat), m²")],
    kat_sayisi: Annotated[int, Field(description="Kolonun üstündeki kat sayısı")],
    fck_mpa: Annotated[float, Field(description="Beton karakteristik dayanımı, MPa (C30 → 30)")] = 30,
    birim_yuk_kn_m2: Annotated[float, Field(description="Kat başına toplam yük, kN/m² (pratik 10-14)")] = 12,
) -> dict:
    """Betonarme kolon kesiti ön boyutu (TBDY 2018: Ndm ≤ 0.40·Ac·fck, en küçük boyut 300 mm)."""
    return tasiyici.kolon_on_boyut(etki_alani_m2, kat_sayisi, fck_mpa, birim_yuk_kn_m2)


@mcp.tool()
def perde_on_boyut(kat_yuksekligi_m: Annotated[float, Field(description="Kat yüksekliği, m")]) -> dict:
    """Betonarme perde kalınlığı ön boyutu (TBDY 2018)."""
    return tasiyici.perde_on_boyut(kat_yuksekligi_m)


@mcp.tool()
def temel_sec(
    zemin: Annotated[Literal["iyi", "orta", "zayif", "cok_zayif"], Field(description="Zemin durumu (etüt raporuna göre)")],
    kat_sayisi: Annotated[int, Field(description="Kat sayısı")],
    bodrum: Annotated[bool, Field(description="Bodrum var mı")] = False,
    yeralti_suyu_yuksek: Annotated[bool, Field(description="Yeraltı suyu yüksek mi")] = False,
) -> dict:
    """Zemin ve yapıya göre temel türü önerir: tekil, sürekli, radye, kazıklı."""
    return tasiyici.temel_sec(zemin, kat_sayisi, bodrum, yeralti_suyu_yuksek)


@mcp.tool()
def temel_on_boyut(
    tur: Annotated[Literal["tekil", "surekli", "radye", "kazikli"], Field(description="Temel türü")],
    kolon_yuku_kn: Annotated[float | None, Field(description="Kolon yükü, kN; boşsa aks ve kat sayısından tahmin")] = None,
    zemin_emniyet_kpa: Annotated[float, Field(description="Zemin emniyet gerilmesi, kPa")] = 200,
    kolon_boyut_m: Annotated[float, Field(description="Kolon boyutu, m")] = 0.40,
    aks_araligi_m: Annotated[float, Field(description="Tipik aks aralığı, m")] = 5.0,
    kat_sayisi: Annotated[int, Field(description="Kat sayısı")] = 4,
    kazik_capi_m: Annotated[float, Field(description="Kazık çapı, m")] = 0.65,
) -> dict:
    """Temel boyutlarının ön tahmini (TS 500 bölüm 10, TBDY 2018 bölüm 16 alt sınırları + pratik oranlar)."""
    return tasiyici.temel_on_boyut(tur, kolon_yuku_kn, zemin_emniyet_kpa, kolon_boyut_m, aks_araligi_m, kat_sayisi, kazik_capi_m)


@mcp.tool()
def ahsap_on_boyut(
    eleman: Annotated[Literal["kiris", "clt_doseme", "karkas_dikme", "makas"], Field(description="Ahşap eleman")],
    aciklik_m: Annotated[float, Field(description="Açıklık, m")] = 4.0,
    aralik_m: Annotated[float, Field(description="Eleman aralığı, m")] = 0.50,
    malzeme: Annotated[Literal["masif", "lamine"], Field(description="Masif ya da lamine")] = "masif",
) -> dict:
    """Ahşap kiriş, CLT döşeme, karkas dikme ve çatı makası için pratik ön boyutlar."""
    return tasiyici.ahsap_on_boyut(eleman, aciklik_m, aralik_m, malzeme)



# ================================================================ FORM: KARMAŞIK YAPILAR
@mcp.tool(structured_output=False)
def kabuk_secenekleri(
    arazi_en_m: Annotated[float, Field(description="Arazinin x yönündeki kullanılabilir eni, m (çekme mesafeleri düşülmüş)")],
    arazi_boy_m: Annotated[float, Field(description="Arazinin y yönündeki kullanılabilir boyu, m")],
    en_yuksek_m: Annotated[float, Field(description="En yüksek kabuğun hedef yüksekliği, m")],
    kabuk_sayisi: Annotated[int, Field(description="Toplam kabuk sayısı", ge=2, le=8)] = 4,
    klasor: KLASOR = None,
):
    """KONSEPT AŞAMASI: araziye sığan üç farklı kabuk kurgusu üretir (A kademeli dizi / B karşılıklı gruplar /
    C ikiz salon) ve yan yana 3B önizlemesini döndürür. Kullanıcı birini seçer; seçilen seçeneğin 'kabuklar'
    listesi (gerekirse kullanıcının isteğine göre değiştirilerek) kabuk_rasyonellestir aracına verilir.
    Kullanıcının eskizini yorumlarken: kabuk sayısını, en yüksek noktayı ve kabukların hangi yöne açıldığını eskizden çıkar."""
    from .form.cikti import secenek_kolaji
    from .form.kabuk import KabukTanimi, kabuk_kur, secenekleri_uret

    sec = secenekleri_uret(arazi_en_m, arazi_boy_m, en_yuksek_m, kabuk_sayisi)
    yol = klasor or cikti_klasoru()
    os.makedirs(yol, exist_ok=True)
    gorsel = os.path.abspath(os.path.join(yol, "kabuk_secenekleri.png"))
    gruplar = [(f"{s['kod']} — {s['ad']}", [kabuk_kur(KabukTanimi(**k), s["kure_yaricapi_m"], 16, 24) for k in s["kabuklar"]])
               for s in sec]
    secenek_kolaji(gruplar, gorsel)
    ozet = {"secenekler": sec, "gorsel": gorsel,
            "sonraki_adim": "Kullanıcıya seçenekleri kısaca anlat ve birini seçmesini iste. Seçilen 'kabuklar' listesini "
                            "kabuk_rasyonellestir'e ver."}
    return [json.dumps(ozet, ensure_ascii=False, indent=1), Image(path=gorsel)]


@mcp.tool(structured_output=False)
def kabuk_rasyonellestir(
    kabuklar: Annotated[list[dict] | None, Field(description='Kabuk listesi: [{"ad": "A1", "yari_aciklik": 24, "tepe_yuksekligi": 54, '
                                                             '"konum_y": 0, "tepe_ofseti": 34, "yon": 1, "konum_x": 0}]. '
                                                             'yari_aciklik: ayağın simetri ekseninden uzaklığı; tepe_ofseti: tepenin ayaktan '
                                                             'eksen boyunca uzaklığı; yon: kabuğun açıldığı yön (+1/-1). Boşsa onayar kullanılır.')] = None,
    onayar: Annotated[Literal["sydney"] | None, Field(description="Hazır örnek: 'sydney' (Sydney Opera Binası'ndan esinlenen 4 kabuk)")] = None,
    kure_yaricapi_m: Annotated[float, Field(description="Bütün kabukların türetildiği ortak küre yarıçapı, m (Sydney: 75)")] = 75.0,
    kaburga_sayisi: Annotated[int, Field(description="Her kabuk yarısındaki kaburga sayısı", ge=6, le=80)] = 24,
    segment_boyu_m: Annotated[float, Field(description="Prefabrik kaburga segmentinin yay boyu, m")] = 4.5,
    ad: Annotated[str, Field(description="Proje/dosya adı")] = "kabuk_sistemi",
    klasor: KLASOR = None,
):
    """GERÇEĞE DÖNÜŞTÜRME: serbest kabukları Sydney Opera Binası'nın küresel çözümüyle inşa edilebilir hale getirir.
    Bütün kabuklar tek bir kürenin parçası olur; kaburgalar aynı eğrilikte büyük çember yaylarıdır ve aynı kalıptan
    dökülen prefabrik segmentlere bölünür. Çıktılar: 3B DXF (AutoCAD), IFC4 (Revit/ArchiCAD), döndürülebilir 3B HTML,
    2B pafta (çatı planı, görünüş, kaburga kalıbı), üretilebilirlik raporu ve geometri kontrolleri."""
    from .form.cikti import hepsini_kaydet
    from .form.kabuk import KabukTanimi, rasyonellestir, sydney_onayari

    if kabuklar:
        tanim = [KabukTanimi(**{k: v for k, v in kb.items() if k in KabukTanimi.__dataclass_fields__}) for kb in kabuklar]
    elif onayar == "sydney":
        tanim = sydney_onayari()
    else:
        raise ValueError("kabuklar listesi ya da onayar='sydney' verin")
    sonuc, rapor = rasyonellestir(tanim, kure_yaricapi_m, kaburga_sayisi, segment_boyu_m)
    dosyalar = hepsini_kaydet(sonuc, rapor, klasor or cikti_klasoru(), dosya_adi(ad))
    ozet = {"dosyalar": dosyalar, "rapor": rapor,
            "acma": {"AutoCAD": "_3b.dxf dosyasını açın; 3B görünüm için VSCURRENT > Realistic",
                     "Revit": ".ifc dosyasını Dosya > Aç > IFC ya da Ekle > IFC Bağla ile açın",
                     "Tarayıcı": ".html dosyasını çift tıklayın (internet gerekir)"}}
    sonuc_liste: list = [json.dumps(ozet, ensure_ascii=False, indent=1)]
    if os.path.exists(dosyalar["onizleme_png"]):
        sonuc_liste.append(Image(path=dosyalar["onizleme_png"]))
    return sonuc_liste


# ---------------------------------------------------------------- kaynak
def yonetmelik_ozeti() -> str:
    s = [f"# Yönetmelik özeti\n\nKaynak: {Y.KAYNAK}\n\n> {Y.UYARI}\n"]
    s.append("## Yapılaşma\n")
    s.append(f"- TAKS üst sınırı (plan aksini söylemiyorsa, ayrık/blok): {Y.TAKS_VARSAYILAN_UST} — Md. 5(6)")
    s.append(f"- Emsal harici alanlar ≤ emsale esas alanın %{int(Y.EMSAL_HARICI_ORAN*100)}'u — Md. 5(8)")
    s.append(f"- Ön bahçe {Y.ON_BAHCE} m, yan {Y.YAN_BAHCE} m, arka {Y.ARKA_BAHCE} m; "
             f"{Y.BAHCE_KAT_ESIGI} kattan sonra her kat için yan/arka +{Y.BAHCE_KAT_ARTISI} m — Md. 23")
    s.append(f"- Bodrum dahil {Y.ASANSOR_YER_BIRAKMA_KAT} katta asansör yeri, {Y.ASANSOR_ZORUNLU_KAT}+ katta asansör zorunlu — Md. 5(27)")
    s.append("\n## Kat yükseklikleri (döşemeden döşemeye, en fazla) — Md. 28\n")
    for b, t in Y.KAT_YUKSEKLIGI.items():
        s.append(f"- {b}: " + ", ".join(f"{k} {v:.2f} m" for k, v in t.items()))
    s.append(f"- İç yükseklik en az {Y.IC_YUKSEKLIK_MIN} m; ıslak hacim/garaj en az {Y.IC_YUKSEKLIK_ISLAK_MIN} m")
    s.append("\n## Asgari piyes ölçüleri — Md. 29\n")
    s.append("| Piyes | Dar kenar (m) | Alan (m²) |\n|---|---|---|")
    for k, (d, a) in Y.PIYES.items():
        s.append(f"| {Y.PIYES_ADLARI[k]} | {d:.2f} | {a:.2f} |")
    s.append(f"\nHol/koridor en az {Y.KORIDOR_MIN} m. Bina giriş koridoru umumi {Y.GIRIS_KORIDORU['umumi']} m, diğer {Y.GIRIS_KORIDORU['diger']} m — Md. 30")
    s.append("\n## Merdiven — Md. 31\n")
    s.append(f"- Kol/sahanlık: konut ortak ≥ {Y.MERDIVEN_GENISLIK['konut_ortak']} m, diğer yapılar ≥ {Y.MERDIVEN_GENISLIK['diger']} m, "
             f"daire içi ≥ {Y.MERDIVEN_GENISLIK['bagimsiz_bolum_ici']} m")
    s.append(f"- Rıht ≤ {Y.RIHT_MAX_ASANSORSUZ} m (asansörsüz), ≤ {Y.RIHT_MAX_ASANSORLU} m (asansörlü)")
    s.append(f"- Basamak: 2a+b = {Y.BLONDEL_ALT}-{Y.BLONDEL_UST}, en az {Y.BASAMAK_MIN} m; balanslı dar uçta ≥ {Y.BALANSLI_DAR_KENAR_MIN} m")
    s.append("\n## Rampa — Md. 30\n")
    s.append("- ≤15 cm: %8 · 16-50 cm: %7 · 51-100 cm: %6 · >100 cm: %5; küpeşte 0.90 m ve 0.70 m")
    s.append("\n## Diğer\n")
    s.append(f"- Asansör kabini dar kenar ≥ {Y.ASANSOR_KABIN['dar_kenar']} m, alan ≥ {Y.ASANSOR_KABIN['alan']} m², kapı ≥ {Y.ASANSOR_KABIN['kapi']} m — Md. 34")
    s.append(f"- Korkuluk ≥ {Y.KORKULUK_MIN} m, boşluk ≤ {Y.KORKULUK_BOSLUK_MAX} m — Md. 38")
    s.append(f"- Kapı yüksekliği ≥ {Y.KAPI['yukseklik']} m; bina girişi ≥ {Y.KAPI['bina_giris']} m, daire girişi ≥ {Y.KAPI['bagimsiz_bolum_giris']} m, "
             f"diğer ≥ {Y.KAPI['diger']} m — Md. 39")
    s.append(f"- Işıklık: 1-6 kat {Y.ISIKLIK['1-6_kat'][0]} m / {Y.ISIKLIK['1-6_kat'][1]} m²; 7+ kat {Y.ISIKLIK['7+_kat'][0]} m / {Y.ISIKLIK['7+_kat'][1]} m² — Md. 32")
    return "\n".join(s)


@mcp.resource("architect://tasiyici-sistemler", name="tasiyici-sistemler", mime_type="text/markdown",
              description="Temel, döşeme ve ahşap sistemleri: ne zaman hangisi, yönetmelik sınırları ve pratik oranlar")
def _tasiyici_kaynagi() -> str:
    from .bilgi import TASIYICI_SISTEMLER
    return TASIYICI_SISTEMLER


@mcp.resource("architect://yonetmelik-ozeti", name="yonetmelik-ozeti", mime_type="text/markdown",
              description="Planlı Alanlar İmar Yönetmeliği'nden sık kullanılan sayılar, madde numaralarıyla")
def _yonetmelik_kaynagi() -> str:
    return yonetmelik_ozeti()


@mcp.prompt(name="proje_ciz", description="İhtiyaç programından plan, kesit, temel ve döşeme paftalarına kadar bir proje üret")
def proje_ciz(proje_aciklamasi: str) -> str:
    return (
        "Aşağıdaki proje için architect-tr-mcp araçlarıyla bir ön proje seti üret. Sırayla: "
        "1) ihtiyac_programi ile alanları netleştir; 2) emsal_hesapla ve bahce_mesafeleri ile parsele sığdır; "
        "3) tasiyici_sistem_oner, doseme_on_boyut, kolon_on_boyut ve temel_sec ile taşıyıcı sistemi seç; "
        "4) plan_ciz ile kat planını çiz (odaları aks dikdörtgenleri olarak, birbirine değecek şekilde ver), "
        "önizlemeye bakıp düzelt; 5) merdiven_ciz, kesit_ciz, temel_ciz, doseme_ciz ile diğer paftaları çiz. "
        "Her adımda yönetmelik uygunsuzluklarını madde numarasıyla bildir ve dosya yollarını listele.\n\nProje:\n"
        + proje_aciklamasi
    )


@mcp.prompt(name="proje_kontrol", description="Bir konut projesini yönetmeliğe göre baştan sona kontrol et")
def proje_kontrol(proje_aciklamasi: str) -> str:
    return (
        "Aşağıdaki projeyi architect-tr-mcp araçlarıyla kontrol et. Sırasıyla: emsal_hesapla, "
        "bahce_mesafeleri, kat_yuksekligi_kontrol, merdiven_tasarla, piyes_kontrol ve gerekiyorsa "
        "rampa_tasarla. Her uygunsuzluğu madde numarasıyla listele, sonra düzeltme öner. "
        "Eksik bilgi varsa önce sor.\n\nProje:\n" + proje_aciklamasi
    )


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
