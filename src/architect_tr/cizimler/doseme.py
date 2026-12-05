"""Döşeme kalıp planları: kirişli plak, dişli, kaset (kirişli ya da kirişsiz) ve kirişsiz plak."""

from __future__ import annotations

import math

from shapely.geometry import box
from shapely.ops import unary_union

from ..cizim import Cizim
from .. import tasiyici as ts


def _kum(a: list[float]) -> list[float]:
    xs = [0.0]
    for v in a:
        xs.append(xs[-1] + float(v))
    return xs


def _seritler(bas: float, bit: float, modul: float, nervur: float) -> list[tuple[float, float]]:
    """[bas, bit] aralığına modül aralıklı boşluklar yerleştirir; artan pay iki kenara eşit dağılır.
    Döner: boşluk (kaset) aralıkları."""
    L = bit - bas
    n = int((L - nervur) // modul)
    if n < 1:
        return []
    kullanilan = n * modul + nervur
    pay = (L - kullanilan) / 2
    out = []
    for i in range(n):
        a = bas + pay + nervur + i * modul
        out.append((a, a + modul - nervur))
    return out


def doseme_ciz(
    tur: str,
    aks_x: list[float],
    aks_y: list[float],
    kolon_m: float = 0.40,
    kiris_genisligi_m: float = 0.30,
    kirisli: bool = True,
    nervur_aks_araligi_m: float = 0.80,
    nervur_genisligi_m: float = 0.12,
    disli_yonu: str = "x",
    kolon_basligi_modul: int = 2,
    olcek: int = 100,
    baslik: str | None = None,
) -> tuple[Cizim, dict]:
    """tur: kirisli_plak | disli | kaset | kirissiz.
    disli_yonu: nervürlerin uzandığı doğrultu (x ya da y).
    kirisli=False ve tur=kaset ise kirişsiz kaset (waffle) çizilir; kolon çevresinde dolu başlık bölgesi bırakılır."""
    xs, ys = _kum(aks_x), _kum(aks_y)
    c = Cizim(baslik or {"kirisli_plak": "Kalıp planı — kirişli plak döşeme", "disli": "Kalıp planı — dişli döşeme",
                         "kaset": "Kalıp planı — kaset döşeme", "kirissiz": "Kalıp planı — kirişsiz döşeme"}.get(tur, "Kalıp planı"), olcek)
    k, bw = kolon_m / 2, kiris_genisligi_m / 2
    kirisli = kirisli and tur != "kirissiz"
    ls = min(min(aks_x), min(aks_y)) - (kiris_genisligi_m if kirisli else kolon_m)
    ll = max(max(aks_x), max(aks_y)) - (kiris_genisligi_m if kirisli else kolon_m)

    if tur == "kirisli_plak":
        ob = ts.doseme_on_boyut("plak", ls, ll)
    elif tur in ("disli", "kaset"):
        ob = ts.doseme_on_boyut(tur, ls, ll, nervur_aks_araligi_m=nervur_aks_araligi_m, nervur_genisligi_m=nervur_genisligi_m)
    elif tur == "kirissiz":
        ob = ts.doseme_on_boyut("kirissiz", ls, ll)
    else:
        raise ValueError("tur: kirisli_plak | disli | kaset | kirissiz")

    t = 0.20
    dis = box(xs[0] - k, ys[0] - k, xs[-1] + k, ys[-1] + k)
    c.polyline(list(dis.exterior.coords), "DOSEME", kapali=True)

    # kirişler (kalıp planında döşeme altında kalır: kesikli)
    kiris_alani = []
    if kirisli:
        for y in ys:
            kiris_alani.append(box(xs[0] - k, y - bw, xs[-1] + k, y + bw))
        for x in xs:
            kiris_alani.append(box(x - bw, ys[0] - k, x + bw, ys[-1] + k))
        kb = unary_union(kiris_alani)
        for ring in ([kb.exterior] + list(kb.interiors)) if kb.geom_type == "Polygon" else []:
            pts = list(ring.coords)
            c.polyline(pts, "KIRIS", kapali=True, kesikli=True)

    # nervür boşlukları
    bosluklar = []
    m, n = nervur_aks_araligi_m, nervur_genisligi_m
    if tur in ("disli", "kaset"):
        if kirisli:
            gozler = [(xa + bw, ya + bw, xb - bw, yb - bw) for xa, xb in zip(xs, xs[1:]) for ya, yb in zip(ys, ys[1:])]
        else:
            gozler = [(xs[0] - k + t, ys[0] - k + t, xs[-1] + k - t, ys[-1] + k - t)]
        for (gx0, gy0, gx1, gy1) in gozler:
            if tur == "kaset":
                for a, b in _seritler(gx0, gx1, m, n):
                    for cc, d in _seritler(gy0, gy1, m, n):
                        bosluklar.append(box(a, cc, b, d))
            else:
                ana = _seritler(gx0, gx1, m, n) if disli_yonu == "y" else _seritler(gy0, gy1, m, n)
                boy0, boy1 = (gy0, gy1) if disli_yonu == "y" else (gx0, gx1)
                L = boy1 - boy0
                adet = 0 if L <= 4 else (1 if L <= 7 else 2)
                kesimler = [boy0 + L * (i + 1) / (adet + 1) for i in range(adet)]
                sinirlar = [boy0 + n] + [v for kk in kesimler for v in (kk - n / 2, kk + n / 2)] + [boy1 - n]
                parcalar = list(zip(sinirlar[::2], sinirlar[1::2]))
                for a, b in ana:
                    for p0, p1 in parcalar:
                        bosluklar.append(box(a, p0, b, p1) if disli_yonu == "y" else box(p0, a, p1, b))
        if not kirisli and tur == "kaset":
            dolu = []
            r = kolon_basligi_modul * m
            for x in xs:
                for y in ys:
                    dolu.append(box(x - r, y - r, x + r, y + r))
            dolu_b = unary_union(dolu)
            bosluklar = [b for b in bosluklar if not b.intersects(dolu_b)]
            for g in (dolu_b.geoms if hasattr(dolu_b, "geoms") else [dolu_b]):
                c.polyline(list(g.exterior.coords), "YARDIMCI", kapali=True, kesikli=True)
        for b in bosluklar:
            c.alan(b, "NERVUR")

    if tur == "kirissiz":
        r = max(ll / 6, 0.6)
        for x in xs:
            for y in ys:
                c.polyline(list(box(x - r, y - r, x + r, y + r).exterior.coords), "YARDIMCI", kapali=True, kesikli=True)

    for x in xs:
        for y in ys:
            c.alan(box(x - k, y - k, x + k, y + k), "KOLON")

    # döşeme adları
    h_txt = ob.get("kalinlik_m") or ob.get("toplam_yukseklik_m")
    no = 1
    for xa, xb in zip(xs, xs[1:]):
        for ya, yb in zip(ys, ys[1:]):
            mx, my = (xa + xb) / 2, (ya + yb) / 2
            c.alan(box(mx - c.yh(9), my - c.yh(3), mx + c.yh(9), my + c.yh(3)), "YARDIMCI", kontur=False)
            c.yazi((mx, my), f"D{no}  h={h_txt * 100:.0f}", c.yh(2.8))
            no += 1

    a = c.yh(8)
    for i, x in enumerate(xs):
        c.aks((x, ys[-1] + k + a * 1.8), (x, ys[0] - k - a * 0.3), str(i + 1))
    for j, y in enumerate(ys):
        c.aks((xs[0] - k - a * 1.8, y), (xs[-1] + k + a * 0.3, y), chr(65 + j))
    c.zincir_olcu(xs, ys[0] - k, True, -a)
    c.zincir_olcu(ys, xs[0] - k, False, -a)

    if tur in ("disli", "kaset"):
        s = max(1.0, olcek / 20)
        d = Cizim("detay", int(round(olcek / s)))
        _nervur_detayi(d, 0, 0, ob)
        dx0, dy0, _, _ = d.sinirlar()
        c.yerlestir(d, xs[-1] + k + a * 3 - dx0 * s, ys[0] - dy0 * s, s)
    c.antet()
    ozet = {"on_boyut": ob, "bosluk_sayisi": len(bosluklar), "goz_sayisi": (len(xs) - 1) * (len(ys) - 1)}
    if tur in ("disli", "kaset"):
        ozet["kalip_adedi"] = len(bosluklar)
    return c, ozet


def _nervur_detayi(c: Cizim, ox: float, oy: float, ob: dict) -> None:
    m, n = ob["nervur_aks_araligi_m"], ob["nervur_genisligi_m"]
    tp, H = ob["ust_plak_kalinligi_m"], ob["toplam_yukseklik_m"]
    sek = []
    adet = 3
    W = adet * m
    sek.append(box(ox, oy + H - tp, ox + W, oy + H))
    for i in range(adet + 1):
        cx = ox + i * m
        sek.append(box(cx - n / 2, oy, cx + n / 2, oy + H))
    g = unary_union(sek).intersection(box(ox, oy - 1, ox + W, oy + H + 1))
    c.alan(g, "BETONARME")
    c.olcu((ox, oy + H), (ox + m, oy + H), c.yh(5), metin=f"{m * 100:.0f}")
    c.olcu((ox + m - n / 2, oy), (ox + m + n / 2, oy), -c.yh(5), metin=f"{n * 100:.0f}")
    c.olcu((ox + W, oy + H), (ox + W, oy), -c.yh(5), metin=f"{H * 100:.0f}")
    c.olcu((ox + W, oy + H), (ox + W, oy + H - tp), c.yh(10), metin=f"{tp * 100:.0f}")
    c.yazi((ox + W / 2, oy + H + c.yh(12)), f"NERVÜR DETAYI 1/{c.olcek}", c.yh(3.5))
    c.yazi((ox + W / 2, oy - c.yh(12)), "net aralık ≤ 70 cm · nervür ≥ 10 cm · plak ≥ 5 cm (TS 500)", c.yh(2.2))
