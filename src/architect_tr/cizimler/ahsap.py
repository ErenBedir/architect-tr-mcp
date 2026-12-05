"""Ahşap sistem çizimleri: döşeme kirişlemesi, karkas (platform) duvar, çatı makası."""

from __future__ import annotations

import math

from shapely.geometry import LineString, box
from shapely.ops import unary_union

from ..cizim import Cizim
from .. import tasiyici as ts


def _uye(c: Cizim, p1, p2, kalinlik: float) -> None:
    c.alan(LineString([p1, p2]).buffer(kalinlik / 2, cap_style="flat"), "AHSAP")


def ahsap_doseme_ciz(en_m: float, boy_m: float, aralik_m: float = 0.50, malzeme: str = "masif",
                     olcek: int = 50) -> tuple[Cizim, dict]:
    """Dikdörtgen bir alanı kısa doğrultuda geçen döşeme kirişleri: plan + kesit."""
    kisa, uzun = min(en_m, boy_m), max(en_m, boy_m)
    ob = ts.ahsap_on_boyut("kiris", kisa, aralik_m, malzeme)
    if "kesit_cm" in ob:
        b, h = ob["kesit_cm"]["genislik"] / 100, ob["kesit_cm"]["yukseklik"] / 100
    else:
        b, h = ob["kesit_m"]["genislik"], ob["kesit_m"]["yukseklik"]
    c = Cizim(f"Ahşap döşeme kirişlemesi {en_m:.2f}×{boy_m:.2f} m", olcek)
    # kirişler y doğrultusunda kısa açıklığı geçer (en_m kısa ise x boyunca dizilir)
    yatay_dizilim = en_m >= boy_m  # kirişler x boyunca sıralanır, y boyunca uzanır
    L_dizi = en_m if yatay_dizilim else boy_m
    n = max(2, math.ceil(L_dizi / aralik_m) + 1)
    konumlar = [b / 2 + i * (L_dizi - b) / (n - 1) for i in range(n)]
    for p in konumlar:
        if yatay_dizilim:
            c.alan(box(p - b / 2, 0, p + b / 2, boy_m), "AHSAP")
        else:
            c.alan(box(0, p - b / 2, en_m, p + b / 2), "AHSAP")
    # kenar (bant) kirişleri ve ara kuşaklar
    if yatay_dizilim:
        c.alan(box(0, -b, en_m, 0), "AHSAP"); c.alan(box(0, boy_m, en_m, boy_m + b), "AHSAP")
        if kisa > 3.0:
            for i in range(len(konumlar) - 1):
                _uye(c, (konumlar[i] + b / 2, boy_m / 2), (konumlar[i + 1] - b / 2, boy_m / 2), b)
    else:
        c.alan(box(-b, 0, 0, boy_m), "AHSAP"); c.alan(box(en_m, 0, en_m + b, boy_m), "AHSAP")
        if kisa > 3.0:
            for i in range(len(konumlar) - 1):
                _uye(c, (en_m / 2, konumlar[i] + b / 2), (en_m / 2, konumlar[i + 1] - b / 2), b)
    c.polyline([(0, 0), (en_m, 0), (en_m, boy_m), (0, boy_m)], "YARDIMCI", kapali=True, kesikli=True)
    a = c.yh(8)
    c.olcu((0, 0), (en_m, 0), -a * 1.5)
    c.olcu((0, boy_m), (0, 0), -a * 1.5)
    if len(konumlar) > 1:
        if yatay_dizilim:
            c.olcu((konumlar[0], boy_m + b), (konumlar[1], boy_m + b), a, metin=f"{(konumlar[1] - konumlar[0]) * 100:.0f}")
        else:
            c.olcu((en_m + b, konumlar[1]), (en_m + b, konumlar[0]), a, metin=f"{(konumlar[1] - konumlar[0]) * 100:.0f}")
    # kesit detayı 1/10
    s = max(1.0, olcek / 10)
    d = Cizim('detay', int(round(olcek / s)))
    ox, oy = 0.0, 0.0
    W = 3 * aralik_m
    for i in range(4):
        d.alan(box(ox + i * aralik_m - b / 2, oy, ox + i * aralik_m + b / 2, oy + h), "AHSAP")
    d.alan(box(ox - b, oy + h, ox + W + b, oy + h + 0.022), "AHSAP")
    d.dikdortgen(ox - b, oy + h + 0.022, W + 2 * b, 0.05, "YARDIMCI")
    d.dikdortgen(ox - b, oy - 0.0125, W + 2 * b, 0.0125, "YARDIMCI")
    d.yazi((ox + W + b + d.yh(2), oy + h + 0.06), "parke / şap", d.yh(2), hiza="sol")
    d.yazi((ox + W + b + d.yh(2), oy + h + 0.011), "OSB 22 mm", d.yh(2), hiza="sol")
    d.yazi((ox + W + b + d.yh(2), oy + h / 2), "kiriş arası yalıtım", d.yh(2), hiza="sol")
    d.yazi((ox + W + b + d.yh(2), oy - 0.006), "alçı levha", d.yh(2), hiza="sol")
    d.olcu((ox + aralik_m * 3 + b / 2, oy + h), (ox + aralik_m * 3 + b / 2, oy), -d.yh(4), metin=f"{h * 100:.0f}")
    d.olcu((ox - b / 2, oy), (ox + b / 2, oy), -d.yh(5), metin=f"{b * 100:.0f}")
    d.yazi((ox + W / 2, oy + h + d.yh(12)), f"DÖŞEME KESİTİ 1/{d.olcek}", d.yh(3.5))
    dx0, dy0, _, _ = d.sinirlar()
    c.yerlestir(d, en_m + a * 3 - dx0 * s, boy_m / 2 - dy0 * s, s)
    c.antet()
    return c, {"on_boyut": ob, "kiris_sayisi": n, "kiris_aks_araligi_m": round((L_dizi - b) / (n - 1), 3),
               "toplam_kiris_boyu_m": round(n * (boy_m if yatay_dizilim else en_m), 2)}


def karkas_duvar_ciz(uzunluk_m: float, yukseklik_m: float = 2.70, dikme_araligi_m: float = 0.60,
                     dikme_cm: tuple[float, float] = (5, 15), bosluklar: list[dict] | None = None,
                     olcek: int = 50) -> tuple[Cizim, dict]:
    """Platform çerçeve duvar görünüşü. bosluklar: [{"x": 1.2, "en": 1.0, "alt": 0.9, "yukseklik": 1.4}] (x: sol kenar)."""
    t = dikme_cm[0] / 100
    c = Cizim(f"Ahşap karkas duvar görünüşü L={uzunluk_m:.2f} m", olcek)
    uyeler = [box(0, 0, uzunluk_m, t), box(0, yukseklik_m - 2 * t, uzunluk_m, yukseklik_m)]
    c.cizgi((0, yukseklik_m - t), (uzunluk_m, yukseklik_m - t), "AHSAP")
    bos = bosluklar or []
    dikmeler = []
    n = int(uzunluk_m // dikme_araligi_m)
    for i in range(n + 1):
        x = i * dikme_araligi_m
        dikmeler.append(min(max(x, t / 2), uzunluk_m - t / 2))
    if dikmeler[-1] < uzunluk_m - t / 2 - 1e-6:
        dikmeler.append(uzunluk_m - t / 2)
    lentolar = []
    for bs in bos:
        x0, en, alt, yk = bs["x"], bs["en"], bs.get("alt", 0.0), bs["yukseklik"]
        x1 = x0 + en
        lh = max(0.15, math.ceil((en / 10 + 0.05) * 20) / 20)
        ust = alt + yk
        dikmeler = [d for d in dikmeler if not (x0 - t < d < x1 + t)]
        uyeler += [box(x0 - 2 * t, t, x0 - t, yukseklik_m - 2 * t), box(x1 + t, t, x1 + 2 * t, yukseklik_m - 2 * t),  # ana dikmeler
                   box(x0 - t, t, x0, ust), box(x1, t, x1 + t, ust),  # taşıyıcı (jack) dikmeler
                   box(x0 - t, ust, x1 + t, ust + lh)]  # lento
        lentolar.append({"en": en, "lento_yuksekligi_cm": round(lh * 100)})
        if alt > 0:
            uyeler.append(box(x0, alt - t, x1, alt))  # denizlik altı başlık
            for d in [d for d in [i * dikme_araligi_m for i in range(n + 1)] if x0 < d < x1]:
                uyeler.append(box(d - t / 2, t, d + t / 2, alt - t))
        for d in [d for d in [i * dikme_araligi_m for i in range(n + 1)] if x0 < d < x1]:
            if ust + lh < yukseklik_m - 2 * t:
                uyeler.append(box(d - t / 2, ust + lh, d + t / 2, yukseklik_m - 2 * t))
        c.polyline([(x0, alt), (x1, alt), (x1, ust), (x0, ust)], "PENCERE" if alt > 0 else "KAPI", kapali=True)
        c.cizgi((x0, alt), (x1, ust), "YARDIMCI"); c.cizgi((x1, alt), (x0, ust), "YARDIMCI")
    for d in dikmeler:
        uyeler.append(box(d - t / 2, t, d + t / 2, yukseklik_m - 2 * t))
    # kuşak (yangın/burkulma kesmesi) orta yükseklikte, boşluk dışında
    ky = yukseklik_m / 2
    sirali = sorted(set(round(d, 4) for d in dikmeler))
    for a, b in zip(sirali, sirali[1:]):
        if b - a <= dikme_araligi_m + 1e-6 and not any(bs["x"] - 2 * t < (a + b) / 2 < bs["x"] + bs["en"] + 2 * t for bs in bos):
            uyeler.append(box(a + t / 2, ky - t / 2, b - t / 2, ky + t / 2))
    c.alan(unary_union(uyeler), "AHSAP")
    a = c.yh(8)
    c.olcu((0, 0), (uzunluk_m, 0), -a * 1.6)
    c.olcu((uzunluk_m, yukseklik_m), (uzunluk_m, 0), a)
    c.olcu((0, yukseklik_m), (dikme_araligi_m, yukseklik_m), a, metin=f"{dikme_araligi_m * 100:.0f}")
    c.yazi((uzunluk_m / 2, -a * 2.8), f"dikme {dikme_cm[0]:.0f}×{dikme_cm[1]:.0f} cm, aks {dikme_araligi_m * 100:.0f} cm · alt başlık tek, üst başlık çift · dış yüz OSB perdeleme",
           c.yh(2.4))
    c.antet()
    return c, {"dikme_sayisi": len(sirali), "lentolar": lentolar, "on_boyut": ts.ahsap_on_boyut("karkas_dikme", aralik_m=dikme_araligi_m)}


def cati_makasi_ciz(aciklik_m: float, egim_derece: float = 30, sacak_m: float = 0.50,
                    uye_m: float = 0.05, uye_yuksekligi_m: float = 0.15, olcek: int = 50) -> tuple[Cizim, dict]:
    """Ahşap çatı makası görünüşü. Açıklığa göre babalı (≤8 m) ya da W/Fink (>8 m)."""
    ob = ts.ahsap_on_boyut("makas", aciklik_m)
    L = aciklik_m
    H = L / 2 * math.tan(math.radians(egim_derece))
    d = uye_yuksekligi_m
    c = Cizim(f"Ahşap çatı makası, açıklık {L:.2f} m, eğim {egim_derece:.0f}°", olcek)
    tepe = (L / 2, H)
    dx = sacak_m
    dy = sacak_m * math.tan(math.radians(egim_derece))
    uyeler = [LineString([(-dx, -dy), tepe]).buffer(d / 2, cap_style="flat"),
              LineString([tepe, (L + dx, -dy)]).buffer(d / 2, cap_style="flat"),
              LineString([(0, 0), (L, 0)]).buffer(d / 2, cap_style="flat")]
    def ust(x):
        return (x, (x if x <= L / 2 else L - x) * math.tan(math.radians(egim_derece)))
    if L <= 8:
        govde = [((L / 2, 0), tepe), ((L / 2, 0), ust(L / 4)), ((L / 2, 0), ust(3 * L / 4))]
        tip = "babalı makas"
    else:
        govde = [((L / 3, 0), ust(L / 4)), ((L / 3, 0), tepe), ((2 * L / 3, 0), tepe), ((2 * L / 3, 0), ust(3 * L / 4))]
        tip = "W (Fink) makas"
    for p1, p2 in govde:
        uyeler.append(LineString([p1, p2]).buffer(d * 0.4, cap_style="flat"))
    c.alan(unary_union(uyeler), "AHSAP")
    for x in (0, L):
        c.alan(box(x - 0.15, -d / 2 - 0.25, x + 0.15, -d / 2), "BETONARME")
    a = c.yh(8)
    c.olcu((0, -d / 2 - 0.25), (L, -d / 2 - 0.25), -a)
    c.olcu((L + dx + 0.3, H), (L + dx + 0.3, 0), a * 0.6)
    c.yazi((L / 2, H + c.yh(8)), f"{tip} · üst başlık eğimi {egim_derece:.0f}° · makas aralığı {ob['makas_araligi_m']}", c.yh(2.4))
    c.yazi((L / 2, -a * 2.2), "mesnetler: hatıl/duvar üstü taban tahtası · birleşimler: dişli plaka ya da bulonlu levha", c.yh(2.2))
    c.antet()
    return c, {"tip": tip, "makas_yuksekligi_m": round(H, 2), "ust_baslik_boyu_m": round(math.hypot(L / 2 + dx, H + dy), 2),
               "on_boyut": ob}
