"""Emsal (KAKS), TAKS ve bahçe mesafesi hesapları."""

from __future__ import annotations

import math

from . import yonetmelik as Y


def _r(x: float, n: int = 2) -> float:
    return round(x + 0.0, n)


def bahce_mesafeleri(kat_sayisi: int) -> dict:
    """Md. 23(1): ön 5 m, yan ve arka 3 m; 4 kattan sonraki her kat için yan ve arka +0.50 m."""
    if kat_sayisi < 1:
        raise ValueError("kat_sayisi en az 1 olmalı")
    ek = max(0, kat_sayisi - Y.BAHCE_KAT_ESIGI) * Y.BAHCE_KAT_ARTISI
    return {
        "kat_sayisi": kat_sayisi,
        "on_bahce_m": Y.ON_BAHCE,
        "yan_bahce_m": _r(Y.YAN_BAHCE + ek),
        "arka_bahce_m": _r(Y.ARKA_BAHCE + ek),
        "aciklama": (
            f"{Y.BAHCE_KAT_ESIGI} kattan sonraki her kat için yan ve arka bahçeye "
            f"{Y.BAHCE_KAT_ARTISI:.2f} m eklenir (Md. 23)."
        ),
    }


def emsal_hesapla(
    parsel_alani: float,
    kaks: float,
    taks: float | None = None,
    onerilen_taban_alani: float | None = None,
    onerilen_toplam_alan: float | None = None,
    emsal_harici_alan: float | None = None,
) -> dict:
    """Parsel alanı, KAKS (emsal) ve TAKS'tan yapılaşma sınırlarını hesaplar.

    İsteğe bağlı olarak önerilen taban alanı, emsale esas toplam alan ve emsal
    harici alanı sınırlarla karşılaştırır.
    """
    if parsel_alani <= 0:
        raise ValueError("parsel_alani pozitif olmalı")
    if kaks <= 0:
        raise ValueError("kaks pozitif olmalı")

    notlar: list[str] = []
    taks_kaynak = "plan"
    if taks is None:
        taks = Y.TAKS_VARSAYILAN_UST
        taks_kaynak = "varsayılan"
        notlar.append(
            "TAKS verilmedi; plan aksini söylemiyorsa ayrık/blok nizam için "
            "üst sınır 0.40 kullanıldı (Md. 5(6))."
        )
    if not 0 < taks <= 1:
        raise ValueError("taks 0 ile 1 arasında olmalı")

    taban_max = parsel_alani * taks
    emsale_esas_max = parsel_alani * kaks
    emsal_harici_max = emsale_esas_max * Y.EMSAL_HARICI_ORAN
    kat_esdegeri = kaks / taks

    sonuc: dict = {
        "parsel_alani_m2": _r(parsel_alani),
        "taks": taks,
        "taks_kaynagi": taks_kaynak,
        "kaks_emsal": kaks,
        "en_fazla_taban_alani_m2": _r(taban_max),
        "en_fazla_emsale_esas_alan_m2": _r(emsale_esas_max),
        "en_fazla_emsal_harici_alan_m2": _r(emsal_harici_max),
        "tabani_tam_kullanirsan_kat_sayisi": _r(kat_esdegeri, 2),
        "tam_kat_sayisi": math.floor(kat_esdegeri + 1e-9),
    }

    kontrol: dict = {}
    if onerilen_taban_alani is not None:
        kontrol["taban_alani"] = {
            "onerilen_m2": onerilen_taban_alani,
            "sinir_m2": _r(taban_max),
            "uygun": onerilen_taban_alani <= taban_max + 1e-9,
            "gerceklesen_taks": _r(onerilen_taban_alani / parsel_alani, 3),
        }
    if onerilen_toplam_alan is not None:
        kontrol["emsale_esas_alan"] = {
            "onerilen_m2": onerilen_toplam_alan,
            "sinir_m2": _r(emsale_esas_max),
            "uygun": onerilen_toplam_alan <= emsale_esas_max + 1e-9,
            "gerceklesen_kaks": _r(onerilen_toplam_alan / parsel_alani, 3),
            "kalan_m2": _r(emsale_esas_max - onerilen_toplam_alan),
        }
        if onerilen_taban_alani:
            kontrol["emsale_esas_alan"]["kat_sayisi_esdegeri"] = _r(
                onerilen_toplam_alan / onerilen_taban_alani, 2
            )
    if emsal_harici_alan is not None:
        kontrol["emsal_harici_alan"] = {
            "onerilen_m2": emsal_harici_alan,
            "sinir_m2": _r(emsal_harici_max),
            "uygun": emsal_harici_alan <= emsal_harici_max + 1e-9,
        }
    if kontrol:
        sonuc["kontrol"] = kontrol

    sonuc["notlar"] = notlar + [
        "Emsal harici alanların toplamı emsale esas alanın %30'unu aşamaz (Md. 5(8)).",
        Y.UYARI,
    ]
    sonuc["kaynak"] = Y.KAYNAK
    return sonuc
