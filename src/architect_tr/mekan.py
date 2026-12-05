"""Piyes ölçüleri, kat yüksekliği ve ihtiyaç programı."""

from __future__ import annotations

import unicodedata

from . import yonetmelik as Y

_ESANLAMLI = {
    "oturma": "oturma", "salon": "oturma", "oturma odasi": "oturma",
    "yatak": "yatak", "yatak odasi": "yatak", "oda": "yatak",
    "mutfak": "mutfak", "yemek pisirme": "mutfak",
    "banyo": "banyo", "dus": "banyo",
    "wc": "wc", "tuvalet": "wc", "lavabo": "wc",
    "koridor": "koridor", "hol": "koridor",
}


def _sade(s: str) -> str:
    s = s.lower().replace("ı", "i")
    s = unicodedata.normalize("NFKD", s)
    return "".join(c for c in s if not unicodedata.combining(c)).strip()


def _tur_bul(ad: str) -> str | None:
    s = _sade(ad)
    if s in _ESANLAMLI:
        return _ESANLAMLI[s]
    for anahtar, tur in _ESANLAMLI.items():
        if anahtar in s:
            return tur
    return None


def piyes_kontrol(odalar: list[dict]) -> dict:
    """Her oda için {"ad": "Yatak odası 1", "en": 2.8, "boy": 3.4} veya
    {"ad": ..., "alan": 10.5, "dar_kenar": 2.8} ver. Tür adından anlaşılır;
    istersen "tur" alanıyla (oturma/yatak/mutfak/banyo/wc/koridor) belirt.
    """
    sonuclar = []
    for oda in odalar:
        ad = str(oda.get("ad", "oda"))
        tur = oda.get("tur") or _tur_bul(ad)
        if "en" in oda and "boy" in oda:
            en, boy = float(oda["en"]), float(oda["boy"])
            dar, alan = min(en, boy), en * boy
        else:
            alan = float(oda["alan"]) if "alan" in oda else None
            dar = float(oda["dar_kenar"]) if "dar_kenar" in oda else None
        satir: dict = {"ad": ad, "tur": tur, "dar_kenar_m": dar, "alan_m2": None if alan is None else round(alan, 2)}
        if tur == "koridor":
            gen = dar
            satir["sinir"] = {"genislik_m": Y.KORIDOR_MIN}
            satir["uygun"] = None if gen is None else gen >= Y.KORIDOR_MIN - 1e-9
            if satir["uygun"] is False:
                satir["sorun"] = [f"Genişlik {gen:.2f} m < {Y.KORIDOR_MIN:.2f} m (Md. 29(3))"]
        elif tur in Y.PIYES:
            dmin, amin = Y.PIYES[tur]
            sorun = []
            if dar is not None and dar < dmin - 1e-9:
                sorun.append(f"Dar kenar {dar:.2f} m < {dmin:.2f} m")
            if alan is not None and alan < amin - 1e-9:
                sorun.append(f"Alan {alan:.2f} m² < {amin:.2f} m²")
            satir["sinir"] = {"dar_kenar_m": dmin, "alan_m2": amin}
            satir["uygun"] = not sorun
            if sorun:
                satir["sorun"] = [s + " (Md. 29)" for s in sorun]
        else:
            satir["uygun"] = None
            satir["not"] = "Yönetmelikte asgari ölçüsü tanımlı bir piyes türü değil."
        sonuclar.append(satir)
    hatalilar = [s["ad"] for s in sonuclar if s.get("uygun") is False]
    return {
        "odalar": sonuclar,
        "hepsi_uygun": not hatalilar,
        "uygun_olmayanlar": hatalilar,
        "asgari_olculer": {
            Y.PIYES_ADLARI[k]: {"dar_kenar_m": v[0], "alan_m2": v[1]} for k, v in Y.PIYES.items()
        },
        "notlar": [
            "Her bağımsız konutta en az 1 oturma, 1 yatak, 1 mutfak, 1 banyo, 1 tuvalet bulunur (Md. 5(25)).",
            Y.UYARI,
        ],
        "kaynak": Y.KAYNAK,
    }


def kat_yuksekligi_kontrol(
    bolge: str,
    kat: str,
    yukseklik_m: float,
    ic_yukseklik_m: float | None = None,
) -> dict:
    """Md. 28'e göre döşemeden döşemeye kat yüksekliğini kontrol eder.

    bolge: konut | ticaret | karma
    kat: konut için zemin/normal/en_fazla_3_katli_bina; ticaret için
         zemin/zemin_asma_katli/normal; karma için zemin/konut/konut_disi
    """
    if bolge not in Y.KAT_YUKSEKLIGI:
        raise ValueError(f"bolge şunlardan biri olmalı: {', '.join(Y.KAT_YUKSEKLIGI)}")
    tablo = Y.KAT_YUKSEKLIGI[bolge]
    if kat not in tablo:
        raise ValueError(f"{bolge} için kat şunlardan biri olmalı: {', '.join(tablo)}")
    sinir = tablo[kat]
    sonuc = {
        "bolge": bolge,
        "kat": kat,
        "yukseklik_m": yukseklik_m,
        "en_fazla_m": sinir,
        "uygun": yukseklik_m <= sinir + 1e-9,
        "tablo": Y.KAT_YUKSEKLIGI,
    }
    if ic_yukseklik_m is not None:
        sonuc["ic_yukseklik"] = {
            "verilen_m": ic_yukseklik_m,
            "en_az_m": Y.IC_YUKSEKLIK_MIN,
            "uygun": ic_yukseklik_m >= Y.IC_YUKSEKLIK_MIN - 1e-9,
        }
    sonuc["notlar"] = [
        "Kat yüksekliği döşeme üst kotundan döşeme üst kotuna ölçülür (Md. 28).",
        f"İskân edilen katlarda iç yükseklik en az {Y.IC_YUKSEKLIK_MIN} m; "
        f"banyo, tuvalet, kiler, garaj gibi yerlerde en az {Y.IC_YUKSEKLIK_ISLAK_MIN} m.",
        Y.UYARI,
    ]
    sonuc["kaynak"] = Y.KAYNAK
    return sonuc


def ihtiyac_programi(
    mekanlar: list[dict],
    sirkulasyon_orani: float = 0.25,
    duvar_orani: float = 0.10,
    hedef_brut_m2: float | None = None,
) -> dict:
    """Mekân listesinden (ad, alan, adet, grup) net ve brüt alan çıkarır.

    sirkulasyon_orani ve duvar_orani net alana eklenen paylardır; yönetmelik
    değeri değil, tasarımcı varsayımıdır (yapı türüne göre %15-%40 arası değişir).
    """
    if not mekanlar:
        raise ValueError("mekanlar boş olamaz")
    satirlar = []
    gruplar: dict[str, float] = {}
    net = 0.0
    for m in mekanlar:
        adet = int(m.get("adet", 1))
        alan = float(m["alan"])
        toplam = alan * adet
        grup = str(m.get("grup", "Genel"))
        gruplar[grup] = gruplar.get(grup, 0.0) + toplam
        net += toplam
        satirlar.append({"ad": m["ad"], "grup": grup, "birim_alan_m2": alan, "adet": adet, "toplam_m2": round(toplam, 2)})
    sirk = net * sirkulasyon_orani
    duvar = (net + sirk) * duvar_orani
    brut = net + sirk + duvar
    sonuc = {
        "mekanlar": satirlar,
        "grup_toplamlari_m2": {k: round(v, 2) for k, v in gruplar.items()},
        "grup_yuzdeleri": {k: round(100 * v / net, 1) for k, v in gruplar.items()},
        "net_alan_m2": round(net, 2),
        "sirkulasyon_m2": round(sirk, 2),
        "duvar_ve_tasiyici_m2": round(duvar, 2),
        "brut_alan_m2": round(brut, 2),
        "varsayimlar": {
            "sirkulasyon_orani": sirkulasyon_orani,
            "duvar_orani": duvar_orani,
            "aciklama": "Sirkülasyon net alana, duvar payı net+sirkülasyona eklenir. Bunlar tasarım varsayımıdır.",
        },
    }
    if hedef_brut_m2 is not None:
        fark = hedef_brut_m2 - brut
        sonuc["hedef_karsilastirma"] = {
            "hedef_brut_m2": hedef_brut_m2,
            "fark_m2": round(fark, 2),
            "durum": "sığıyor" if fark >= 0 else "taşıyor",
            "hedefe_gore_net_butce_m2": round(hedef_brut_m2 / ((1 + sirkulasyon_orani) * (1 + duvar_orani)), 2),
        }
    return sonuc
