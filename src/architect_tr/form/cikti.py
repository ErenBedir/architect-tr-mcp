"""Form modülü çıktıları: 3B DXF (AutoCAD), IFC4 (Revit/ArchiCAD), 3B HTML görüntüleyici,
PNG önizleme ve 2B paftalar (plan, görünüş, kaburga kalıbı)."""

from __future__ import annotations

import json
import math
import os
import time
import uuid

import numpy as np

from ..cizim import Cizim
from .kabuk import KabukSonucu

KABUK_RENK = 254  # açık gri
KABURGA_RENK = 8


# ------------------------------------------------------------------ 3B DXF
def dxf_3b(sonuclar: list[KabukSonucu], yol: str, kaburga_adim: int = 1) -> str:
    """Her kabuk yarısı MESH, her kaburga 3B polyline olarak; katman adları KABUK-A1 / KABURGA-A1."""
    import logging

    import ezdxf
    from ezdxf import units

    logging.getLogger("ezdxf").setLevel(logging.WARNING)
    doc = ezdxf.new("R2018")
    doc.units = units.M
    msp = doc.modelspace()
    for s in sonuclar:
        kk, kb = f"KABUK-{s.tanim.ad}", f"KABURGA-{s.tanim.ad}"
        doc.layers.add(kk, color=KABUK_RENK)
        doc.layers.add(kb, color=KABURGA_RENK)
        for y in s.yarilar:
            V, T = y.yuzey
            mesh = msp.add_mesh(dxfattribs={"layer": kk})
            with mesh.edit_data() as md:
                md.vertices = [tuple(map(float, v)) for v in V]
                md.faces = [tuple(map(int, f)) for f in T]
            for k in y.kaburgalar[::kaburga_adim]:
                msp.add_polyline3d([tuple(map(float, p)) for p in k], dxfattribs={"layer": kb})
    doc.layers.add("ZEMIN", color=8)
    xs = np.concatenate([np.concatenate(y.yuzey[0][:, :1]) for s in sonuclar for y in s.yarilar])
    ys = np.concatenate([np.concatenate(y.yuzey[0][:, 1:2]) for s in sonuclar for y in s.yarilar])
    pay = 10
    msp.add_lwpolyline([(xs.min() - pay, ys.min() - pay), (xs.max() + pay, ys.min() - pay),
                        (xs.max() + pay, ys.max() + pay), (xs.min() - pay, ys.max() + pay)], close=True,
                       dxfattribs={"layer": "ZEMIN"})
    doc.saveas(yol)
    return yol


# ------------------------------------------------------------------ IFC4
def _guid() -> str:
    import ifcopenshell.guid

    return ifcopenshell.guid.compress(uuid.uuid4().hex)


def _kaburga_tupu(nokta: np.ndarray, merkez: np.ndarray, en: float, derinlik: float) -> tuple[np.ndarray, list]:
    """Kaburgayı dikdörtgen kesitli bir tüp ağına çevirir: kesit, küre yüzeyinden içeri doğru."""
    n = len(nokta)
    V = []
    for i, p in enumerate(nokta):
        t = nokta[min(i + 1, n - 1)] - nokta[max(i - 1, 0)]
        t /= np.linalg.norm(t)
        nr = (p - merkez) / np.linalg.norm(p - merkez)  # küre normali (dışa)
        b = np.cross(t, nr)
        b /= np.linalg.norm(b)
        for u, v in ((-1, 0), (1, 0), (1, -1), (-1, -1)):
            V.append(p + b * u * en / 2 + nr * v * derinlik)
    F = []
    for i in range(n - 1):
        for k in range(4):
            a, b2 = i * 4 + k, i * 4 + (k + 1) % 4
            c, d = (i + 1) * 4 + (k + 1) % 4, (i + 1) * 4 + k
            F += [(a, b2, c), (a, c, d)]
    F += [(0, 2, 1), (0, 3, 2)]
    m = (n - 1) * 4
    F += [(m, m + 1, m + 2), (m, m + 2, m + 3)]
    return np.array(V), F


def ifc_yaz(sonuclar: list[KabukSonucu], yol: str, proje_adi: str = "Kabuk projesi",
            kaburga_kesiti: tuple[float, float] = (0.6, 1.2), kaburgalar: bool = True) -> str:
    """IFC4 dosyası: kabuk yüzeyleri IfcRoof, kaburgalar IfcMember (üçgen yüzey ağı ile).
    Revit 'IFC aç' ya da 'IFC bağla' ile, ArchiCAD doğrudan açar."""
    import ifcopenshell

    f = ifcopenshell.file(schema="IFC4")
    simdi = int(time.time())
    kisi = f.create_entity("IfcPerson", FamilyName="architect-tr-mcp")
    org = f.create_entity("IfcOrganization", Name="architect-tr-mcp")
    po = f.create_entity("IfcPersonAndOrganization", ThePerson=kisi, TheOrganization=org)
    app = f.create_entity("IfcApplication", ApplicationDeveloper=org, Version="0.3", ApplicationFullName="architect-tr-mcp",
                          ApplicationIdentifier="architect-tr-mcp")
    sahip = f.create_entity("IfcOwnerHistory", OwningUser=po, OwningApplication=app, ChangeAction="ADDED", CreationDate=simdi)

    def nokta(x, y, z):
        return f.create_entity("IfcCartesianPoint", Coordinates=(float(x), float(y), float(z)))

    eksen = f.create_entity("IfcAxis2Placement3D", Location=nokta(0, 0, 0))
    baglam = f.create_entity("IfcGeometricRepresentationContext", ContextIdentifier="Model", ContextType="Model",
                             CoordinateSpaceDimension=3, Precision=1e-5, WorldCoordinateSystem=eksen)
    govde = f.create_entity("IfcGeometricRepresentationSubContext", ContextIdentifier="Body", ContextType="Model",
                            ParentContext=baglam, TargetView="MODEL_VIEW")
    birimler = f.create_entity("IfcUnitAssignment", Units=[
        f.create_entity("IfcSIUnit", UnitType="LENGTHUNIT", Name="METRE"),
        f.create_entity("IfcSIUnit", UnitType="AREAUNIT", Name="SQUARE_METRE"),
        f.create_entity("IfcSIUnit", UnitType="VOLUMEUNIT", Name="CUBIC_METRE"),
        f.create_entity("IfcSIUnit", UnitType="PLANEANGLEUNIT", Name="RADIAN"),
    ])
    proje = f.create_entity("IfcProject", GlobalId=_guid(), OwnerHistory=sahip, Name=proje_adi,
                            RepresentationContexts=[baglam], UnitsInContext=birimler)

    def yerlesim(ust=None):
        return f.create_entity("IfcLocalPlacement", PlacementRelTo=ust,
                               RelativePlacement=f.create_entity("IfcAxis2Placement3D", Location=nokta(0, 0, 0)))

    arsa_y = yerlesim()
    arsa = f.create_entity("IfcSite", GlobalId=_guid(), OwnerHistory=sahip, Name="Arazi", ObjectPlacement=arsa_y,
                           CompositionType="ELEMENT")
    bina_y = yerlesim(arsa_y)
    bina = f.create_entity("IfcBuilding", GlobalId=_guid(), OwnerHistory=sahip, Name=proje_adi, ObjectPlacement=bina_y,
                           CompositionType="ELEMENT")
    kat_y = yerlesim(bina_y)
    kat = f.create_entity("IfcBuildingStorey", GlobalId=_guid(), OwnerHistory=sahip, Name="Zemin", ObjectPlacement=kat_y,
                          Elevation=0.0, CompositionType="ELEMENT")
    f.create_entity("IfcRelAggregates", GlobalId=_guid(), OwnerHistory=sahip, RelatingObject=proje, RelatedObjects=[arsa])
    f.create_entity("IfcRelAggregates", GlobalId=_guid(), OwnerHistory=sahip, RelatingObject=arsa, RelatedObjects=[bina])
    f.create_entity("IfcRelAggregates", GlobalId=_guid(), OwnerHistory=sahip, RelatingObject=bina, RelatedObjects=[kat])

    beyaz = f.create_entity("IfcSurfaceStyle", Name="Kabuk karo", Side="BOTH", Styles=[
        f.create_entity("IfcSurfaceStyleShading", SurfaceColour=f.create_entity("IfcColourRgb", Red=0.94, Green=0.93, Blue=0.88))])
    beton = f.create_entity("IfcSurfaceStyle", Name="Kaburga beton", Side="BOTH", Styles=[
        f.create_entity("IfcSurfaceStyleShading", SurfaceColour=f.create_entity("IfcColourRgb", Red=0.62, Green=0.62, Blue=0.6))])

    def ag(V, T, stil):
        noktalar = f.create_entity("IfcCartesianPointList3D", CoordList=[tuple(map(float, v)) for v in V])
        yuz = f.create_entity("IfcTriangulatedFaceSet", Coordinates=noktalar, Closed=False,
                              CoordIndex=[tuple(int(i) + 1 for i in t) for t in T])
        f.create_entity("IfcStyledItem", Item=yuz, Styles=[stil])
        temsil = f.create_entity("IfcShapeRepresentation", ContextOfItems=govde, RepresentationIdentifier="Body",
                                 RepresentationType="Tessellation", Items=[yuz])
        return f.create_entity("IfcProductDefinitionShape", Representations=[temsil])

    elemanlar = []
    for s in sonuclar:
        for i, y in enumerate(s.yarilar):
            V, T = y.yuzey
            cati = f.create_entity("IfcRoof", GlobalId=_guid(), OwnerHistory=sahip, Name=f"Kabuk {s.tanim.ad}-{'RL'[i]}",
                                   ObjectPlacement=yerlesim(kat_y), Representation=ag(V, T, beyaz), PredefinedType="DOME_ROOF")
            elemanlar.append(cati)
            if kaburgalar:
                for j, kb in enumerate(y.kaburgalar):
                    TV, TT = _kaburga_tupu(kb, y.merkez, *kaburga_kesiti)
                    elemanlar.append(f.create_entity("IfcMember", GlobalId=_guid(), OwnerHistory=sahip,
                                                      Name=f"Kaburga {s.tanim.ad}-{'RL'[i]}-{j + 1:02d}",
                                                      ObjectPlacement=yerlesim(kat_y), Representation=ag(TV, TT, beton),
                                                      PredefinedType="MEMBER"))
    f.create_entity("IfcRelContainedInSpatialStructure", GlobalId=_guid(), OwnerHistory=sahip,
                    RelatedElements=elemanlar, RelatingStructure=kat)
    f.write(yol)
    return yol


# ------------------------------------------------------------------ önizleme
def onizleme_png(sonuclar: list[KabukSonucu], yol: str, baslik: str = "", aci: tuple[float, float] = (14, -40),
                 kaburga_adim: int = 2) -> str:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    fig = plt.figure(figsize=(11, 7), facecolor="white")
    ax = fig.add_subplot(111, projection="3d")
    isik = np.array([0.4, -0.6, 0.7])
    isik /= np.linalg.norm(isik)
    tum = []
    for s in sonuclar:
        for y in s.yarilar:
            V, T = y.yuzey
            tri = V[T]
            n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
            n /= np.linalg.norm(n, axis=1)[:, None] + 1e-12
            parlak = 0.55 + 0.45 * np.abs(n @ isik)
            renk = np.stack([0.95 * parlak, 0.93 * parlak, 0.87 * parlak, np.ones_like(parlak)], axis=1)
            ax.add_collection3d(Poly3DCollection(tri, facecolors=renk, edgecolor="none"))
            for kb in y.kaburgalar[::kaburga_adim]:
                ax.plot(*kb.T, color="#6b6b66", lw=0.35)
            tum.append(V)
    V = np.concatenate(tum)
    mn, mx = V.min(0), V.max(0)
    orta = (mn + mx) / 2
    olc = (mx - mn).max() / 2 * 1.05
    ax.set_xlim(orta[0] - olc, orta[0] + olc)
    ax.set_ylim(orta[1] - olc, orta[1] + olc)
    ax.set_zlim(0, olc * 2 * 0.62)
    ax.set_box_aspect((1, 1, 0.62))
    ax.view_init(*aci)
    xx, yy = np.meshgrid(np.linspace(orta[0] - olc, orta[0] + olc, 2), np.linspace(orta[1] - olc, orta[1] + olc, 2))
    ax.plot_surface(xx, yy, np.zeros_like(xx), color="#eef1ee", alpha=0.35, zorder=-1, shade=False)
    ax.set_axis_off()
    if baslik:
        ax.set_title(baslik, fontsize=13, fontweight="bold", color="#1d2523", pad=0)
    plt.savefig(yol, dpi=130, bbox_inches="tight", pad_inches=0.05)
    plt.close(fig)
    return yol


def secenek_kolaji(gruplar: list[tuple[str, list[KabukSonucu]]], yol: str) -> str:
    """Konsept seçeneklerini yan yana tek görselde gösterir (A, B, C...)."""
    import matplotlib

    matplotlib.use("Agg")
    from PIL import Image

    parcalar = []
    for i, (ad, s) in enumerate(gruplar):
        p = yol.replace(".png", f"_{i}.png")
        onizleme_png(s, p, ad)
        parcalar.append(Image.open(p).convert("RGB"))
    W = 900
    parcalar = [im.resize((W, int(im.height * W / im.width))) for im in parcalar]
    H = max(im.height for im in parcalar)
    kolaj = Image.new("RGB", (W * len(parcalar), H), "white")
    for i, im in enumerate(parcalar):
        kolaj.paste(im, (i * W, (H - im.height) // 2))
    kolaj.save(yol)
    for i in range(len(parcalar)):
        os.remove(yol.replace(".png", f"_{i}.png"))
    return yol


def html_goruntuleyici(sonuclar: list[KabukSonucu], rapor: dict, yol: str, baslik: str = "Kabuk modeli") -> str:
    """three.js ile döndürülebilir 3B görüntüleyici (tek HTML dosyası)."""
    veri = []
    for s in sonuclar:
        for y in s.yarilar:
            V, T = y.yuzey
            veri.append({"ad": s.tanim.ad, "v": np.round(V, 3).ravel().tolist(), "f": T.ravel().tolist(),
                         "k": [np.round(k, 3).ravel().tolist() for k in y.kaburgalar[::3]]})
    ozet = {
        "R": rapor["kure_yaricapi_m"], "kabuk": rapor["kabuk_sayisi"], "kaburga": rapor["kaburga_sayisi"],
        "segment": rapor["prefabrik_segment"]["toplam"], "kalip": rapor["prefabrik_segment"]["farkli_kalip_sayisi"],
        "alan": rapor["kaplama"]["toplam_yuzey_m2"], "sapma": rapor["kontroller"]["kureden_en_fazla_sapma_mm"],
    }
    html = _HTML.replace("__BASLIK__", baslik).replace("__VERI__", json.dumps(veri)).replace("__OZET__", json.dumps(ozet))
    with open(yol, "w", encoding="utf-8") as fh:
        fh.write(html)
    return yol


_HTML = r"""<!DOCTYPE html>
<html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>__BASLIK__</title>
<style>
html,body{margin:0;height:100%;background:#eef1ef;font-family:Inter,Segoe UI,system-ui,sans-serif;color:#1d2523}
#sahne{position:fixed;inset:0}
.panel{position:fixed;left:16px;top:16px;background:rgba(255,255,255,.92);border:1px solid #dde3e0;border-radius:12px;padding:14px 16px;max-width:300px;box-shadow:0 4px 18px rgba(0,0,0,.06)}
.panel h1{font-size:16px;margin:0 0 8px}.panel dl{display:grid;grid-template-columns:auto auto;gap:4px 14px;margin:0;font-size:13px}
.panel dt{color:#6b7773}.panel dd{margin:0;font-weight:600;text-align:right}
.panel label{display:flex;gap:6px;align-items:center;font-size:13px;margin-top:10px}
.ipucu{position:fixed;right:16px;bottom:14px;font-size:12px;color:#6b7773}
</style></head><body><div id="sahne"></div>
<div class="panel"><h1>__BASLIK__</h1><dl id="ozet"></dl>
<label><input type="checkbox" id="kb" checked> Kaburgaları göster</label>
<label><input type="checkbox" id="kr"> Küre izlerini göster</label></div>
<div class="ipucu">Sol tık: döndür · sağ tık: kaydır · tekerlek: yakınlaş</div>
<script type="importmap">{"imports":{"three":"https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js","three/addons/":"https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/"}}</script>
<script type="module">
import * as THREE from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
const VERI=__VERI__, O=__OZET__;
const ad={R:'Küre yarıçapı',kabuk:'Kabuk',kaburga:'Kaburga',segment:'Prefabrik segment',kalip:'Farklı kalıp boyu',alan:'Kaplama alanı',sapma:'Küreden sapma'};
const birim={R:' m',alan:' m²',sapma:' mm'};
document.getElementById('ozet').innerHTML=Object.keys(ad).map(k=>`<dt>${ad[k]}</dt><dd>${O[k].toLocaleString('tr-TR')}${birim[k]||''}</dd>`).join('');
const kap=document.getElementById('sahne');
const r=new THREE.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});r.setPixelRatio(devicePixelRatio);r.setSize(innerWidth,innerHeight);kap.appendChild(r.domElement);
const s=new THREE.Scene();s.background=new THREE.Color(0xeef1ef);
const k=new THREE.PerspectiveCamera(40,innerWidth/innerHeight,0.5,5000);k.up.set(0,0,1);
const kt=new OrbitControls(k,r.domElement);kt.enableDamping=true;
s.add(new THREE.HemisphereLight(0xffffff,0x9aa39f,1.1));const d=new THREE.DirectionalLight(0xffffff,1.6);d.position.set(60,-90,120);s.add(d);
const mat=new THREE.MeshStandardMaterial({color:0xf3efe4,roughness:.45,metalness:0,side:THREE.DoubleSide});
const kmat=new THREE.LineBasicMaterial({color:0x7a7a72});
const kgrup=new THREE.Group();const kutu=new THREE.Box3();
for(const y of VERI){const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(y.v,3));g.setIndex(y.f);g.computeVertexNormals();
 const m=new THREE.Mesh(g,mat);s.add(m);kutu.expandByObject(m);
 for(const kb of y.k){const lg=new THREE.BufferGeometry();lg.setAttribute('position',new THREE.Float32BufferAttribute(kb,3));kgrup.add(new THREE.Line(lg,kmat));}}
s.add(kgrup);
const c=kutu.getCenter(new THREE.Vector3()),b=kutu.getSize(new THREE.Vector3()),L=Math.max(b.x,b.y,b.z);
const zemin=new THREE.Mesh(new THREE.PlaneGeometry(L*3,L*3),new THREE.MeshStandardMaterial({color:0xe8ece9,roughness:1}));zemin.position.set(c.x,c.y,0);s.add(zemin);
const iz=new THREE.GridHelper(L*3,30,0xd5dbd8,0xdfe4e1);iz.rotation.x=Math.PI/2;iz.position.set(c.x,c.y,0.01);s.add(iz);
k.position.set(c.x+L*1.1,c.y-L*1.3,L*0.75);kt.target.set(c.x,c.y,b.z*0.35);kt.update();
document.getElementById('kb').onchange=e=>kgrup.visible=e.target.checked;
let kure=null;document.getElementById('kr').onchange=e=>{if(!kure){kure=new THREE.Mesh(new THREE.SphereGeometry(O.R,48,32),new THREE.MeshBasicMaterial({color:0x2c7a73,wireframe:true,transparent:true,opacity:.12}));kure.rotation.x=Math.PI/2;kure.position.set(c.x,c.y,b.z-O.R);s.add(kure);}kure.visible=e.target.checked;};
addEventListener('resize',()=>{k.aspect=innerWidth/innerHeight;k.updateProjectionMatrix();r.setSize(innerWidth,innerHeight)});
(function d(){requestAnimationFrame(d);kt.update();r.render(s,k)})();
</script></body></html>"""


# ------------------------------------------------------------------ 2B paftalar
def pafta_2b(sonuclar: list[KabukSonucu], rapor: dict, olcek: int = 500) -> Cizim:
    """Çatı planı (üstten izdüşüm), yan görünüş ve kaburga kalıp detayı tek paftada."""
    from shapely.geometry import MultiPoint
    from shapely.ops import unary_union

    c = Cizim("Kabuk sistemi — çatı planı, görünüş, kaburga kalıbı", olcek)
    R = rapor["kure_yaricapi_m"]
    tum = np.concatenate([y.yuzey[0] for s in sonuclar for y in s.yarilar])
    x0, x1 = tum[:, 0].min(), tum[:, 0].max()
    y0, y1 = tum[:, 1].min(), tum[:, 1].max()
    zmax = tum[:, 2].max()

    # --- çatı planı: her yarının izdüşüm konturu + kaburgalar
    for s in sonuclar:
        golgeler = []
        for y in s.yarilar:
            V = y.yuzey[0]
            golgeler.append(MultiPoint([tuple(p[:2]) for p in V]).convex_hull)
            for kb in y.kaburgalar[::2]:
                c.polyline([tuple(p[:2]) for p in kb], "YARDIMCI")
        g = unary_union(golgeler)
        c.alan(g.buffer(0), "NERVUR")
        m = g.representative_point()
        c.yazi((m.x, m.y), s.tanim.ad, c.yh(3))
    c.aks((0, y1 + 6), (0, y0 - 4), "S")
    c.olcu((x0, y0 - 2), (x1, y0 - 2), -c.yh(6))
    c.olcu((x0 - 2, y1), (x0 - 2, y0), -c.yh(6))
    c.yazi(((x0 + x1) / 2, y1 + c.yh(14)), "ÇATI PLANI", c.yh(3.5))

    # --- yan görünüş (x yönünden bakış): y yatay, z düşey
    ox = x1 + 25 - y0
    for s in sonuclar:
        for y in s.yarilar[:1]:
            for kb in y.kaburgalar:
                c.polyline([(p[1] + ox, p[2]) for p in kb], "BETONARME" if kb is y.kaburgalar[0] else "YARDIMCI")
        h = s.tanim.tepe_yuksekligi
        c.kot((s.yarilar[0].kaburgalar[-1][-1][1] + ox, h), h)
    c.cizgi((y0 + ox - 5, 0), (y1 + ox + 5, 0), "ZEMIN")
    c.yazi(((y0 + y1) / 2 + ox, zmax + c.yh(14)), "YAN GÖRÜNÜŞ", c.yh(3.5))

    # --- kaburga kalıbı (detay 1/50): R yarıçaplı yay, standart segment
    seg = rapor["prefabrik_segment"]["standart_segment_boyu_m"]
    aci = seg / R
    s_det = max(1.0, olcek / 50)
    d = Cizim("detay", int(round(olcek / s_det)))
    sag = R - R * math.cos(aci / 2)
    pts = [(R * math.sin(t), R * math.cos(t) - R * math.cos(aci / 2)) for t in np.linspace(-aci / 2, aci / 2, 40)]
    ust = [(x, yy + 0.6) for x, yy in pts]
    d.polyline(pts + ust[::-1], "BETONARME", kapali=True)
    d.olcu(pts[0], pts[-1], -d.yh(8), metin=f"kiriş {2 * R * math.sin(aci / 2) * 100:.1f}")
    d.olcu((pts[-1][0], 0.6), (pts[-1][0], 0), -d.yh(5), metin="60")
    d.cizgi((0, -0.2), (0, sag + 0.8), "AKS", kesikli=True)
    d.yazi((0, sag + 0.6 + d.yh(10)), f"KABURGA SEGMENT KALIBI 1/{d.olcek}", d.yh(3.5))
    d.yazi((0, sag + 0.6 + d.yh(5)), f"R = {R:.1f} m · yay boyu {seg:.2f} m · ok {sag * 100:.1f} cm", d.yh(2.6))
    d.yazi((0, -d.yh(16)), f"{rapor['prefabrik_segment']['standart_segment_adedi']} standart segment aynı kalıptan; "
                           f"uç parçalar aynı kalıpta stop-end ile", d.yh(2.2))
    dx0, dy0, dx1, _ = d.sinirlar()
    c.yerlestir(d, ox + (y1 - y0) / 2 - (dx0 + dx1) / 2 * s_det, -60 - dy0 * s_det, s_det)
    c.antet()
    return c


def hepsini_kaydet(sonuclar, rapor, klasor: str, ad: str, ifc_kaburga: bool = True) -> dict:
    os.makedirs(klasor, exist_ok=True)
    yol = lambda uz: os.path.abspath(os.path.join(klasor, f"{ad}{uz}"))
    d = {
        "dxf_3b": dxf_3b(sonuclar, yol("_3b.dxf")),
        "ifc": ifc_yaz(sonuclar, yol(".ifc"), ad, kaburgalar=ifc_kaburga),
        "html_3b": html_goruntuleyici(sonuclar, rapor, yol(".html"), ad),
        "onizleme_png": onizleme_png(sonuclar, yol("_onizleme.png"), ad),
    }
    p = pafta_2b(sonuclar, rapor).kaydet(klasor, f"{ad}_pafta")
    d["pafta_dxf"], d["pafta_svg"] = p["dxf"], p["svg"]
    if "png" in p:
        d["pafta_png"] = p["png"]
    with open(yol("_rapor.json"), "w", encoding="utf-8") as fh:
        json.dump(rapor, fh, ensure_ascii=False, indent=1)
    d["rapor_json"] = yol("_rapor.json")
    return d
