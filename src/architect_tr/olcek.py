"""Ölçek dönüşümleri, pafta boyutu ve maket malzeme kalınlıkları."""

from __future__ import annotations

KAGITLAR_MM = {
    "A4": (210, 297), "A3": (297, 420), "A2": (420, 594),
    "A1": (594, 841), "A0": (841, 1189),
}

YAYGIN_OLCEKLER = [1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 5000]


def olcek_cevir(deger: float, olcek: int, yon: str = "gercekten_cizime", birim: str = "m") -> dict:
    """Gerçek ölçüyü çizim/maket ölçüsüne (ya da tersine) çevirir.

    yon: gercekten_cizime | cizimden_gercege
    birim: gerçek ölçünün birimi (m, cm, mm)
    """
    carpan = {"m": 1000.0, "cm": 10.0, "mm": 1.0}
    if birim not in carpan:
        raise ValueError("birim m, cm ya da mm olmalı")
    if olcek <= 0:
        raise ValueError("olcek pozitif olmalı (1/50 için 50 yaz)")
    if yon == "gercekten_cizime":
        gercek_mm = deger * carpan[birim]
        cizim_mm = gercek_mm / olcek
    elif yon == "cizimden_gercege":
        cizim_mm = deger  # çizimdeki ölçü mm kabul edilir
        gercek_mm = cizim_mm * olcek
    else:
        raise ValueError("yon gercekten_cizime ya da cizimden_gercege olmalı")
    return {
        "olcek": f"1/{olcek}",
        "gercek": {"mm": round(gercek_mm, 3), "cm": round(gercek_mm / 10, 3), "m": round(gercek_mm / 1000, 4)},
        "cizim": {"mm": round(cizim_mm, 3), "cm": round(cizim_mm / 10, 3)},
        "not": "cizimden_gercege yönünde girilen değer milimetre kabul edilir.",
    }


def pafta_sec(en_m: float, boy_m: float, olcek: int, kenar_boslugu_mm: float = 20.0) -> dict:
    """Verilen ölçekte çizimin hangi kağıda sığdığını ve kağıda göre en büyük ölçeği bulur."""
    w = en_m * 1000 / olcek
    h = boy_m * 1000 / olcek
    sonuc = []
    for ad, (kw, kh) in KAGITLAR_MM.items():
        kw2, kh2 = kw - 2 * kenar_boslugu_mm, kh - 2 * kenar_boslugu_mm
        dik = w <= kw2 and h <= kh2
        yatay = w <= kh2 and h <= kw2
        # bu kağıda sığan en büyük yaygın ölçek (en küçük payda)
        sigan = None
        for o in YAYGIN_OLCEKLER:
            ww, hh = en_m * 1000 / o, boy_m * 1000 / o
            if (ww <= kw2 and hh <= kh2) or (ww <= kh2 and hh <= kw2):
                sigan = o
                break
        sonuc.append({
            "kagit": ad,
            "boyut_mm": f"{kw}×{kh}",
            "sigar": dik or yatay,
            "yerlesim": "dikey" if dik else ("yatay" if yatay else None),
            "bu_kagida_sigan_en_buyuk_olcek": f"1/{sigan}" if sigan else None,
        })
    ilk = next((s["kagit"] for s in sonuc if s["sigar"]), None)
    return {
        "cizim_boyutu_mm": {"en": round(w, 1), "boy": round(h, 1)},
        "olcek": f"1/{olcek}",
        "kenar_boslugu_mm": kenar_boslugu_mm,
        "en_kucuk_uygun_kagit": ilk,
        "kagitlar": sonuc,
    }


def maket_malzeme(olcek: int, gercek_kalinliklar_cm: dict[str, float] | None = None) -> dict:
    """Gerçek eleman kalınlıklarının maketteki karşılığını ve yakın plaka kalınlığını verir."""
    plakalar_mm = [0.5, 1, 1.5, 2, 3, 4, 5, 6, 8, 10]
    varsayilan = {
        "dış duvar": 25, "iç duvar": 13.5, "betonarme perde": 25, "döşeme": 15,
        "kolon (kenar)": 40, "kiriş yüksekliği": 50, "insan boyu": 175, "kapı yüksekliği": 210,
    }
    kal = gercek_kalinliklar_cm or varsayilan
    satirlar = []
    for ad, cm in kal.items():
        mm = cm * 10 / olcek
        yakin = min(plakalar_mm, key=lambda p: abs(p - mm))
        satirlar.append({
            "eleman": ad,
            "gercek_cm": cm,
            "makette_mm": round(mm, 2),
            "en_yakin_plaka_mm": yakin,
            "sapma_mm": round(yakin - mm, 2),
        })
    return {
        "olcek": f"1/{olcek}",
        "elemanlar": satirlar,
        "not": "Plaka kalınlıkları piyasada yaygın MDF/mukavva/balsa/pleksi kalınlıklarıdır; tedarikçine göre değişir.",
    }
