"""Yapı kesiti, temel planı/detayı ve merdiven çizimleri."""

from __future__ import annotations

import math

from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union

from ..cizim import Cizim
from .. import merdiven as mrd
from .. import tasiyici as ts


def _kumulatif(araliklar: list[float]) -> list[float]:
    xs = [0.0]
    for a in araliklar:
        xs.append(xs[-1] + float(a))
    return xs


def _zemin_taramasi(c: Cizim, x0: float, x1: float, y: float, haric: list[tuple[float, float]] | None = None) -> None:
    c.cizgi((x0, y), (x1, y), "ZEMIN")
    s = c.yh(3)
    x = x0
    while x < x1 - s:
        if not any(a - s <= x <= b for a, b in (haric or [])):
            c.cizgi((x, y), (x + s * 0.7, y - s * 0.7), "ZEMIN")
        x += s * 1.5


# =================================================================== temel
def _kazik_duzeni(n: int, aralik: float) -> list[tuple[float, float]]:
    a = aralik / 2
    return {
        1: [(0, 0)], 2: [(-a, 0), (a, 0)], 4: [(-a, -a), (a, -a), (a, a), (-a, a)],
        5: [(-a, -a), (a, -a), (a, a), (-a, a), (0, 0)],
        6: [(-2 * a, -a), (0, -a), (2 * a, -a), (-2 * a, a), (0, a), (2 * a, a)],
    }.get(n, [(-a, -a), (a, -a), (a, a), (-a, a)])


def temel_ciz(
    tur: str,
    aks_x: list[float],
    aks_y: list[float],
    kolon_m: float = 0.40,
    kat_sayisi: int = 4,
    zemin_emniyet_kpa: float = 200,
    kolon_yuku_kn: float | None = None,
    olcek: int = 100,
    baslik: str | None = None,
) -> tuple[Cizim, dict]:
    """aks_x / aks_y: aks aralıkları (m), örn. [5, 5, 4]. tur: tekil | surekli | radye | kazikli"""
    xs, ys = _kumulatif(aks_x), _kumulatif(aks_y)
    aks_ort = max(sum(aks_x) / len(aks_x), sum(aks_y) / len(aks_y))
    if kolon_yuku_kn is None:
        kolon_yuku_kn = aks_ort ** 2 * kat_sayisi * 12.0
    ob = ts.temel_on_boyut(tur, kolon_yuku_kn, zemin_emniyet_kpa, kolon_m, aks_ort, kat_sayisi)
    c = Cizim(baslik or f"Temel planı ({tur})", olcek)
    k = kolon_m / 2
    temel = []
    kirisler = []

    if tur == "tekil":
        B = ob["taban_m"]["en"]
        bk = ob["bag_kirisi_m"]["genislik"] / 2
        for x in xs:
            for y in ys:
                temel.append(box(x - B / 2, y - B / 2, x + B / 2, y + B / 2))
        for y in ys:
            kirisler.append(box(xs[0], y - bk, xs[-1], y + bk))
        for x in xs:
            kirisler.append(box(x - bk, ys[0], x + bk, ys[-1]))
        c.alan(unary_union(kirisler).difference(unary_union(temel)), "BETONARME")
        c.alan(unary_union(temel), "TEMEL")
    elif tur == "surekli":
        b = ob["taban_genisligi_m"] / 2
        bw = ob["temel_kirisi_genisligi_m"] / 2
        for y in ys:
            temel.append(box(xs[0] - b, y - b, xs[-1] + b, y + b))
            kirisler.append(LineString([(xs[0] - b, y - bw), (xs[-1] + b, y - bw)]))
            kirisler.append(LineString([(xs[0] - b, y + bw), (xs[-1] + b, y + bw)]))
        for x in xs:
            temel.append(box(x - b, ys[0] - b, x + b, ys[-1] + b))
            kirisler.append(LineString([(x - bw, ys[0] - b), (x - bw, ys[-1] + b)]))
            kirisler.append(LineString([(x + bw, ys[0] - b), (x + bw, ys[-1] + b)]))
        c.alan(unary_union(temel), "TEMEL")
        for ln in kirisler:
            (a, b2) = list(ln.coords)
            c.cizgi(a, b2, "KIRIS", kesikli=True)
    elif tur in ("radye", "kazikli"):
        t = ob.get("tasma_m", ob.get("kenar_mesafesi_m", 0.5) + 0.3)
        c.alan(box(xs[0] - t, ys[0] - t, xs[-1] + t, ys[-1] + t), "TEMEL")
        if tur == "kazikli":
            D = ob["kazik_capi_m"]
            for x in xs:
                for y in ys:
                    for dx, dy in _kazik_duzeni(ob["kolon_basina_kazik"], ob["kazik_aks_araligi_m"]):
                        c.daire((x + dx, y + dy), D / 2, "KAZIK")
                        c.cizgi((x + dx - D * 0.3, y + dy), (x + dx + D * 0.3, y + dy), "KAZIK")
                        c.cizgi((x + dx, y + dy - D * 0.3), (x + dx, y + dy + D * 0.3), "KAZIK")
    else:
        raise ValueError("tur: tekil | surekli | radye | kazikli")

    for x in xs:
        for y in ys:
            c.alan(box(x - k, y - k, x + k, y + k), "KOLON")
    a = c.yh(8)
    x0, x1, y0, y1 = xs[0], xs[-1], ys[0], ys[-1]
    disa = max(1.0, ob.get("taban_m", {}).get("en", 1.0) / 2 + 0.3)
    for i, x in enumerate(xs):
        c.aks((x, y1 + disa + a * 1.5), (x, y0 - disa), str(i + 1))
    for j, y in enumerate(ys):
        c.aks((x0 - disa - a * 1.5, y), (x1 + disa, y), chr(65 + j))
    c.zincir_olcu(xs, y0 - disa, True, -a * 0.6)
    c.zincir_olcu(ys, x0 - disa, False, -a * 0.6)

    # ---- tipik kesit, planın sağına, 1/25 detay ölçeğinde
    s = max(1.0, olcek / 25)
    d = Cizim("detay", int(round(olcek / s)))
    _temel_kesiti(d, tur, ob, kolon_m, 0, 0)
    dx0, dy0, dx1, dy1 = d.sinirlar()
    c.yerlestir(d, x1 + disa + a * 3 - dx0 * s, y0 - dy0 * s, s)
    c.yazi((x1 + disa + a * 3 + (dx1 - dx0) * s / 2, y0 - a * 1.2), f"detay ölçeği 1/{int(round(olcek / s))}", c.yh(2.2))
    c.antet()
    ozet = {"on_boyut": ob, "aks_sayisi": [len(xs), len(ys)], "kolon_sayisi": len(xs) * len(ys)}
    return c, ozet


def _temel_kesiti(c: Cizim, tur: str, ob: dict, kolon: float, ox: float, oy: float) -> None:
    grob = 0.10
    if tur == "tekil":
        B, h = ob["taban_m"]["en"], ob["yukseklik_m"]
        w = B
        govde = box(ox - B / 2, oy, ox + B / 2, oy + h)
        etiket = f"Tekil temel {B:.2f}×{B:.2f}, h={h:.2f} m · bağ kirişi 30/50"
        ust = h
    elif tur == "surekli":
        b, hk, bw, tp = ob["taban_genisligi_m"], ob["temel_kirisi_yuksekligi_m"], ob["temel_kirisi_genisligi_m"], ob["taban_plagi_kalinligi_m"]
        w = b
        govde = unary_union([box(ox - b / 2, oy, ox + b / 2, oy + tp), box(ox - bw / 2, oy, ox + bw / 2, oy + hk)])
        etiket = f"Sürekli temel b={b:.2f}, kiriş {bw:.2f}/{hk:.2f}, plak {tp:.2f} m"
        ust = hk
    else:
        h = ob.get("plak_kalinligi_m", ob.get("baslik_kalinligi_m"))
        w = 3.0
        govde = box(ox - w / 2, oy, ox + w / 2, oy + h)
        etiket = (f"Radye h={h:.2f} m" if tur == "radye"
                  else f"Kazık başlığı h={h:.2f} m · Ø{ob['kazik_capi_m'] * 100:.0f} kazık, aks {ob['kazik_aks_araligi_m']:.2f} m")
        ust = h
        if tur == "kazikli":
            D = ob["kazik_capi_m"]
            for dx in (-ob["kazik_aks_araligi_m"] / 2, ob["kazik_aks_araligi_m"] / 2):
                c.alan(box(ox + dx - D / 2, oy - 1.6, ox + dx + D / 2, oy - grob), "KAZIK")
                c.cizgi((ox + dx - D / 2 - 0.1, oy - 1.55), (ox + dx + D / 2 + 0.1, oy - 1.65), "YARDIMCI")
                c.yazi((ox + dx, oy - 1.8), "kazık boyu zemin etüdüne göre", c.yh(1.8))
    c.alan(box(ox - w / 2 - 0.10, oy - grob, ox + w / 2 + 0.10, oy), "GROBETON")
    c.alan(govde, "TEMEL")
    c.alan(box(ox - kolon / 2, oy + ust, ox + kolon / 2, oy + ust + 1.2), "BETONARME")
    if tur in ("radye", "kazikli"):
        c.cizgi((ox - w / 2 - 0.10, oy - grob - 0.03), (ox + w / 2 + 0.10, oy - grob - 0.03), "YARDIMCI")
        c.yazi((ox + w / 2 + 0.15, oy - grob - 0.03), "su yalıtımı + koruma betonu", c.yh(2), "YAZI", "sol")
    _zemin_taramasi(c, ox - w / 2 - 1.0, ox + w / 2 + 1.0, oy + ust + 0.3, [(ox - kolon / 2, ox + kolon / 2)])
    c.olcu((ox - w / 2, oy), (ox + w / 2, oy), -c.yh(9))
    c.olcu((ox + w / 2, oy + ust), (ox + w / 2, oy), c.yh(6))
    c.yazi((ox, oy + ust + 1.6), "TİPİK TEMEL KESİTİ", c.yh(3.5))
    c.yazi((ox, oy - grob - c.yh(16)), etiket, c.yh(2.5))
    c.yazi((ox, oy - grob - c.yh(20)), "grobeton 10 cm · paspayı ≥ 5 cm", c.yh(2.2))


# =================================================================== yapı kesiti
def kesit_ciz(
    aks_araliklari: list[float],
    kat_yukseklikleri: list[float],
    bodrum_yukseklikleri: list[float] | None = None,
    doseme_m: float = 0.15,
    kiris_m: tuple[float, float] | list[float] = (0.30, 0.50),
    kolon_m: float = 0.40,
    temel_turu: str = "radye",
    cati: str = "duz",
    cati_egimi_derece: float = 30,
    olcek: int = 100,
    baslik: str = "A-A kesiti",
) -> tuple[Cizim, dict]:
    """Şematik bina kesiti. Katlar ±0.00'dan yukarı, bodrumlar aşağı. Kesilen döşeme ve kirişler taralı."""
    c = Cizim(baslik, olcek)
    xs = _kumulatif(aks_araliklari)
    bodrum = bodrum_yukseklikleri or []
    kb, kh = float(kiris_m[0]), float(kiris_m[1])
    k = kolon_m / 2
    kotlar = [-sum(bodrum[: len(bodrum) - i]) for i in range(len(bodrum))] + [0.0]
    for h in kat_yukseklikleri:
        kotlar.append(kotlar[-1] + h)
    alt, ust_kot = kotlar[0], kotlar[-1]
    x0, x1 = xs[0] - k, xs[-1] + k

    kesilen = []
    for i, z in enumerate(kotlar):
        if i == 0:
            continue  # en alt kot temel üstü, aşağıda çizilir
        kesilen.append(box(x0, z - doseme_m, x1, z))
        for x in xs:
            kesilen.append(box(x - kb / 2, z - kh, x + kb / 2, z))
    c.alan(unary_union(kesilen), "BETONARME")
    for a, b in zip(kotlar, kotlar[1:]):
        for x in xs:
            c.dikdortgen(x - k, a, kolon_m, b - kh - a, "KOLON")
        for xa, xb in zip(xs, xs[1:]):
            c.cizgi((xa + kb / 2, b - kh), (xb - kb / 2, b - kh), "KIRIS")  # görünen kiriş alt kenarı

    # temel
    tb = alt
    ob = ts.temel_on_boyut(temel_turu if temel_turu != "kazikli" else "kazikli", kat_sayisi=len(kat_yukseklikleri) + len(bodrum),
                           aks_araligi_m=max(aks_araliklari), kolon_boyut_m=kolon_m)
    if temel_turu == "tekil":
        B, h = ob["taban_m"]["en"], ob["yukseklik_m"]
        for x in xs:
            c.alan(box(x - B / 2, tb - h, x + B / 2, tb), "TEMEL")
            c.alan(box(x - B / 2 - 0.1, tb - h - 0.1, x + B / 2 + 0.1, tb - h), "GROBETON")
        c.alan(box(x0, tb - 0.50, x1, tb), "BETONARME")  # bağ kirişi (görünüş yerine kesit)
        taban = tb - h - 0.10
    elif temel_turu == "surekli":
        hk, b = ob["temel_kirisi_yuksekligi_m"], ob["taban_genisligi_m"]
        c.alan(box(x0, tb - hk, x1, tb), "TEMEL")
        for x in xs:
            c.alan(box(x - b / 2, tb - hk, x + b / 2, tb - hk + ob["taban_plagi_kalinligi_m"]), "TEMEL")
        c.alan(box(x0 - 0.3, tb - hk - 0.1, x1 + 0.3, tb - hk), "GROBETON")
        taban = tb - hk - 0.10
    else:
        h = ob.get("plak_kalinligi_m", ob.get("baslik_kalinligi_m"))
        c.alan(box(x0 - 0.5, tb - h, x1 + 0.5, tb), "TEMEL")
        c.alan(box(x0 - 0.6, tb - h - 0.1, x1 + 0.6, tb - h), "GROBETON")
        taban = tb - h - 0.10
        if temel_turu == "kazikli":
            D = ob["kazik_capi_m"]
            for x in xs:
                c.alan(box(x - D / 2, taban - 4.0, x + D / 2, tb - h), "KAZIK")
            taban -= 4.0
    # zemin
    _zemin_taramasi(c, x0 - 3, x1 + 3, -0.15 if not bodrum else -0.15, [(x0, x1)] if bodrum else None)
    if bodrum:
        c.alan(box(x0 - 0.25, alt, x0, -0.15), "BETONARME")
        c.alan(box(x1, alt, x1 + 0.25, -0.15), "BETONARME")

    # çatı
    if cati == "duz":
        for xx in (x0, x1 - 0.20):
            c.alan(box(xx, ust_kot, xx + 0.20, ust_kot + 1.0), "BETONARME")
        c.yazi(((x0 + x1) / 2, ust_kot + 0.35), "teras: eğim betonu + ısı/su yalıtımı + koruma", c.yh(2.2))
    else:
        yuk = (x1 - x0) / 2 * math.tan(math.radians(cati_egimi_derece))
        orta = (x0 + x1) / 2
        sacak = 0.6
        dx = sacak
        dy = sacak * math.tan(math.radians(cati_egimi_derece))
        cati_poly = LineString([(x0 - dx, ust_kot + 0.3 - dy), (orta, ust_kot + 0.3 + yuk), (x1 + dx, ust_kot + 0.3 - dy)])
        c.alan(cati_poly.buffer(0.10, cap_style="flat", join_style="mitre"), "AHSAP")
        c.cizgi((x0, ust_kot + 0.3), (x1, ust_kot + 0.3), "AHSAP")
        c.cizgi((orta, ust_kot + 0.3), (orta, ust_kot + 0.3 + yuk - 0.1), "AHSAP")
        c.yazi((orta, ust_kot + 0.3 + yuk + c.yh(5)), f"ahşap çatı, eğim {cati_egimi_derece:.0f}°", c.yh(2.4))

    # kotlar ve ölçüler
    for z in kotlar:
        c.kot((x1 + 0.8, z), z)
    c.kot((x0 - 1.2, -0.15), -0.15, sol=True)
    a = c.yh(8)
    c.zincir_olcu(kotlar, x1 + 1.8, False, a)
    c.zincir_olcu(xs, taban, True, -a)
    adlar = [f"{len(bodrum) - i}. bodrum" for i in range(len(bodrum))] + ["zemin kat"] + [f"{i}. kat" for i in range(1, len(kat_yukseklikleri))]
    for (a_, b_), ad in zip(zip(kotlar, kotlar[1:]), adlar):
        c.yazi(((x0 + x1) / 2, (a_ + b_) / 2), ad.upper(), c.yh(3))
    c.antet()
    return c, {
        "kotlar": [round(z, 2) for z in kotlar],
        "bina_yuksekligi_m": round(ust_kot, 2),
        "temel": ob,
        "kiris_kontrol": ts.kiris_on_boyut(max(aks_araliklari) - kolon_m, doseme_m, kb),
    }


# =================================================================== merdiven
def merdiven_ciz(
    kat_yuksekligi_cm: float,
    genislik_cm: float = 120,
    tur: str = "konut_ortak",
    asansor_var: bool = True,
    kol_sayisi: int = 2,
    goz_boslugu_cm: float = 10,
    plak_kalinligi_cm: float = 15,
    olcek: int = 50,
) -> tuple[Cizim, dict]:
    """Merdiven planı ve kesiti. kol_sayisi 1 (tek kollu) ya da 2 (U, ara sahanlıklı)."""
    kol_sayisi = 1 if kol_sayisi < 2 else 2
    hesap = mrd.merdiven_tasarla(kat_yuksekligi_cm, tur, asansor_var, kol_sayisi, genislik_cm)
    o = hesap["oneri"]
    r, b = o["riht_cm"] / 100, o["basamak_cm"] / 100
    w = genislik_cm / 100
    g = goz_boslugu_cm / 100
    t = plak_kalinligi_cm / 100
    kollar = o["kol_basina_riht"]
    c = Cizim(f"Merdiven planı ve kesiti (H={kat_yuksekligi_cm:.0f} cm)", olcek)

    # ---- plan
    n1 = kollar[0]
    L1 = (n1 - 1) * b
    sah = max(w, hesap["sahanlik_derinligi_en_az_cm"] / 100)
    if kol_sayisi == 1:
        c.dikdortgen(0, 0, L1, w, "MERDIVEN")
        for i in range(1, n1 - 1 + 1):
            c.cizgi((i * b, 0), (i * b, w), "MERDIVEN")
        c.polyline([(b / 2, w / 2), (L1 - b * 0.3, w / 2)], "MERDIVEN")
        c.polyline([(L1 - b * 0.8, w / 2 + b * 0.3), (L1 - b * 0.3, w / 2), (L1 - b * 0.8, w / 2 - b * 0.3)], "MERDIVEN")
        c.dikdortgen(L1, 0, sah, w, "MERDIVEN")
        toplam_en, toplam_boy = L1 + sah, w
        for i in range(n1 - 1):
            c.yazi((i * b + b / 2, w * 0.18), str(i + 1), c.yh(1.8))
    else:
        n2 = kollar[1]
        L2 = (n2 - 1) * b
        Lmax = max(L1, L2)
        y2 = w + g
        # alt kol (çıkış soldan sağa), ara sahanlık sağda, üst kol sağdan sola
        c.dikdortgen(0, 0, L1, w, "MERDIVEN")
        for i in range(1, n1 - 1):
            c.cizgi((i * b, 0), (i * b, w), "MERDIVEN")
        c.dikdortgen(Lmax - L2, y2, L2, w, "MERDIVEN")
        for i in range(1, n2 - 1):
            c.cizgi((Lmax - i * b, y2), (Lmax - i * b, y2 + w), "MERDIVEN")
        c.dikdortgen(Lmax, 0, sah, 2 * w + g, "MERDIVEN")
        c.dikdortgen(0, w, Lmax, g, "YARDIMCI")
        ok = [(b / 2, w / 2), (Lmax + sah / 2, w / 2), (Lmax + sah / 2, y2 + w / 2), (Lmax - L2 + b * 0.3, y2 + w / 2)]
        c.polyline(ok, "MERDIVEN")
        e = ok[-1]
        c.polyline([(e[0] + b * 0.5, e[1] + b * 0.3), e, (e[0] + b * 0.5, e[1] - b * 0.3)], "MERDIVEN")
        for i in range(n1 - 1):
            c.yazi((i * b + b / 2, w * 0.18), str(i + 1), c.yh(1.8))
        for i in range(n2 - 1):
            c.yazi((Lmax - i * b - b / 2, y2 + w * 0.82), str(n1 + i + 1), c.yh(1.8))
        c.yazi((Lmax + sah / 2, w + g / 2), "ARA SAHANLIK", c.yh(2.2), aci=90)
        c.olcu((Lmax - L2, y2 + w), (Lmax, y2 + w), c.yh(7))
        toplam_en, toplam_boy = Lmax + sah, 2 * w + g
    c.yazi((b, -c.yh(3)), "ÇIKIŞ", c.yh(2.5), hiza="sol")
    c.olcu((0, 0), (L1, 0), -c.yh(7))
    c.olcu((0, 0), (toplam_en, 0), -c.yh(14))
    c.olcu((0, toplam_boy), (0, 0), -c.yh(7)) if kol_sayisi == 1 else c.zincir_olcu([0, w, w + g, toplam_boy], 0, False, -c.yh(7))
    c.yazi((toplam_en / 2, toplam_boy + c.yh(14)), "PLAN", c.yh(3.5))

    # ---- kesit (planın altında), ilk kolu boyuna keser
    oy = -kat_yuksekligi_cm / 100 - 1.8
    ox = 0.0
    prof = [(ox, oy)]
    x, y = ox, oy
    for i in range(n1):
        y += r
        prof.append((x, y))
        if i < n1 - 1:
            x += b
            prof.append((x, y))
    y_ara = y
    prof.append((x + sah, y))
    # merdiven plağı alt kenarı basamak burunlarından geçen eğim çizgisine paralel, t kadar aşağıda
    egim = math.atan2(r, b)
    dt = t / math.cos(egim)
    # plak alt yüzü, basamak iç köşelerinden geçen çizgiye paralel ve t kadar aşağıda
    x_w = min(ox + (y_ara - t - oy + dt) / math.tan(egim), x + sah)
    x_b = ox + (dt - t) / math.tan(egim)
    kesit_poly = Polygon(prof + [(x + sah, y_ara - t), (x_w, y_ara - t), (x_b, oy - t), (ox, oy - t), (ox, oy)])
    c.alan(kesit_poly.buffer(0), "BETONARME")
    if kol_sayisi == 2:
        n2 = kollar[1]
        # ikinci kol görünüşte: ara sahanlıktan geri dönerek kata çıkar
        xx, yy = x, y_ara
        gor = [(xx, yy)]
        for i in range(n2):
            yy += r
            gor.append((xx, yy))
            if i < n2 - 1:
                xx -= b
                gor.append((xx, yy))
        c.polyline(gor, "MERDIVEN", kesikli=False)
        c.cizgi((x, y_ara - t), (xx, yy - t - r), "YARDIMCI", kesikli=True)
        c.alan(box(xx - 1.2, yy - t, xx, yy), "BETONARME")
        c.kot((xx - 1.4, yy), (yy - oy))
    c.alan(box(ox - 1.2, oy - t, ox, oy), "BETONARME")
    c.kot((ox - 1.0, oy), 0.0)
    c.kot((x + sah + 0.6, y_ara), y_ara - oy)
    # korkuluk (görünüş): basamak burnundan 90 cm
    c.cizgi((ox + b / 2, oy + r + 0.90), (x, y_ara + 0.90), "YARDIMCI")
    c.yazi(((ox + x) / 2, (oy + y_ara) / 2 + 1.25), "küpeşte h=90 cm", c.yh(2), aci=math.degrees(egim))
    c.olcu((ox, oy), (ox, oy + r), -c.yh(4), metin=f"{o['riht_cm']:.1f}")
    c.olcu((ox, oy + r), (ox + b, oy + r), c.yh(4), metin=f"{o['basamak_cm']:.1f}")
    c.yazi((toplam_en / 2, oy - t - c.yh(10)), "KESİT", c.yh(3.5))
    c.yazi((toplam_en / 2, oy - t - c.yh(15)),
           f"{o['riht_sayisi']} rıht × {o['riht_cm']:.2f} cm · basamak {o['basamak_cm']:.1f} cm · 2a+b={o['2a+b']:.1f} · eğim {o['egim_derece']:.1f}°",
           c.yh(2.4))
    c.antet()
    hesap["merdiven_evi_ic_olcusu_m"] = {"en": round(toplam_en, 2), "boy": round(toplam_boy, 2)}
    return c, hesap
