"""Güneş konumu ve gölge boyu.

Yaklaşık güneş konumu algoritması (Astronomical Almanac'taki düşük doğruluklu
formüller). 1950-2050 arasında hata yaklaşık 0.01 dereceden azdır; gölge
etüdü için fazlasıyla yeterli. Atmosferik kırılma hesaba katılmaz.
"""

from __future__ import annotations

import math
from datetime import date, datetime, timedelta, timezone

# Bazı il merkezleri (yaklaşık, derece). Diğer yerler için enlem/boylam ver.
ILLER = {
    "adana": (37.00, 35.32), "ankara": (39.93, 32.86), "antalya": (36.90, 30.70),
    "bursa": (40.19, 29.06), "denizli": (37.78, 29.09), "diyarbakir": (37.91, 40.24),
    "erzurum": (39.90, 41.27), "eskisehir": (39.78, 30.52), "gaziantep": (37.07, 37.38),
    "istanbul": (41.01, 28.98), "izmir": (38.42, 27.14), "kayseri": (38.72, 35.49),
    "konya": (37.87, 32.48), "mersin": (36.81, 34.64), "mugla": (37.22, 28.36),
    "samsun": (41.29, 36.33), "trabzon": (41.00, 39.72), "van": (38.49, 43.38),
}

TR_SAAT_DILIMI = 3.0  # Türkiye sabit UTC+3


def _sade(s: str) -> str:
    tablo = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
    return s.translate(tablo).lower().strip()


def konum_coz(il: str | None, enlem: float | None, boylam: float | None) -> tuple[float, float, str]:
    if enlem is not None and boylam is not None:
        return enlem, boylam, f"{enlem:.4f}, {boylam:.4f}"
    if il:
        anahtar = _sade(il)
        if anahtar in ILLER:
            e, b = ILLER[anahtar]
            return e, b, il
        raise ValueError(
            f"'{il}' listede yok; enlem ve boylam ver. Listede olanlar: {', '.join(sorted(ILLER))}"
        )
    raise ValueError("il ya da enlem+boylam vermelisin")


def _gunes(dt_utc: datetime, enlem: float, boylam: float) -> tuple[float, float, float]:
    """(yükseklik açısı, azimut [kuzeyden saat yönünde], deklinasyon) derece."""
    jd = dt_utc.timestamp() / 86400.0 + 2440587.5
    n = jd - 2451545.0
    L = (280.460 + 0.9856474 * n) % 360
    g = math.radians((357.528 + 0.9856003 * n) % 360)
    lam = math.radians(L + 1.915 * math.sin(g) + 0.020 * math.sin(2 * g))
    eps = math.radians(23.439 - 0.0000004 * n)
    ra = math.atan2(math.cos(eps) * math.sin(lam), math.cos(lam))
    dec = math.asin(math.sin(eps) * math.sin(lam))
    gmst = (18.697374558 + 24.06570982441908 * n) % 24
    lst = math.radians((gmst * 15 + boylam) % 360)
    H = lst - ra
    phi = math.radians(enlem)
    alt = math.asin(math.sin(phi) * math.sin(dec) + math.cos(phi) * math.cos(dec) * math.cos(H))
    az = math.atan2(-math.sin(H), math.tan(dec) * math.cos(phi) - math.sin(phi) * math.cos(H))
    return math.degrees(alt), math.degrees(az) % 360, math.degrees(dec)


_YONLER = ["K", "KKD", "KD", "DKD", "D", "DGD", "GD", "GGD", "G", "GGB", "GB", "BGB", "B", "BKB", "KB", "KKB"]


def _yon(az: float) -> str:
    return _YONLER[int((az + 11.25) % 360 // 22.5)]


def gunes_konumu(
    tarih: str,
    saat: str = "12:00",
    il: str | None = None,
    enlem: float | None = None,
    boylam: float | None = None,
    nesne_yuksekligi_m: float | None = None,
    utc_farki: float = TR_SAAT_DILIMI,
) -> dict:
    """Verilen yer ve yerel saatte güneşin yükseklik açısı, azimutu ve gölge boyu."""
    e, b, yer = konum_coz(il, enlem, boylam)
    yerel = datetime.fromisoformat(f"{tarih}T{saat}")
    dt = (yerel - timedelta(hours=utc_farki)).replace(tzinfo=timezone.utc)
    alt, az, dec = _gunes(dt, e, b)
    sonuc = {
        "yer": yer,
        "enlem": e,
        "boylam": b,
        "yerel_zaman": yerel.strftime("%Y-%m-%d %H:%M"),
        "gunes_yukseklik_acisi_derece": round(alt, 2),
        "gunes_azimutu_derece": round(az, 2),
        "gunes_yonu": _yon(az),
        "golge_yonu_derece": round((az + 180) % 360, 2),
        "golge_yonu": _yon((az + 180) % 360),
        "gunes_ufkun_ustunde": alt > 0,
    }
    if alt > 0:
        oran = 1 / math.tan(math.radians(alt))
        sonuc["golge_orani"] = round(oran, 3)
        if nesne_yuksekligi_m is not None:
            sonuc["nesne_yuksekligi_m"] = nesne_yuksekligi_m
            sonuc["golge_boyu_m"] = round(nesne_yuksekligi_m * oran, 2)
    sonuc["not"] = "Azimut kuzeyden saat yönünde ölçülür (90 = doğu, 180 = güney)."
    return sonuc


def gun_boyu_golge(
    tarih: str,
    il: str | None = None,
    enlem: float | None = None,
    boylam: float | None = None,
    nesne_yuksekligi_m: float = 10.0,
    adim_dakika: int = 60,
    utc_farki: float = TR_SAAT_DILIMI,
) -> dict:
    """Bir gün boyunca saat saat güneş açısı ve gölge boyu; doğuş/batış ve öğle zamanı."""
    e, b, yer = konum_coz(il, enlem, boylam)
    gun = date.fromisoformat(tarih)
    bas = datetime(gun.year, gun.month, gun.day)

    def alt_at(dk: float) -> tuple[float, float]:
        yerel = bas + timedelta(minutes=dk)
        dt = (yerel - timedelta(hours=utc_farki)).replace(tzinfo=timezone.utc)
        a, z, _ = _gunes(dt, e, b)
        return a, z

    # dakikalık tarama ile doğuş/batış (merkez ufukta, kırılmasız) ve en yüksek an
    dogus = batis = None
    en_yuksek = (-90.0, 0)
    onceki = alt_at(0)[0]
    for dk in range(1, 24 * 60 + 1):
        a = alt_at(dk)[0]
        if onceki <= 0 < a and dogus is None:
            dogus = dk
        if onceki > 0 >= a:
            batis = dk
        if a > en_yuksek[0]:
            en_yuksek = (a, dk)
        onceki = a

    def hhmm(dk: int | None) -> str | None:
        return None if dk is None else f"{dk // 60:02d}:{dk % 60:02d}"

    satirlar = []
    for dk in range(0, 24 * 60, adim_dakika):
        a, z = alt_at(dk)
        if a <= 0:
            continue
        oran = 1 / math.tan(math.radians(a))
        satirlar.append({
            "saat": hhmm(dk),
            "yukseklik_acisi": round(a, 1),
            "azimut": round(z, 1),
            "golge_yonu": _yon((z + 180) % 360),
            "golge_boyu_m": round(nesne_yuksekligi_m * oran, 2),
        })
    return {
        "yer": yer,
        "tarih": tarih,
        "nesne_yuksekligi_m": nesne_yuksekligi_m,
        "gun_dogumu": hhmm(dogus),
        "gun_batimi": hhmm(batis),
        "gunes_ogle_saati": hhmm(en_yuksek[1]),
        "ogle_yukseklik_acisi": round(en_yuksek[0], 2),
        "ogle_golge_boyu_m": round(nesne_yuksekligi_m / math.tan(math.radians(en_yuksek[0])), 2)
        if en_yuksek[0] > 0 else None,
        "saatlik": satirlar,
        "not": "Doğuş/batış güneş merkezinin ufka değdiği an; kırılma yok, resmi saatlerden birkaç dakika sapabilir.",
    }


def kritik_gunler(
    il: str | None = None,
    enlem: float | None = None,
    boylam: float | None = None,
    nesne_yuksekligi_m: float = 10.0,
    yil: int | None = None,
) -> dict:
    """21 Haziran, 21 Mart/23 Eylül ve 21 Aralık için öğle açısı ve gölge boyları."""
    yil = yil or datetime.now().year
    gunler = {
        "yaz_gundonumu": f"{yil}-06-21",
        "ilkbahar_esitligi": f"{yil}-03-20",
        "sonbahar_esitligi": f"{yil}-09-23",
        "kis_gundonumu": f"{yil}-12-21",
    }
    sonuc = {}
    for ad, t in gunler.items():
        g = gun_boyu_golge(t, il, enlem, boylam, nesne_yuksekligi_m, adim_dakika=180)
        sonuc[ad] = {
            "tarih": t,
            "gun_dogumu": g["gun_dogumu"],
            "gun_batimi": g["gun_batimi"],
            "ogle_saati": g["gunes_ogle_saati"],
            "ogle_yukseklik_acisi": g["ogle_yukseklik_acisi"],
            "ogle_golge_boyu_m": g["ogle_golge_boyu_m"],
            "golge_09_00": next((s for s in g["saatlik"] if s["saat"] == "09:00"), None),
            "golge_15_00": next((s for s in g["saatlik"] if s["saat"] == "15:00"), None),
        }
    e, b, yer = konum_coz(il, enlem, boylam)
    return {"yer": yer, "nesne_yuksekligi_m": nesne_yuksekligi_m, "gunler": sonuc,
            "not": "Kış gündönümü öğle gölgesi, komşu binaya güneş erişimi için en kötü durumdur."}
