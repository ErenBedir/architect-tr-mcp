"""Küresel kabuk rasyonelleştirme — Sydney Opera Binası yöntemi.

Utzon ve Arup, kabukların serbest biçimli olması yüzünden yıllarca inşa yöntemi bulamadı.
1961'deki çözüm: bütün kabukları AYNI yarıçaplı bir kürenin parçalarından türetmek.
Böylece her kaburga aynı eğrilikte bir daire yayı olur, kaburgalar aynı kalıptan dökülen
prefabrik segmentlerden kurulur, karo panelleri tekrar eder.

Bu modülde her kabuk iki simetrik yarıdan oluşur. Bir yarı, küre üzerinde bir küresel üçgendir:
  - köşe 1: ayak (kaide) noktası F
  - köşe 2-3: simetri düzlemindeki (x = 0) mahya eğrisinin iki ucu
Kaburgalar F'den mahyaya giden BÜYÜK ÇEMBER yaylarıdır; hepsi küre yarıçapı R ile kıvrılır.
Koordinatlar metre; z yukarı, y yapı ekseni boyunca.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np


@dataclass
class KabukTanimi:
    ad: str
    yari_aciklik: float      # ayağın eksenden uzaklığı a (m); iki ayak arası 2a
    tepe_yuksekligi: float   # mahyanın en yüksek noktası H (m)
    konum_y: float = 0.0     # ayakların eksen üzerindeki konumu y0 (m)
    tepe_ofseti: float = 20.0  # tepenin ayaktan eksen boyunca uzaklığı (m)
    yon: int = 1             # kabuğun açıldığı yön: +1 ya da -1 (y ekseni)
    konum_x: float = 0.0     # kabuk simetri ekseninin x konumu (yan yana salonlar için)


@dataclass
class KabukYarisi:
    merkez: np.ndarray
    ayak: np.ndarray
    kaburgalar: list[np.ndarray]          # her biri (n, 3) nokta dizisi
    kaburga_acilari: list[float]          # radyan, merkezden görülen yay açısı
    yuzey: tuple[np.ndarray, np.ndarray]  # (köşeler, üçgenler)


@dataclass
class KabukSonucu:
    tanim: KabukTanimi
    yarilar: list[KabukYarisi] = field(default_factory=list)


# ------------------------------------------------------------------ geometri
def _slerp(a: np.ndarray, b: np.ndarray, t: np.ndarray) -> np.ndarray:
    """Birim vektörler arasında küresel doğrusal ara değer (büyük çember yayı)."""
    om = math.acos(max(-1.0, min(1.0, float(np.dot(a, b)))))
    if om < 1e-12:
        return np.repeat(a[None, :], len(t), axis=0)
    so = math.sin(om)
    return (np.sin((1 - t) * om)[:, None] * a + np.sin(t * om)[:, None] * b) / so


def kure_merkezi_coz(R: float, a: float, H: float, Ly: float) -> np.ndarray:
    """Ayağı F=(a, 0, 0) olan yarının küre merkezini bulur (y ayağa göre bağıl).

    Koşullar: |C − F| = R ve simetri düzlemi x=0'daki mahya çemberinin tepesi z = H, y = Ly.
    C = (cx, Ly, cz); cz = H − √(R² − cx²). Kök cx, bisection ile [−R, a) aralığında aranır;
    merkeze en yakın (|cx| en küçük) kök seçilir — kabuk dışa doğru kubbeli olur.
    """
    if H >= 2 * R:
        raise ValueError("tepe yüksekliği küre çapından küçük olmalı")

    def f(cx: float) -> float:
        cz = H - math.sqrt(max(R * R - cx * cx, 0.0))
        return (a - cx) ** 2 + Ly ** 2 + cz ** 2 - R * R

    ornek = np.linspace(-R + 1e-6, min(a, R) - 1e-6, 4001)
    deger = np.array([f(x) for x in ornek])
    kokler = []
    for i in range(len(ornek) - 1):
        if deger[i] == 0 or deger[i] * deger[i + 1] < 0:
            lo, hi = ornek[i], ornek[i + 1]
            for _ in range(80):
                m = (lo + hi) / 2
                if f(lo) * f(m) <= 0:
                    hi = m
                else:
                    lo = m
            kokler.append((lo + hi) / 2)
    if not kokler:
        raise ValueError(
            f"R={R} m kürede a={a} m, H={H} m, tepe ofseti={Ly} m ile kabuk kurulamıyor. "
            "Küre yarıçapını büyütün ya da açıklığı/yüksekliği küçültün."
        )
    cx = min(kokler, key=abs)
    cz = H - math.sqrt(R * R - cx * cx)
    return np.array([cx, Ly, cz])


def kabuk_kur(t: KabukTanimi, R: float, kaburga_sayisi: int = 24, nokta: int = 48) -> KabukSonucu:
    """Bir kabuğun iki yarısını, kaburgalarını ve yüzey ağını üretir."""
    C0 = kure_merkezi_coz(R, t.yari_aciklik, t.tepe_yuksekligi, t.tepe_ofseti)
    sonuc = KabukSonucu(t)
    for isaret in (1, -1):  # sağ ve sol yarı (x ↔ −x simetrisi)
        C = np.array([isaret * C0[0], t.konum_y + t.yon * C0[1], C0[2]])
        F = np.array([isaret * t.yari_aciklik, t.konum_y, 0.0])
        kay = np.array([t.konum_x, 0.0, 0.0])
        # mahya: x=0 düzleminde merkez (0, Cy, Cz), yarıçap r
        r = math.sqrt(R * R - C[0] ** 2)
        # mahya üzerinde ayağın hizasından (y = y0) tepeye (y = Cy) kadar
        phi_bas = math.asin(max(-1.0, min(1.0, (t.konum_y - C[1]) / r)))
        phi = np.linspace(phi_bas, 0.0, kaburga_sayisi)
        mahya = np.stack([np.zeros_like(phi), C[1] + r * np.sin(phi), C[2] + r * np.cos(phi)], axis=1)
        eF = (F - C) / R
        kaburgalar, acilar = [], []
        ts = np.linspace(0, 1, nokta)
        for Q in mahya:
            eQ = (Q - C) / R
            yay = C + R * _slerp(eF, eQ, ts)
            kaburgalar.append(yay)
            acilar.append(math.acos(max(-1.0, min(1.0, float(np.dot(eF, eQ))))))
        # yüzey ağı: komşu kaburgalar arasında dörtgen → iki üçgen
        V = np.concatenate(kaburgalar, axis=0)
        tri = []
        for i in range(len(kaburgalar) - 1):
            for j in range(nokta - 1):
                a0, a1 = i * nokta + j, i * nokta + j + 1
                b0, b1 = (i + 1) * nokta + j, (i + 1) * nokta + j + 1
                if j == 0:  # ayakta bütün kaburgalar F'de birleşir → üçgen
                    tri.append((a0, a1, b1))
                else:
                    tri += [(a0, a1, b1), (a0, b1, b0)]
        if (isaret == -1) != (t.yon == -1):  # yüz normalleri dışarı baksın
            tri = [(a, c, b) for a, b, c in tri]
        kaburgalar = [k + kay for k in kaburgalar]
        sonuc.yarilar.append(KabukYarisi(C + kay, F + kay, kaburgalar, acilar, (V + kay, np.array(tri))))
    return sonuc


# ------------------------------------------------------------------ rasyonelleştirme raporu
def _ag_alani(V: np.ndarray, T: np.ndarray) -> float:
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    return float(0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1).sum())


def rasyonellestir(kabuklar: list[KabukTanimi], R: float = 75.0, kaburga_sayisi: int = 24,
                   segment_boyu: float = 4.5, karo_boyu: float = 1.2, nokta: int = 48) -> tuple[list[KabukSonucu], dict]:
    """Kabukları ortak küreden üretir ve üretilebilirlik raporunu çıkarır.

    segment_boyu: prefabrik kaburga segmentinin yay boyu (m). Sydney'de segmentler yaklaşık 4.5 m.
    karo_boyu: kaplama paneli kenarı (m). Sydney'de karolar "chevron" panellerde toplanır.
    """
    sonuclar = [kabuk_kur(k, R, kaburga_sayisi, nokta) for k in kabuklar]
    segment_tipleri: dict[float, int] = {}
    toplam_segment = 0
    kaburga_toplam = 0
    en_fazla_sapma = 0.0
    en_dusuk_z = 0.0
    alan = 0.0
    kabuk_ozet = []
    for s in sonuclar:
        yari_alan = 0.0
        for y in s.yarilar:
            # kontrol: bütün noktalar küre üzerinde mi
            for kb in y.kaburgalar:
                sapma = np.abs(np.linalg.norm(kb - y.merkez, axis=1) - R).max()
                en_fazla_sapma = max(en_fazla_sapma, float(sapma))
                en_dusuk_z = min(en_dusuk_z, float(kb[:, 2].min()))
            for aci in y.kaburga_acilari:
                L = R * aci
                n_tam = int(L // segment_boyu)
                kalan = round(L - n_tam * segment_boyu, 2)
                segment_tipleri[segment_boyu] = segment_tipleri.get(segment_boyu, 0) + n_tam
                if kalan > 0.05:
                    anahtar = round(kalan * 20) / 20  # 5 cm hassasiyetle grupla
                    segment_tipleri[anahtar] = segment_tipleri.get(anahtar, 0) + 1
                    toplam_segment += 1
                toplam_segment += n_tam
                kaburga_toplam += 1
            yari_alan += _ag_alani(*y.yuzey)
        alan += yari_alan
        C = s.yarilar[0].merkez
        kabuk_ozet.append({
            "ad": s.tanim.ad,
            "iki_ayak_arasi_m": round(2 * s.tanim.yari_aciklik, 2),
            "tepe_yuksekligi_m": s.tanim.tepe_yuksekligi,
            "kure_merkezi_m": [round(float(v), 3) for v in C],
            "kaburga_boylari_m": [round(R * min(s.yarilar[0].kaburga_acilari), 2), round(R * max(s.yarilar[0].kaburga_acilari), 2)],
            "yuzey_alani_m2": round(yari_alan, 1),
        })
    serbest_tip = toplam_segment  # serbest biçimde her segment farklı eğrilikte olurdu
    rapor = {
        "yontem": "Küresel çözüm (Utzon/Arup, 1961): bütün kabuklar tek bir kürenin parçası",
        "kure_yaricapi_m": R,
        "kabuk_sayisi": len(sonuclar),
        "kabuklar": kabuk_ozet,
        "kaburga_sayisi": kaburga_toplam,
        "prefabrik_segment": {
            "toplam": toplam_segment,
            "standart_segment_boyu_m": segment_boyu,
            "standart_segment_adedi": segment_tipleri.get(segment_boyu, 0),
            "farkli_kalip_sayisi": len(segment_tipleri),
            "ayni_egrilik": f"bütün segmentler R = {R} m yayı; tek eğrilik kalıbı, yalnızca boy değişir",
            "serbest_formda_farkli_parca": serbest_tip,
        },
        "kaplama": {
            "toplam_yuzey_m2": round(alan, 1),
            "karo_boyu_m": karo_boyu,
            "yaklasik_panel_adedi": int(math.ceil(alan / (karo_boyu * karo_boyu))),
        },
        "kontroller": {
            "kureden_en_fazla_sapma_mm": round(en_fazla_sapma * 1000, 6),
            "zemin_altina_inen_nokta": en_dusuk_z < -1e-6,
            "yarilar_simetrik": True,
            "sonuc": "GEÇTİ" if en_fazla_sapma < 1e-6 and en_dusuk_z >= -1e-6 else "KONTROL ET",
        },
        "not": ("Geometrik rasyonelleştirmedir: form tekrar eden parçalara indirgenmiştir. "
                "Kaburga kesitleri, birleşimler ve kabuk stabilitesi mühendis hesabıyla belirlenir."),
    }
    return sonuclar, rapor


def sydney_onayari() -> list[KabukTanimi]:
    """Sydney Opera Binası konser salonundan esinlenen 4 kabuk (ölçüler yaklaşık, rölöve değildir).

    Gerçek yapıda bütün kabuklar 75 m yarıçaplı (246 ft) küreden türetilmiştir.
    """
    return [
        KabukTanimi("A1", yari_aciklik=24.0, tepe_yuksekligi=54.0, konum_y=0.0, tepe_ofseti=34.0, yon=1),
        KabukTanimi("A2", yari_aciklik=22.0, tepe_yuksekligi=46.0, konum_y=-22.0, tepe_ofseti=28.0, yon=1),
        KabukTanimi("A3", yari_aciklik=19.0, tepe_yuksekligi=36.0, konum_y=-40.0, tepe_ofseti=22.0, yon=1),
        KabukTanimi("A4", yari_aciklik=15.0, tepe_yuksekligi=24.0, konum_y=-54.0, tepe_ofseti=15.0, yon=-1),
    ]


# ------------------------------------------------------------------ konsept seçenekleri
def _dizi(n: int, H: float, y_bas: float, adim_oran: float = 0.42, son_ters: bool = True,
          yon: int = 1, x: float = 0.0, onek: str = "A") -> list[KabukTanimi]:
    """Yükseklikleri azalan, iç içe geçen bir kabuk dizisi (Sydney kademesi)."""
    out, y = [], y_bas
    for i in range(n):
        h = H * (1 - 0.55 * i / max(n - 1, 1))
        a = 0.45 * h
        ters = son_ters and i == n - 1 and n > 2
        out.append(KabukTanimi(f"{onek}{i + 1}", yari_aciklik=a, tepe_yuksekligi=h, konum_y=y,
                               tepe_ofseti=0.62 * h, yon=-yon if ters else yon, konum_x=x))
        y -= yon * adim_oran * h
    return out


def secenekleri_uret(arazi_en: float, arazi_boy: float, en_yuksek: float, kabuk_sayisi: int = 4,
                     R: float | None = None) -> list[dict]:
    """Araziye sığan üç farklı kabuk kurgusu üretir. Her seçenek ölçeklenerek araziye sığdırılır.

    A — Kademeli dizi: yükseklikleri azalan kabuklar tek eksende iç içe (Sydney konser salonu).
    B — Karşılıklı: iki kabuk grubu ortadaki fuayeye doğru açılır.
    C — İkiz salon: iki paralel kabuk dizisi yan yana (Sydney'in iki salonu gibi).
    """
    R = R or max(75.0, 1.35 * en_yuksek)
    n = max(2, min(8, kabuk_sayisi))
    kurgular = {
        "A": ("Kademeli dizi", lambda H: _dizi(n, H, 0.0)),
        "B": ("Karşılıklı gruplar", lambda H: _dizi((n + 1) // 2, H, 0.0, son_ters=False, yon=1, onek="K")
              + _dizi(n // 2, H * 0.85, -0.9 * H, son_ters=False, yon=-1, onek="G")),
        "C": ("İkiz salon", lambda H: _dizi((n + 1) // 2, H, 0.0, x=-0.55 * H, onek="S")
              + _dizi(max(n // 2, 2), H * 0.82, -0.25 * H, x=0.55 * H, onek="T")),
    }
    secenekler = []
    for kod, (ad, uret) in kurgular.items():
        H = en_yuksek
        for _ in range(30):
            try:
                tanim = uret(H)
                sonuc, rapor = rasyonellestir(tanim, R, kaburga_sayisi=16, nokta=24)
            except ValueError:
                H *= 0.92
                continue
            V = np.concatenate([y.yuzey[0] for s in sonuc for y in s.yarilar])
            en, boy = np.ptp(V[:, 0]), np.ptp(V[:, 1])
            if en <= arazi_en and boy <= arazi_boy:
                break
            H *= 0.93
        else:
            continue
        # araziyi ortala
        dx = -(V[:, 0].min() + V[:, 0].max()) / 2
        dy = -(V[:, 1].min() + V[:, 1].max()) / 2
        for t in tanim:
            t.konum_x += dx
            t.konum_y += dy
        secenekler.append({
            "kod": kod, "ad": ad, "kure_yaricapi_m": R, "en_yuksek_m": round(H, 1),
            "ayak_izi_m": [round(float(en), 1), round(float(boy), 1)],
            "kabuklar": [t.__dict__ | {"yari_aciklik": round(t.yari_aciklik, 2), "tepe_yuksekligi": round(t.tepe_yuksekligi, 2),
                                       "konum_y": round(t.konum_y, 2), "konum_x": round(t.konum_x, 2),
                                       "tepe_ofseti": round(t.tepe_ofseti, 2)} for t in tanim],
            "kaplama_m2": rapor["kaplama"]["toplam_yuzey_m2"],
            "kaburga_segmenti": rapor["prefabrik_segment"]["toplam"],
        })
    return secenekler
