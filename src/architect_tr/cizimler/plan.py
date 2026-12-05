"""Mimari plan çizimi: odalar aks dikdörtgenleri olarak verilir, duvarlar otomatik çıkar."""

from __future__ import annotations

import math

from shapely.geometry import LineString, box
from shapely.ops import unary_union

from ..cizim import Cizim
from .. import mekan

KENARLAR = ("kuzey", "guney", "dogu", "bati")


def _harfler(n: int) -> list[str]:
    return [chr(ord("A") + i) for i in range(n)]


def plan_ciz(
    odalar: list[dict],
    acikliklar: list[dict] | None = None,
    ic_duvar_m: float = 0.10,
    dis_duvar_m: float = 0.25,
    olcek: int = 100,
    baslik: str = "Kat planı",
    akslari_goster: bool = True,
) -> tuple[Cizim, dict]:
    """odalar: [{"ad": "Salon", "x": 0, "y": 0, "en": 5, "boy": 4}]  — aks (duvar ekseni) ölçüleri, metre.
    Odalar birbirine değecek şekilde yerleştirilir; ortak kenarlar iç duvar, dış sınır dış duvar olur.

    acikliklar: [{"oda": "Salon", "kenar": "guney", "tip": "pencere", "genislik": 1.6, "konum": 2.0,
                  "acilis": "ic"}]  konum: kenarın başından (batı ya da güney ucundan) açıklık ortasına mesafe.
    """
    if not odalar:
        raise ValueError("en az bir oda gerekli")
    c = Cizim(baslik, olcek)
    rects = {}
    for o in odalar:
        ad = str(o["ad"])
        if ad in rects:
            raise ValueError(f"oda adı tekrar ediyor: {ad}")
        x, y, en, boy = float(o["x"]), float(o["y"]), float(o["en"]), float(o["boy"])
        if en <= 0 or boy <= 0:
            raise ValueError(f"{ad}: en ve boy pozitif olmalı")
        rects[ad] = box(x, y, x + en, y + boy)

    birlesim = unary_union(list(rects.values()))
    dis_sinir = birlesim.boundary
    tum_kenarlar = unary_union([r.exterior for r in rects.values()])
    ic_cizgiler = tum_kenarlar.difference(dis_sinir.buffer(1e-6))
    duvarlar = unary_union([
        dis_sinir.buffer(dis_duvar_m / 2, cap_style="square", join_style="mitre"),
        ic_cizgiler.buffer(ic_duvar_m / 2, cap_style="square", join_style="mitre") if not ic_cizgiler.is_empty else ic_cizgiler,
    ])

    uyarilar: list[str] = []
    # örtüşen odalar
    adlar = list(rects)
    for i, a in enumerate(adlar):
        for b in adlar[i + 1:]:
            if rects[a].intersection(rects[b]).area > 1e-4:
                uyarilar.append(f"{a} ile {b} örtüşüyor")

    # ---- açıklıklar
    kapilar, pencereler = [], []
    for ac in acikliklar or []:
        oda = rects.get(str(ac.get("oda")))
        if oda is None:
            uyarilar.append(f"Açıklık için oda bulunamadı: {ac.get('oda')}")
            continue
        kenar = ac.get("kenar", "guney")
        if kenar not in KENARLAR:
            uyarilar.append(f"Geçersiz kenar: {kenar}")
            continue
        x0, y0, x1, y1 = oda.bounds
        p_bas, p_bit = {
            "guney": ((x0, y0), (x1, y0)), "kuzey": ((x0, y1), (x1, y1)),
            "bati": ((x0, y0), (x0, y1)), "dogu": ((x1, y0), (x1, y1)),
        }[kenar]
        L = math.dist(p_bas, p_bit)
        g = float(ac.get("genislik", 0.90 if ac.get("tip", "kapi") == "kapi" else 1.20))
        konum = float(ac.get("konum", L / 2))
        konum = min(max(konum, g / 2 + 0.05), L - g / 2 - 0.05)
        ux, uy = (p_bit[0] - p_bas[0]) / L, (p_bit[1] - p_bas[1]) / L
        orta = (p_bas[0] + ux * konum, p_bas[1] + uy * konum)
        kenar_cizgi = LineString([p_bas, p_bit])
        dis_mi = kenar_cizgi.within(dis_sinir.buffer(1e-6))
        t = dis_duvar_m if dis_mi else ic_duvar_m
        derin = t + 0.02
        if ux:  # yatay kenar
            bosluk = box(orta[0] - g / 2, orta[1] - derin / 2, orta[0] + g / 2, orta[1] + derin / 2)
        else:
            bosluk = box(orta[0] - derin / 2, orta[1] - g / 2, orta[0] + derin / 2, orta[1] + g / 2)
        duvarlar = duvarlar.difference(bosluk)
        cx, cy = oda.centroid.x, oda.centroid.y
        icye = (1 if (cy - orta[1]) > 0 else -1) if ux else (1 if (cx - orta[0]) > 0 else -1)
        kayit = {"orta": orta, "g": g, "t": t, "yatay": bool(ux), "icye": icye, "ac": ac}
        (kapilar if ac.get("tip", "kapi") == "kapi" else pencereler).append(kayit)

    c.alan(duvarlar, "DUVAR")

    for k in kapilar:
        (ox, oy), g, t, yatay = k["orta"], k["g"], k["t"], k["yatay"]
        yon = k["icye"] * (-1 if k["ac"].get("acilis", "ic") == "dis" else 1)
        if yatay:
            mente = (ox - g / 2, oy + yon * t / 2)
            uc = (mente[0], mente[1] + yon * g)
            c.cizgi(mente, uc, "KAPI")
            a1, a2 = (0, 90) if yon > 0 else (270, 360)
        else:
            mente = (ox + yon * t / 2, oy - g / 2)
            uc = (mente[0] + yon * g, mente[1])
            c.cizgi(mente, uc, "KAPI")
            a1, a2 = (0, 90) if yon > 0 else (90, 180)
        c.yay(mente, g, a1, a2, "KAPI")
    for p in pencereler:
        (ox, oy), g, t, yatay = p["orta"], p["g"], p["t"], p["yatay"]
        for d in (-t / 2, -0.02, 0.02, t / 2):
            if yatay:
                c.cizgi((ox - g / 2, oy + d), (ox + g / 2, oy + d), "PENCERE")
            else:
                c.cizgi((ox + d, oy - g / 2), (ox + d, oy + g / 2), "PENCERE")

    # ---- oda etiketleri ve alanlar
    tablo = []
    piyes_girdi = []
    for ad, r in rects.items():
        x0, y0, x1, y1 = r.bounds
        en_net = (x1 - x0) - _yari(r, dis_sinir, "x", dis_duvar_m, ic_duvar_m)
        boy_net = (y1 - y0) - _yari(r, dis_sinir, "y", dis_duvar_m, ic_duvar_m)
        net_alan = max(en_net, 0) * max(boy_net, 0)
        tablo.append({"ad": ad, "aks_m": [round(x1 - x0, 2), round(y1 - y0, 2)],
                      "net_m": [round(en_net, 3), round(boy_net, 3)], "net_alan_m2": round(net_alan, 2)})
        piyes_girdi.append({"ad": ad, "en": en_net, "boy": boy_net})
        m = r.centroid
        c.yazi((m.x, m.y + c.yh(2.2)), ad.upper(), c.yh(3.0))
        c.yazi((m.x, m.y - c.yh(2.2)), f"{net_alan:.2f} m²", c.yh(2.4))

    # ---- akslar ve ölçüler
    x0, y0, x1, y1 = birlesim.bounds
    xs = sorted({round(v, 4) for r in rects.values() for v in (r.bounds[0], r.bounds[2])})
    ys = sorted({round(v, 4) for r in rects.values() for v in (r.bounds[1], r.bounds[3])})
    for ad_, liste in (("x", xs), ("y", ys)):
        for u, v in zip(liste, liste[1:]):
            if v - u < 0.30:
                uyarilar.append(f"{ad_} yönünde {u:.2f} ile {v:.2f} m arası çok dar ({(v - u) * 100:.0f} cm): oda kenarları hizalanmamış olabilir")
    a = c.yh(8)
    if akslari_goster:
        for i, x in enumerate(xs):
            c.aks((x, y1 + a * 2.6), (x, y0 - a * 0.5), str(i + 1))
        for j, (y, h) in enumerate(zip(ys, _harfler(len(ys)))):
            c.aks((x0 - a * 2.6, y), (x1 + a * 0.5, y), h)
    c.zincir_olcu(xs, y0 - dis_duvar_m / 2, True, -a)
    c.olcu((x0 - dis_duvar_m / 2, y0 - dis_duvar_m / 2), (x1 + dis_duvar_m / 2, y0 - dis_duvar_m / 2), -a * 1.8)
    c.zincir_olcu(ys, x0 - dis_duvar_m / 2, False, -a)
    c.olcu((x0 - dis_duvar_m / 2, y1 + dis_duvar_m / 2), (x0 - dis_duvar_m / 2, y0 - dis_duvar_m / 2), -a * 1.8)
    c.kuzey_oku((x1 + a * 2.5, y1 + a * 1.5))
    c.antet()

    brut = birlesim.buffer(dis_duvar_m / 2, join_style="mitre").area
    toplam_net = sum(t["net_alan_m2"] for t in tablo)
    piyes = mekan.piyes_kontrol(piyes_girdi)
    ozet = {
        "odalar": tablo,
        "toplam_net_alan_m2": round(toplam_net, 2),
        "brut_alan_m2": round(brut, 2),
        "net_brut_orani": round(toplam_net / brut, 3) if brut else None,
        "kapi_sayisi": len(kapilar),
        "pencere_sayisi": len(pencereler),
        "yonetmelik_piyes_kontrolu": [
            {k: v for k, v in o.items() if k in ("ad", "uygun", "sorun")} for o in piyes["odalar"] if o.get("uygun") is not None
        ],
        "uyarilar": uyarilar,
    }
    return c, ozet


def _yari(r, dis_sinir, eksen: str, t_dis: float, t_ic: float) -> float:
    """Bir odanın iki karşılıklı kenarındaki duvar yarı kalınlıklarının toplamı."""
    x0, y0, x1, y1 = r.bounds
    if eksen == "x":
        kenarlar = [LineString([(x0, y0), (x0, y1)]), LineString([(x1, y0), (x1, y1)])]
    else:
        kenarlar = [LineString([(x0, y0), (x1, y0)]), LineString([(x0, y1), (x1, y1)])]
    toplam = 0.0
    for k in kenarlar:
        toplam += (t_dis if k.within(dis_sinir.buffer(1e-6)) else t_ic) / 2
    return toplam
