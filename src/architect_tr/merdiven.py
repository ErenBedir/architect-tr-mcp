"""Merdiven ve rampa boyutlandırma (Md. 31 ve Md. 30)."""

from __future__ import annotations

import math

from . import yonetmelik as Y

MERDIVEN_TURLERI = {
    "konut_ortak": "Konutta ortak merdiven",
    "diger": "Konut dışı yapıda ortak merdiven",
    "bagimsiz_bolum_ici": "Daire (bağımsız bölüm) içi merdiven",
}


def _secenek(kat_yuksekligi_cm: float, n: int, kol_sayisi: int) -> dict:
    riht = kat_yuksekligi_cm / n
    # 2a + b hedefi 62 (aralığın ortası); basamak en az 27 cm
    b = max(62 - 2 * riht, Y.BASAMAK_MIN * 100)
    b = round(b * 2) / 2  # yarım santime yuvarla
    blondel = 2 * riht + b
    basamak_sayisi = n - 1  # son rıht kat döşemesine çıkar
    kollar = _kollara_bol(n, kol_sayisi)
    kol_uzunluklari = [round((k - 1) * b, 1) for k in kollar]
    return {
        "riht_sayisi": n,
        "riht_cm": round(riht, 2),
        "basamak_cm": b,
        "2a+b": round(blondel, 1),
        "blondel_uygun": Y.BLONDEL_ALT - 1e-6 <= blondel <= Y.BLONDEL_UST + 1e-6,
        "egim_derece": round(math.degrees(math.atan(riht / b)), 1),
        "basamak_sayisi_tek_kol": basamak_sayisi,
        "kol_basina_riht": kollar,
        "kol_yatay_uzunluklari_cm": kol_uzunluklari,
    }


def _kollara_bol(n: int, kol_sayisi: int) -> list[int]:
    taban, artan = divmod(n, kol_sayisi)
    return [taban + (1 if i < artan else 0) for i in range(kol_sayisi)]


def merdiven_tasarla(
    kat_yuksekligi_cm: float,
    tur: str = "konut_ortak",
    asansor_var: bool = True,
    kol_sayisi: int = 2,
    genislik_cm: float | None = None,
) -> dict:
    """Kat yüksekliğine göre rıht/basamak ölçülerini ve kol uzunluklarını önerir."""
    if tur not in MERDIVEN_TURLERI:
        raise ValueError(f"tur şunlardan biri olmalı: {', '.join(MERDIVEN_TURLERI)}")
    if not 150 <= kat_yuksekligi_cm <= 800:
        raise ValueError("kat_yuksekligi_cm 150 ile 800 arasında olmalı (santimetre)")
    if kol_sayisi < 1 or kol_sayisi > 4:
        raise ValueError("kol_sayisi 1 ile 4 arasında olmalı")

    riht_max_cm = (Y.RIHT_MAX_ASANSORLU if asansor_var else Y.RIHT_MAX_ASANSORSUZ) * 100
    n_min = math.ceil(kat_yuksekligi_cm / riht_max_cm - 1e-9)

    secenekler = [_secenek(kat_yuksekligi_cm, n, kol_sayisi) for n in range(n_min, n_min + 3)]
    uygunlar = [s for s in secenekler if s["blondel_uygun"]]
    oneri = uygunlar[0] if uygunlar else secenekler[0]

    min_genislik_cm = Y.MERDIVEN_GENISLIK[tur] * 100
    sonuc = {
        "kat_yuksekligi_cm": kat_yuksekligi_cm,
        "merdiven_turu": MERDIVEN_TURLERI[tur],
        "riht_ust_siniri_cm": riht_max_cm,
        "basamak_alt_siniri_cm": Y.BASAMAK_MIN * 100,
        "en_az_kol_ve_sahanlik_genisligi_cm": min_genislik_cm,
        "oneri": oneri,
        "diger_secenekler": [s for s in secenekler if s is not oneri],
    }
    if genislik_cm is not None:
        sonuc["genislik_kontrolu"] = {
            "verilen_cm": genislik_cm,
            "uygun": genislik_cm >= min_genislik_cm,
        }
        # Md. 4: sahanlık en az kol genişliği kadar
        sonuc["sahanlik_derinligi_en_az_cm"] = genislik_cm
    else:
        sonuc["sahanlik_derinligi_en_az_cm"] = min_genislik_cm
    sonuc["notlar"] = [
        f"Rıht en fazla {Y.RIHT_MAX_ASANSORSUZ*100:.0f} cm (asansörsüz) / "
        f"{Y.RIHT_MAX_ASANSORLU*100:.0f} cm (asansörlü); basamak 2a+b=60-64 ve en az 27 cm (Md. 31).",
        "Ara ve kat sahanlıkları en az kol genişliği kadar olmalı (Md. 4).",
        "Kol uzunluğu = (kol başına rıht - 1) × basamak; kat sahanlıkları ayrıca eklenir.",
        "Yangın yönetmeliği kaçış genişliği daha büyük değer isteyebilir.",
        Y.UYARI,
    ]
    sonuc["kaynak"] = Y.KAYNAK
    return sonuc


def rampa_tasarla(yukseklik_cm: float, genislik_cm: float | None = None) -> dict:
    """Engelli rampası için en fazla eğimi ve gereken yatay uzunluğu verir (Md. 30)."""
    if yukseklik_cm <= 0:
        raise ValueError("yukseklik_cm pozitif olmalı")
    egim, oran = None, ""
    for ust, e, o in Y.RAMPA_EGIM:
        if ust is None or yukseklik_cm <= ust:
            egim, oran = e, o
            break
    assert egim is not None
    uzunluk_cm = yukseklik_cm / egim
    sonuc = {
        "yukseklik_cm": yukseklik_cm,
        "en_fazla_egim_yuzde": round(egim * 100, 1),
        "en_fazla_egim_oran": oran,
        "en_az_yatay_uzunluk_cm": round(uzunluk_cm, 1),
        "en_az_yatay_uzunluk_m": round(uzunluk_cm / 100, 2),
        "kupeste_yukseklikleri_cm": [Y.RAMPA_KUPESTE[0] * 100, Y.RAMPA_KUPESTE[1] * 100],
        "egim_tablosu": [
            {"yukseklik": "≤ 15 cm", "egim": "%8 (1:12)"},
            {"yukseklik": "16-50 cm", "egim": "%7 (1:14)"},
            {"yukseklik": "51-100 cm", "egim": "%6 (1:16)"},
            {"yukseklik": "> 100 cm", "egim": "%5 (1:20)"},
        ],
        "notlar": [
            "Eğim sınırları Md. 30'daki tablodan; küpeşte 90 cm ve 70 cm iki düzeyde.",
            "Başlangıç ve bitişte tekerlekli sandalye için yaklaşık 150×150 cm "
            "düz alan bırakılması önerilir (TS 9111 kaynaklı öneri; standarda bakın).",
            Y.UYARI,
        ],
        "kaynak": Y.KAYNAK,
    }
    if genislik_cm is not None:
        sonuc["rampa_alani_m2"] = round(uzunluk_cm * genislik_cm / 10000, 2)
    return sonuc
