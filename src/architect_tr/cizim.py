"""Küçük bir 2B çizim motoru: model birimi metre, çıktı DXF (CAD) ve SVG (önizleme).

Bütün çizim araçları önce bir `Cizim` nesnesine çizgi, poligon, yay, yazı ve ölçü
ekler; sonra aynı geometri hem DXF'e hem SVG'ye yazılır. Böylece AutoCAD,
ArchiCAD, Rhino ya da LibreCAD'de açılan dosya ile önizleme birebir aynıdır.
"""

from __future__ import annotations

import math
import os
from dataclasses import dataclass, field
from datetime import date
from typing import Iterable, Sequence

from shapely.geometry import MultiPolygon, Polygon
from shapely.geometry.base import BaseGeometry

Nokta = tuple[float, float]

# Katman adı -> (AutoCAD renk no, SVG çizgi rengi, çizgi kalınlığı mm, SVG dolgu)
KATMANLAR: dict[str, tuple[int, str, float, str | None]] = {
    "AKS": (1, "#c0392b", 0.18, None),
    "DUVAR": (7, "#111111", 0.50, "#2b2b2b"),
    "BETONARME": (7, "#111111", 0.50, "#9a9a9a"),
    "KOLON": (7, "#111111", 0.50, "#3a3a3a"),
    "KIRIS": (5, "#1f4e9c", 0.35, None),
    "DOSEME": (3, "#2e7d32", 0.25, None),
    "NERVUR": (3, "#2e7d32", 0.25, "#cfe3d0"),
    "TEMEL": (6, "#6a1b9a", 0.50, "#d9c7e3"),
    "KAZIK": (6, "#6a1b9a", 0.35, "#b39ac4"),
    "GROBETON": (8, "#7f7f7f", 0.18, "#e6e6e6"),
    "ZEMIN": (8, "#795548", 0.35, None),
    "AHSAP": (30, "#8d5524", 0.35, "#e8c9a0"),
    "KAPI": (4, "#00838f", 0.25, None),
    "PENCERE": (4, "#00838f", 0.25, None),
    "MERDIVEN": (2, "#444444", 0.25, None),
    "MOBILYA": (8, "#9e9e9e", 0.13, None),
    "OLCU": (2, "#555555", 0.18, None),
    "YAZI": (7, "#111111", 0.18, None),
    "KOT": (2, "#555555", 0.18, None),
    "ANTET": (7, "#111111", 0.35, None),
    "YARDIMCI": (9, "#b0b0b0", 0.13, None),
}


@dataclass
class _Oge:
    tur: str
    katman: str
    veri: dict


@dataclass
class Cizim:
    baslik: str
    olcek: int = 100
    ogeler: list[_Oge] = field(default_factory=list)
    notlar: list[str] = field(default_factory=list)

    # yazı yüksekliği: kağıtta 2.5 mm olacak şekilde model birimine çevrilir
    def yh(self, kagit_mm: float = 2.5) -> float:
        return kagit_mm * self.olcek / 1000.0

    # ------------------------------------------------------------ temel öğeler
    def cizgi(self, p1: Nokta, p2: Nokta, katman: str = "YARDIMCI", kesikli: bool = False) -> None:
        self.ogeler.append(_Oge("cizgi", katman, {"p1": p1, "p2": p2, "kesikli": kesikli}))

    def polyline(self, pts: Sequence[Nokta], katman: str, kapali: bool = False, kesikli: bool = False) -> None:
        if len(pts) >= 2:
            self.ogeler.append(_Oge("poly", katman, {"pts": list(pts), "kapali": kapali, "kesikli": kesikli}))

    def dikdortgen(self, x: float, y: float, w: float, h: float, katman: str, dolu: bool = False) -> None:
        pts = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
        if dolu:
            self.alan(Polygon(pts), katman)
        else:
            self.polyline(pts, katman, kapali=True)

    def daire(self, m: Nokta, r: float, katman: str, dolu: bool = False) -> None:
        self.ogeler.append(_Oge("daire", katman, {"m": m, "r": r, "dolu": dolu}))

    def yay(self, m: Nokta, r: float, bas_derece: float, bit_derece: float, katman: str) -> None:
        self.ogeler.append(_Oge("yay", katman, {"m": m, "r": r, "a1": bas_derece, "a2": bit_derece}))

    def yazi(self, p: Nokta, metin: str, h: float | None = None, katman: str = "YAZI",
             hiza: str = "orta", aci: float = 0.0) -> None:
        self.ogeler.append(_Oge("yazi", katman, {"p": p, "metin": metin, "h": h or self.yh(), "hiza": hiza, "aci": aci}))

    def alan(self, geom: BaseGeometry, katman: str, kontur: bool = True) -> None:
        """Shapely poligonunu (delikli olabilir) taralı alan olarak ekler."""
        if geom.is_empty:
            return
        polys = list(geom.geoms) if isinstance(geom, MultiPolygon) else [geom]
        for p in polys:
            if not isinstance(p, Polygon) or p.area < 1e-9:
                continue
            dis = [tuple(c) for c in p.exterior.coords]
            delikler = [[tuple(c) for c in r.coords] for r in p.interiors]
            self.ogeler.append(_Oge("alan", katman, {"dis": dis, "delikler": delikler, "kontur": kontur}))

    # ------------------------------------------------------------ bileşik öğeler
    def olcu(self, p1: Nokta, p2: Nokta, ofset: float, katman: str = "OLCU", metin: str | None = None) -> None:
        """Doğrusal ölçü: p1-p2 arasına, ofset kadar dışarıda ölçü çizgisi ve metin."""
        (x1, y1), (x2, y2) = p1, p2
        L = math.hypot(x2 - x1, y2 - y1)
        if L < 1e-6:
            return
        ux, uy = (x2 - x1) / L, (y2 - y1) / L
        nx, ny = -uy, ux
        a = (x1 + nx * ofset, y1 + ny * ofset)
        b = (x2 + nx * ofset, y2 + ny * ofset)
        uzanti = math.copysign(self.yh(1.5), ofset) if ofset else 0
        self.cizgi((x1 + nx * ofset * 0.15, y1 + ny * ofset * 0.15), (a[0] + nx * uzanti, a[1] + ny * uzanti), katman)
        self.cizgi((x2 + nx * ofset * 0.15, y2 + ny * ofset * 0.15), (b[0] + nx * uzanti, b[1] + ny * uzanti), katman)
        self.cizgi(a, b, katman)
        t = self.yh(1.2)
        for q in (a, b):  # mimari eğik çentik
            self.cizgi((q[0] - (ux + nx) * t / 2, q[1] - (uy + ny) * t / 2),
                       (q[0] + (ux + nx) * t / 2, q[1] + (uy + ny) * t / 2), katman)
        aci = math.degrees(math.atan2(uy, ux))
        if aci > 90.01 or aci < -89.99:
            aci += 180
        m = ((a[0] + b[0]) / 2 + nx * self.yh(1.4) * (1 if ofset >= 0 else -1),
             (a[1] + b[1]) / 2 + ny * self.yh(1.4) * (1 if ofset >= 0 else -1))
        self.yazi(m, metin or _olcu_metni(L), self.yh(2.0), katman, "orta", aci)

    def zincir_olcu(self, noktalar: Sequence[float], sabit: float, yatay: bool, ofset: float) -> None:
        ns = sorted(set(round(v, 4) for v in noktalar))
        for a, b in zip(ns, ns[1:]):
            if yatay:
                self.olcu((a, sabit), (b, sabit), ofset)
            else:
                self.olcu((sabit, b), (sabit, a), ofset)

    def kot(self, p: Nokta, deger: float, sol: bool = False) -> None:
        """Kesit kotu: üçgen işaret ve ±0.00 biçiminde değer."""
        s = self.yh(2.0)
        x, y = p
        self.polyline([(x, y), (x - s * 0.6, y + s), (x + s * 0.6, y + s)], "KOT", kapali=True)
        self.cizgi((x - s * 2.5 if sol else x - s * 0.6, y + s), (x + s * 0.6 if sol else x + s * 2.5, y + s), "KOT")
        metin = "±0.00" if abs(deger) < 1e-6 else f"{deger:+.2f}"
        self.yazi((x - s * 1.4 if sol else x + s * 1.4, y + s * 1.6), metin, self.yh(2.0), "KOT", "orta")

    def aks(self, p1: Nokta, p2: Nokta, ad: str) -> None:
        self.cizgi(p1, p2, "AKS", kesikli=True)
        r = self.yh(3.5)
        dx, dy = p2[0] - p1[0], p2[1] - p1[1]
        L = math.hypot(dx, dy) or 1
        m = (p1[0] - dx / L * r, p1[1] - dy / L * r)
        self.daire(m, r, "AKS")
        self.yazi(m, ad, self.yh(3.0), "AKS")

    def kuzey_oku(self, p: Nokta) -> None:
        s = self.yh(6)
        x, y = p
        self.daire((x, y), s, "YAZI")
        self.alan(Polygon([(x, y + s), (x - s * 0.35, y - s * 0.6), (x, y - s * 0.3)]), "DUVAR")
        self.polyline([(x, y + s), (x + s * 0.35, y - s * 0.6), (x, y - s * 0.3)], "YAZI", kapali=True)
        self.yazi((x, y + s * 1.5), "K", self.yh(3), "YAZI")

    def yerlestir(self, alt: "Cizim", dx: float, dy: float, s: float = 1.0) -> None:
        """Başka bir çizimi (ör. büyük ölçekli detay) s katı büyüterek (dx, dy) noktasına ekler."""
        def T(p):
            return (p[0] * s + dx, p[1] * s + dy)
        for o in alt.ogeler:
            d = dict(o.veri)
            if o.tur == "cizgi":
                d["p1"], d["p2"] = T(d["p1"]), T(d["p2"])
            elif o.tur == "poly":
                d["pts"] = [T(p) for p in d["pts"]]
            elif o.tur in ("daire", "yay"):
                d["m"], d["r"] = T(d["m"]), d["r"] * s
            elif o.tur == "yazi":
                d["p"], d["h"] = T(d["p"]), d["h"] * s
            elif o.tur == "alan":
                d["dis"] = [T(p) for p in d["dis"]]
                d["delikler"] = [[T(p) for p in r] for r in d["delikler"]]
            self.ogeler.append(_Oge(o.tur, o.katman, d))

    # ------------------------------------------------------------ sınırlar
    def sinirlar(self) -> tuple[float, float, float, float]:
        xs: list[float] = []
        ys: list[float] = []
        for o in self.ogeler:
            d = o.veri
            if o.tur == "cizgi":
                xs += [d["p1"][0], d["p2"][0]]; ys += [d["p1"][1], d["p2"][1]]
            elif o.tur == "poly":
                xs += [p[0] for p in d["pts"]]; ys += [p[1] for p in d["pts"]]
            elif o.tur == "alan":
                xs += [p[0] for p in d["dis"]]; ys += [p[1] for p in d["dis"]]
            elif o.tur in ("daire", "yay"):
                xs += [d["m"][0] - d["r"], d["m"][0] + d["r"]]; ys += [d["m"][1] - d["r"], d["m"][1] + d["r"]]
            elif o.tur == "yazi":
                w = len(d["metin"]) * d["h"] * 0.6
                xs += [d["p"][0] - w / 2, d["p"][0] + w / 2]; ys += [d["p"][1] - d["h"], d["p"][1] + d["h"]]
        if not xs:
            return 0, 0, 1, 1
        return min(xs), min(ys), max(xs), max(ys)

    def antet(self, cizen: str = "", proje: str = "") -> None:
        """Çizimin altına başlık, ölçek, tarih kutusu ekler."""
        x0, y0, x1, y1 = self.sinirlar()
        h = self.yh(14)
        w = max(self.yh(110), (x1 - x0) * 0.45)
        bx, by = x1 - w, y0 - h - self.yh(8)
        self.dikdortgen(bx, by, w, h, "ANTET")
        self.cizgi((bx, by + h * 0.5), (x1, by + h * 0.5), "ANTET")
        self.yazi((bx + self.yh(3), by + h * 0.72), (proje + " — " if proje else "") + self.baslik,
                  self.yh(3.5), "ANTET", "sol")
        bilgi = f"Ölçek 1/{self.olcek}   Tarih {date.today():%d.%m.%Y}" + (f"   Çizen {cizen}" if cizen else "")
        self.yazi((bx + self.yh(3), by + h * 0.22), bilgi, self.yh(2.5), "ANTET", "sol")
        self.yazi((bx, by - self.yh(4)), "architect-tr-mcp ile üretildi · ön tasarım çizimidir",
                  self.yh(2.0), "YARDIMCI", "sol")

    # ------------------------------------------------------------ çıktılar
    def dxf_kaydet(self, yol: str) -> str:
        import logging

        import ezdxf
        from ezdxf import units

        logging.getLogger("ezdxf").setLevel(logging.WARNING)

        doc = ezdxf.new("R2010", setup=True)
        doc.units = units.M
        doc.header["$INSUNITS"] = 6
        doc.header["$MEASUREMENT"] = 1
        msp = doc.modelspace()
        for ad, (renk, _, kalinlik, _) in KATMANLAR.items():
            if ad not in doc.layers:
                doc.layers.add(ad, color=renk, lineweight=int(kalinlik * 100))
        if "DASHED" not in doc.linetypes:
            doc.linetypes.add("DASHED", pattern=[0.5 * self.olcek / 100, 0.3 * self.olcek / 100, -0.15 * self.olcek / 100])
        stil = doc.styles.get("Standard")
        stil.dxf.font = "arial.ttf"

        for o in self.ogeler:
            d = o.veri
            at = {"layer": o.katman}
            if o.tur == "cizgi":
                if d.get("kesikli"):
                    at["linetype"] = "DASHED"
                msp.add_line(d["p1"], d["p2"], dxfattribs=at)
            elif o.tur == "poly":
                if d.get("kesikli"):
                    at["linetype"] = "DASHED"
                msp.add_lwpolyline(d["pts"], close=d["kapali"], dxfattribs=at)
            elif o.tur == "daire":
                msp.add_circle(d["m"], d["r"], dxfattribs=at)
                if d["dolu"]:
                    hatch = msp.add_hatch(color=KATMANLAR[o.katman][0], dxfattribs=at)
                    hatch.paths.add_edge_path().add_arc(d["m"], d["r"], 0, 360)
            elif o.tur == "yay":
                msp.add_arc(d["m"], d["r"], d["a1"], d["a2"], dxfattribs=at)
            elif o.tur == "yazi":
                hiza = {"orta": "MIDDLE_CENTER", "sol": "MIDDLE_LEFT", "sag": "MIDDLE_RIGHT"}[d["hiza"]]
                t = msp.add_text(d["metin"], height=d["h"], rotation=d["aci"], dxfattribs=at)
                t.set_placement(d["p"], align=getattr(ezdxf.enums.TextEntityAlignment, hiza))
            elif o.tur == "alan":
                if d["kontur"]:
                    msp.add_lwpolyline(d["dis"], close=True, dxfattribs=at)
                    for r in d["delikler"]:
                        msp.add_lwpolyline(r, close=True, dxfattribs=at)
                dolgu = KATMANLAR[o.katman][3]
                if dolgu:
                    hatch = msp.add_hatch(color=KATMANLAR[o.katman][0], dxfattribs=at)
                    hatch.paths.add_polyline_path(d["dis"][:-1] if d["dis"][0] == d["dis"][-1] else d["dis"],
                                                  is_closed=True, flags=1)
                    for r in d["delikler"]:
                        hatch.paths.add_polyline_path(r[:-1] if r[0] == r[-1] else r, is_closed=True, flags=16)
                    if o.katman in ("BETONARME", "TEMEL", "GROBETON", "AHSAP", "NERVUR", "KAZIK"):
                        desen = {"AHSAP": "ANSI36", "GROBETON": "AR-CONC"}.get(o.katman, "ANSI31")
                        hatch.set_pattern_fill(desen, scale=0.02 * self.olcek / 50)
        doc.saveas(yol)
        return yol

    def svg_metni(self, genislik_px: int = 1400) -> str:
        x0, y0, x1, y1 = self.sinirlar()
        pay = max(x1 - x0, y1 - y0) * 0.03 + 0.1
        x0 -= pay; y0 -= pay; x1 += pay; y1 += pay
        W, H = x1 - x0, y1 - y0
        k = genislik_px / W
        yuk = int(H * k)

        def P(p: Nokta) -> str:
            return f"{(p[0] - x0) * k:.2f},{(y1 - p[1]) * k:.2f}"

        def lw(kat: str) -> float:
            return max(0.6, KATMANLAR[kat][2] * 2.2)

        parcalar = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {genislik_px} {yuk}" '
            f'width="{genislik_px}" height="{yuk}" font-family="Helvetica, Arial, sans-serif">',
            '<defs><pattern id="tar" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
            '<line x1="0" y1="0" x2="0" y2="8" stroke="#555" stroke-width="0.8"/></pattern>'
            '<pattern id="ahs" width="10" height="10" patternUnits="userSpaceOnUse" patternTransform="rotate(30)">'
            '<path d="M0 5 Q2.5 2 5 5 T10 5" fill="none" stroke="#8d5524" stroke-width="0.7"/></pattern></defs>',
            f'<rect width="{genislik_px}" height="{yuk}" fill="white"/>',
        ]
        # önce alanlar, sonra çizgiler, en son yazılar
        sira = {"alan": 0, "daire": 1, "poly": 2, "cizgi": 2, "yay": 2, "yazi": 3}
        for o in sorted(self.ogeler, key=lambda o: sira[o.tur]):
            d = o.veri
            renk = KATMANLAR[o.katman][1]
            dash = ' stroke-dasharray="10,4,2,4"' if d.get("kesikli") else ""
            if o.tur == "cizgi":
                parcalar.append(f'<line x1="{P(d["p1"]).split(",")[0]}" y1="{P(d["p1"]).split(",")[1]}" '
                                f'x2="{P(d["p2"]).split(",")[0]}" y2="{P(d["p2"]).split(",")[1]}" '
                                f'stroke="{renk}" stroke-width="{lw(o.katman)}"{dash}/>')
            elif o.tur == "poly":
                etiket = "polygon" if d["kapali"] else "polyline"
                parcalar.append(f'<{etiket} points="{" ".join(P(p) for p in d["pts"])}" fill="none" '
                                f'stroke="{renk}" stroke-width="{lw(o.katman)}"{dash}/>')
            elif o.tur == "daire":
                c = P(d["m"]).split(",")
                dolgu = renk if d["dolu"] else (KATMANLAR[o.katman][3] or "none")
                if o.katman == "AKS":
                    dolgu = "white"
                parcalar.append(f'<circle cx="{c[0]}" cy="{c[1]}" r="{d["r"] * k:.2f}" fill="{dolgu}" '
                                f'stroke="{renk}" stroke-width="{lw(o.katman)}"/>')
            elif o.tur == "yay":
                m, r = d["m"], d["r"]
                a1, a2 = math.radians(d["a1"]), math.radians(d["a2"])
                p1 = (m[0] + r * math.cos(a1), m[1] + r * math.sin(a1))
                p2 = (m[0] + r * math.cos(a2), m[1] + r * math.sin(a2))
                buyuk = 1 if ((d["a2"] - d["a1"]) % 360) > 180 else 0
                parcalar.append(f'<path d="M{P(p1)} A{r * k:.2f},{r * k:.2f} 0 {buyuk} 0 {P(p2)}" fill="none" '
                                f'stroke="{renk}" stroke-width="{lw(o.katman)}"/>')
            elif o.tur == "alan":
                yol = "M" + " L".join(P(p) for p in d["dis"]) + " Z"
                for r in d["delikler"]:
                    yol += " M" + " L".join(P(p) for p in r) + " Z"
                dolgu = KATMANLAR[o.katman][3] or "none"
                parcalar.append(f'<path d="{yol}" fill="{dolgu}" fill-rule="evenodd" stroke="{renk if d["kontur"] else "none"}" '
                                f'stroke-width="{lw(o.katman)}"/>')
                if o.katman in ("BETONARME", "TEMEL"):
                    parcalar.append(f'<path d="{yol}" fill="url(#tar)" fill-rule="evenodd" stroke="none"/>')
                if o.katman == "AHSAP":
                    parcalar.append(f'<path d="{yol}" fill="url(#ahs)" fill-rule="evenodd" stroke="none"/>')
            elif o.tur == "yazi":
                c = P(d["p"]).split(",")
                anchor = {"orta": "middle", "sol": "start", "sag": "end"}[d["hiza"]]
                metin = (d["metin"].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
                parcalar.append(f'<text x="{c[0]}" y="{c[1]}" font-size="{d["h"] * k:.2f}" fill="{renk}" '
                                f'text-anchor="{anchor}" dominant-baseline="middle" '
                                f'transform="rotate({-d["aci"]:.2f} {c[0]} {c[1]})">{metin}</text>')
        parcalar.append("</svg>")
        return "\n".join(parcalar)

    def kaydet(self, klasor: str, ad: str, png: bool = True) -> dict:
        os.makedirs(klasor, exist_ok=True)
        dxf = self.dxf_kaydet(os.path.join(klasor, ad + ".dxf"))
        svg_yol = os.path.join(klasor, ad + ".svg")
        svg = self.svg_metni()
        with open(svg_yol, "w", encoding="utf-8") as f:
            f.write(svg)
        sonuc = {"dxf": os.path.abspath(dxf), "svg": os.path.abspath(svg_yol)}
        if png:
            try:
                import cairosvg  # isteğe bağlı
                png_yol = os.path.join(klasor, ad + ".png")
                cairosvg.svg2png(bytestring=svg.encode(), write_to=png_yol)
                sonuc["png"] = os.path.abspath(png_yol)
            except Exception:  # cairosvg yoksa PNG atlanır
                pass
        return sonuc


def _olcu_metni(L: float) -> str:
    cm = L * 100
    return f"{cm:.0f}" if abs(cm - round(cm)) < 0.05 else f"{cm:.1f}"


def cikti_klasoru() -> str:
    """Çizimlerin kaydedileceği klasör: ARCHITECT_TR_CIKTI ortam değişkeni ya da ./architect-cizimler."""
    return os.environ.get("ARCHITECT_TR_CIKTI", os.path.join(os.getcwd(), "architect-cizimler"))


def dosya_adi(metin: str) -> str:
    tablo = str.maketrans("çğıöşüÇĞİÖŞÜ ", "cgiosuCGIOSU_")
    return "".join(c for c in metin.translate(tablo) if c.isalnum() or c in "_-").lower()[:60] or "cizim"


def esit_aralik(bas: float, bit: float, adim: float) -> Iterable[float]:
    n = max(1, round((bit - bas) / adim))
    for i in range(n + 1):
        yield bas + (bit - bas) * i / n
