"""Taşıyıcı sistem bilgisi ve ön boyutlandırma.

Değerler iki türlüdür ve her sonuçta ayrı gösterilir:
- "yonetmelik": TS 500 (2000) ve TBDY 2018'de yazan alt/üst sınırlar.
- "pratik": ders kitaplarında ve uygulamada kullanılan başlangıç oranları.
  Bunlar yönetmelik değildir, ilk çizim için makul bir boyut verir.

Bu modül statik hesap yapmaz. Sonuçlar mimari ön tasarım içindir; kesin boyutlar
inşaat mühendisinin hesabıyla belirlenir.
"""

from __future__ import annotations

import math

UYARI = ("Ön boyutlandırmadır, statik hesap değildir. Kesin kesitler inşaat mühendisinin "
         "TS 500, TBDY 2018 ve ilgili yönetmeliklere göre yapacağı hesapla belirlenir.")


def _yukari(x: float, adim: float) -> float:
    return round(math.ceil(x / adim - 1e-9) * adim, 4)


# =================================================================== döşemeler
def doseme_on_boyut(
    tur: str,
    kisa_aciklik_m: float,
    uzun_aciklik_m: float | None = None,
    mesnet: str = "surekli",
    surekli_kenar_orani: float = 0.5,
    nervur_aks_araligi_m: float = 0.80,
    nervur_genisligi_m: float = 0.12,
    deprem_bolgesi: bool = True,
) -> dict:
    """tur: plak | disli | kaset | kirissiz. Açıklıklar serbest (net) açıklık, metre.

    mesnet: basit | surekli | konsol. surekli_kenar_orani: iki yönlü plakta sürekli
    kenarların çevreye oranı (αs, 0-1).
    """
    ls = kisa_aciklik_m
    ll = uzun_aciklik_m or kisa_aciklik_m
    if ll < ls:
        ls, ll = ll, ls
    if ls <= 0:
        raise ValueError("açıklık pozitif olmalı")
    m = ll / ls
    s: dict = {"tur": tur, "kisa_aciklik_m": ls, "uzun_aciklik_m": ll, "uzun_kisa_orani": round(m, 2)}
    kurallar: list[str] = []

    if tur == "plak":
        if m > 2 or mesnet == "konsol":
            bolen = {"basit": 25, "surekli": 30, "konsol": 12}[mesnet]
            h = max(ls / bolen, 0.08)
            s["calisma"] = "tek doğrultuda (uzun/kısa > 2)" if mesnet != "konsol" else "konsol"
            kurallar.append(f"Tek doğrultulu plak: h ≥ ln/{bolen}, h ≥ 80 mm (TS 500 11.2)")
        else:
            a = min(max(surekli_kenar_orani, 0.0), 1.0)
            h = max(ls / (15 + 20 / m) * (1 - a / 4), 0.08)
            s["calisma"] = "iki doğrultuda"
            kurallar.append("İki doğrultulu plak: h ≥ lsn/(15+20/m)·(1−αs/4), h ≥ 80 mm (TS 500 11.4)")
        s["kalinlik_m"] = _yukari(h, 0.01)

    elif tur in ("disli", "kaset"):
        net = nervur_aks_araligi_m - nervur_genisligi_m
        plak = max(0.05, net / 10, 0.07 if deprem_bolgesi else 0.0)
        bolen = {"basit": 20, "surekli": 25, "konsol": 10}[mesnet]
        h_top = max(ls / bolen, plak + 0.15)
        s.update({
            "calisma": "tek doğrultuda nervürlü" if tur == "disli" else "iki doğrultuda nervürlü (kaset/ızgara)",
            "nervur_aks_araligi_m": nervur_aks_araligi_m,
            "nervur_genisligi_m": nervur_genisligi_m,
            "nervurler_arasi_net_m": round(net, 3),
            "ust_plak_kalinligi_m": _yukari(plak, 0.01),
            "toplam_yukseklik_m": _yukari(h_top, 0.05),
        })
        sorunlar = []
        if net > 0.70 + 1e-9:
            sorunlar.append("Nervürler arası net açıklık 70 cm'yi aşıyor; nervürlü döşeme sayılmaz, kirişli plak gibi tasarlanır.")
        if nervur_genisligi_m < 0.10 - 1e-9:
            sorunlar.append("Nervür genişliği 10 cm'den az olamaz.")
        s["sorunlar"] = sorunlar
        kurallar += [
            "Nervürler arası net açıklık ≤ 70 cm; nervür genişliği ≥ 10 cm (TS 500 11.3)",
            "Üst plak ≥ 50 mm ve ≥ net aralık/10; deprem bölgesinde uygulamada ≥ 70 mm",
            f"Nervür yüksekliği ≥ ln/{bolen} ({mesnet}) (TS 500 11.3)",
        ]
        if tur == "disli":
            dagitma = 0 if ls <= 4 else (1 if ls <= 7 else 2)
            s["dagitma_nervuru_sayisi"] = dagitma
            kurallar.append("Açıklık 4-7 m ise 1, 7 m'den büyükse en az 2 dağıtma (enine) nervürü")
            if m < 2:
                s["not"] = "Kenar oranı 2'den küçük: iki yönlü (kaset) döşeme daha ekonomik olabilir."
        else:
            s["not"] = ("TS 500 iki yönlü nervürlü döşeme için ayrı yükseklik oranı vermez; tek yönlü "
                        "nervür oranı kısa açıklığa uygulandı. Kaset kalıpları piyasada genellikle 60-90 cm modüldedir.")

    elif tur == "kirissiz":
        h = max(ll / 30, 0.18)
        s["kalinlik_m"] = _yukari(h, 0.01)
        s["calisma"] = "kirişsiz (yük doğrudan kolonlara)"
        kurallar.append("h ≥ ln/30 ve h ≥ 180 mm; kalınlık zımbalama donatısı gerektirmeyecek şekilde seçilir (TBDY 2018 7.11.2, TS 500 11.4.2)")
        s["not"] = "Uzun doğrultudaki serbest açıklık esas alındı. Zımbalama genellikle belirleyicidir; kolon başlığı ya da tabla düşünülebilir."
    else:
        raise ValueError("tur: plak | disli | kaset | kirissiz")

    s["kurallar"] = kurallar
    s["uyari"] = UYARI
    return s


# =================================================================== kiriş, kolon, perde
def kiris_on_boyut(aciklik_m: float, doseme_kalinligi_m: float = 0.15, genislik_m: float = 0.30,
                   mesnet: str = "surekli") -> dict:
    pratik_bolen = {"basit": 10, "surekli": 12, "konsol": 5}[mesnet]
    h_min = max(0.30, 3 * doseme_kalinligi_m)
    h_pratik = max(h_min, aciklik_m / pratik_bolen)
    h = _yukari(h_pratik, 0.05)
    b = max(genislik_m, 0.25)
    sorun = []
    if h > 3.5 * b:
        b_gerek = _yukari(h / 3.5, 0.05)
        sorun.append(f"h/b > 3.5; genişlik en az {b_gerek:.2f} m olmalı")
        b = b_gerek
    if h > aciklik_m / 4:
        sorun.append("Kiriş yüksekliği serbest açıklığın 1/4'ünü aşıyor (TBDY 7.4.1)")
    return {
        "aciklik_m": aciklik_m,
        "onerilen_kesit_m": {"genislik": b, "yukseklik": h},
        "yonetmelik_sinirlari": {
            "genislik_en_az_m": 0.25,
            "yukseklik_en_az_m": round(h_min, 3),
            "yukseklik_en_fazla": "3.5 × genişlik ve serbest açıklık/4",
        },
        "pratik_oran": f"h ≈ L/{pratik_bolen} ({mesnet})",
        "sorunlar": sorun,
        "kaynak": "TBDY 2018 7.4.1.1: b ≥ 250 mm, h ≥ 300 mm ve ≥ 3·döşeme kalınlığı, h ≤ 3.5·b",
        "uyari": UYARI,
    }


def kolon_on_boyut(etki_alani_m2: float, kat_sayisi: int, fck_mpa: float = 30,
                   birim_yuk_kn_m2: float = 12.0, dikdortgen_orani: float = 1.0) -> dict:
    """N ≈ etki alanı × kat × birim yük (G+Q için pratik ~10-14 kN/m²); TBDY: N ≤ 0.40·Ac·fck."""
    N = etki_alani_m2 * kat_sayisi * birim_yuk_kn_m2  # kN
    Ac_gerek = max(N * 1000 / (0.40 * fck_mpa), 75000)  # mm²
    kisa = max(300, math.sqrt(Ac_gerek / max(dikdortgen_orani, 1)))
    kisa = _yukari(kisa / 1000, 0.05)
    uzun = _yukari(max(kisa, Ac_gerek / 1e6 / kisa), 0.05)
    return {
        "tahmini_eksenel_yuk_kN": round(N, 1),
        "gereken_alan_cm2": round(Ac_gerek / 100, 0),
        "onerilen_kesit_m": {"kisa": kisa, "uzun": uzun},
        "varsayimlar": {"birim_yuk_kN_m2": birim_yuk_kn_m2, "fck_MPa": fck_mpa},
        "kurallar": [
            "Dikdörtgen kolonda en küçük boyut 300 mm, alan ≥ 75000 mm² (TBDY 2018 7.3.1)",
            "Eksenel yük sınırı: Ndm ≤ 0.40·Ac·fck (TBDY 2018 7.3.1)",
            "Dairesel kolon çapı en az 350 mm",
        ],
        "uyari": UYARI,
    }


def perde_on_boyut(kat_yuksekligi_m: float) -> dict:
    t = max(0.25, kat_yuksekligi_m / 16)
    return {
        "kalinlik_m": _yukari(t, 0.05),
        "kurallar": ["Gövde kalınlığı ≥ kat yüksekliği/16 ve ≥ 250 mm (TBDY 2018 7.6.1)",
                     "Perde: plandaki uzun kenarı kalınlığının en az 6 katı olan düşey eleman"],
        "uyari": UYARI,
    }


# =================================================================== temeller
def temel_on_boyut(
    tur: str,
    kolon_yuku_kn: float | None = None,
    zemin_emniyet_kpa: float = 200,
    kolon_boyut_m: float = 0.40,
    aks_araligi_m: float = 5.0,
    kat_sayisi: int = 4,
    kazik_capi_m: float = 0.65,
) -> dict:
    """tur: tekil | surekli | radye | kazikli. Yük verilmezse kat sayısından kaba tahmin."""
    if kolon_yuku_kn is None:
        kolon_yuku_kn = aks_araligi_m ** 2 * kat_sayisi * 12.0
    N = kolon_yuku_kn
    s: dict = {"tur": tur, "kolon_yuku_kN": round(N, 1), "zemin_emniyet_gerilmesi_kPa": zemin_emniyet_kpa}
    if tur == "tekil":
        A = 1.10 * N / zemin_emniyet_kpa
        B = _yukari(math.sqrt(A), 0.10)
        a = (B - kolon_boyut_m) / 2
        h_min = max(0.25, a / 4)
        h = _yukari(max(h_min, a / 2), 0.05)
        s.update({
            "taban_m": {"en": B, "boy": B},
            "konsol_m": round(a, 3),
            "yukseklik_m": h,
            "yukseklik_en_az_m": round(h_min, 3),
            "bag_kirisi_m": {"genislik": 0.30, "yukseklik": 0.50},
            "kurallar": [
                "Tekil temel h ≥ 250 mm ve h ≥ konsol/4 (TS 500 10.3)",
                "Tekil temeller iki doğrultuda bağ kirişiyle bağlanır; bağ kirişi en az 300×300 mm (TBDY 2018 16.8.5)",
                "Zemine bakan yüzde paspayı ≥ 50 mm (TS 500 10.1)",
                "Pratik: yükseklik konsolun yarısı civarında seçildi (zımbalama çoğu zaman belirler)",
            ],
            "uygun_oldugu_durum": "İyi zemin, az katlı, kolon yükleri dengeli yapılar",
        })
        if B > 0.6 * aks_araligi_m:
            s["not"] = "Temel genişliği aks aralığına yaklaşıyor; sürekli temel ya da radye daha uygun olabilir."
    elif tur == "surekli":
        q_hat = N / aks_araligi_m
        b = _yukari(1.10 * q_hat / zemin_emniyet_kpa, 0.10)
        ln = aks_araligi_m - kolon_boyut_m
        h = _yukari(max(ln / 10, 0.50), 0.05)
        s.update({
            "taban_genisligi_m": max(b, kolon_boyut_m + 0.40),
            "temel_kirisi_yuksekligi_m": h,
            "temel_kirisi_genisligi_m": _yukari(kolon_boyut_m + 0.10, 0.05),
            "taban_plagi_kalinligi_m": 0.30 if b > 1.5 else 0.25,
            "kurallar": [
                "Kirişli sürekli temelde kiriş yüksekliği (plak dahil) ≥ serbest açıklık/10; plak ≥ 200 mm (TS 500 10.4)",
                "Kirişsiz düzenlenirse plak ≥ 300 mm",
            ],
            "uygun_oldugu_durum": "Orta zemin, kolonlar yakın, farklı oturma riski olan yapılar",
        })
    elif tur == "radye":
        h_pratik = max(0.30, 0.10 * kat_sayisi + 0.10, (aks_araligi_m - kolon_boyut_m) / 10)
        s.update({
            "plak_kalinligi_m": _yukari(h_pratik, 0.05),
            "tasma_m": 0.50,
            "kurallar": [
                "Kirişsiz radye plak kalınlığı ≥ 300 mm (TS 500 10.4.2)",
                "Kalınlık zımbalama donatısı gerektirmeyecek şekilde seçilir (TBDY 2018)",
                "Pratik başlangıç: kat başına ~10 cm + 10 cm (yönetmelik değil)",
            ],
            "uygun_oldugu_durum": "Zayıf zemin, bodrumlu yapılar, yeraltı suyu yüksek parseller",
        })
    elif tur == "kazikli":
        D = kazik_capi_m
        aralik = 3 * D
        adet = max(1, math.ceil(N / 1500))  # pratik: ~1500 kN / kazık (Ø65, zemine çok bağlı)
        if adet == 3:
            adet = 4
        s.update({
            "kazik_capi_m": D,
            "kazik_aks_araligi_m": round(aralik, 2),
            "kolon_basina_kazik": adet,
            "baslik_kalinligi_m": _yukari(max(0.60, 1.5 * D), 0.05),
            "kenar_mesafesi_m": round(D / 2 + 0.15, 2),
            "kurallar": [
                "Pratik: kazık aks aralığı ≈ 2.5-3 D; başlık kenarı kazık yüzünden ≥ 15 cm",
                "Kazık kapasitesi zemin etüdüne bağlıdır; kolon başına adet çok kaba bir tahmindir",
            ],
            "uygun_oldugu_durum": "Çok zayıf üst tabakalar, yüksek yapılar, sıvılaşma riski",
        })
    else:
        raise ValueError("tur: tekil | surekli | radye | kazikli")
    s["uyari"] = UYARI
    return s


def temel_sec(zemin: str, kat_sayisi: int, bodrum: bool = False, yeralti_suyu_yuksek: bool = False) -> dict:
    """zemin: iyi | orta | zayif | cok_zayif"""
    gerekce = []
    if zemin == "cok_zayif" or kat_sayisi >= 15:
        oneri = "kazikli"; gerekce.append("taşıma gücü düşük / yapı yüksek")
    elif zemin == "zayif" or bodrum or yeralti_suyu_yuksek or kat_sayisi >= 8:
        oneri = "radye"
        gerekce += [g for g, k in [("zemin zayıf", zemin == "zayif"), ("bodrum var", bodrum),
                                   ("yeraltı suyu yüksek", yeralti_suyu_yuksek), ("kat sayısı fazla", kat_sayisi >= 8)] if k]
    elif zemin == "orta" or kat_sayisi >= 4:
        oneri = "surekli"; gerekce.append("orta zemin ya da orta yükseklik; farklı oturmaları azaltır")
    else:
        oneri = "tekil"; gerekce.append("iyi zemin ve az kat; bağ kirişleriyle")
    return {
        "oneri": oneri,
        "gerekce": gerekce,
        "secenekler": {
            "tekil": "Kolon başına ayrı taban; iki yönde bağ kirişi zorunlu. İyi zemin, az kat.",
            "surekli": "Aks boyunca ters T kiriş. Orta zemin, yakın kolonlar.",
            "radye": "Tüm yapı altında plak (kirişli ya da kirişsiz). Bodrum, zayıf zemin, su.",
            "kazikli": "Yük derindeki sağlam tabakaya kazıklarla iletilir; çoğu zaman kazıklı radye.",
        },
        "not": "Temel türü zemin etüdü raporuna göre belirlenir; bu yalnızca ön tasarım yönlendirmesidir.",
    }


# =================================================================== ahşap
MASIF_YUKSEKLIK_CM = [10, 12, 14, 16, 18, 20, 22, 24, 26, 28, 30]
MASIF_GENISLIK_CM = [5, 6, 8, 10, 12]


def ahsap_on_boyut(eleman: str, aciklik_m: float = 4.0, aralik_m: float = 0.50,
                   malzeme: str = "masif") -> dict:
    """eleman: kiris (döşeme kirişi/aşık) | clt_doseme | karkas_dikme | makas"""
    s: dict = {"eleman": eleman, "malzeme": malzeme}
    if eleman == "kiris":
        if malzeme == "masif":
            h = next((x for x in MASIF_YUKSEKLIK_CM if x / 100 >= aciklik_m / 18), None)
            if h is None:
                s["not"] = "Masif ahşapta bu açıklık için piyasa kesiti yetmez; lamine (glulam) kullanın."
                h = MASIF_YUKSEKLIK_CM[-1]
            b = 8 if h >= 20 else (6 if h >= 14 else 5)
            s.update({"kesit_cm": {"genislik": b, "yukseklik": h}, "oran": "h ≈ L/18 (pratik)", "aralik_m": aralik_m})
        else:
            h = _yukari(aciklik_m / 17, 0.04)
            b = max(0.08, _yukari(h / 5, 0.02))
            s.update({"kesit_m": {"genislik": b, "yukseklik": h}, "oran": "h ≈ L/17 (pratik, glulam)"})
        s["kurallar"] = ["Sehim sınırı genellikle L/300 civarı belirleyicidir",
                         "Döşeme kirişi aralığı genellikle 40-60 cm (kaplama levhasına göre)"]
    elif eleman == "clt_doseme":
        s.update({"kalinlik_m": _yukari(max(aciklik_m / 30, 0.10), 0.02), "oran": "h ≈ L/30 (pratik, tek açıklık)",
                  "panel_genisligi_m": "1.20-3.00", "kurallar": ["Titreşim ve sehim çoğu zaman belirler; 5 katmanlı paneller yaygındır"]})
    elif eleman == "karkas_dikme":
        s.update({"dikme_cm": "5×10 iç / 5×15 dış duvar (yalıtım kalınlığına göre)", "aralik_m": aralik_m if aralik_m in (0.40, 0.60) else 0.60,
                  "kurallar": ["Platform çerçeve: alt ve üst başlık, dikmeler 40 ya da 60 cm aksla (levha modülü 120 cm)",
                               "Boşluk üstünde lento, iki yanında çift dikme; perdeleme OSB/kontrplak ile"]})
    elif eleman == "makas":
        tip = "babalı (king post)" if aciklik_m <= 8 else ("W (Fink)" if aciklik_m <= 14 else "çok gözlü kafes ya da lamine kemer")
        s.update({"tip": tip, "yukseklik_m": round(aciklik_m * 0.25, 2), "makas_araligi_m": "0.60-1.20 (prefabrik), 3-4 m (aşıklı geleneksel)",
                  "kurallar": ["Makas yüksekliği eğime bağlıdır; ~30° eğimde açıklığın ~%29'u"]})
    else:
        raise ValueError("eleman: kiris | clt_doseme | karkas_dikme | makas")
    s["kaynak"] = "Pratik oranlar; Türkiye'de 'Ahşap Binaların Tasarım, Hesap ve Yapım Esaslarına Dair Yönetmelik' ve TS EN 1995 (Eurocode 5) esastır."
    s["uyari"] = UYARI
    return s


# =================================================================== sistem önerisi
SISTEMLER = [
    # ad, malzeme, ekonomik açıklık (m), yükseklik oranı, not
    ("Kirişli plak döşeme", "betonarme", (3, 7), "plak L/30-L/35, kiriş L/10-L/12", "Konutta en yaygın; kiriş sarkmaları tavanı böler"),
    ("Dişli (tek yönlü nervürlü)", "betonarme", (5, 10), "L/20-L/25", "Asmolen ya da kalıplı; tesisat için düz tavan"),
    ("Kaset (iki yönlü nervürlü)", "betonarme", (8, 15), "L/20-L/25", "Kare gridde ekonomik; görünür tavan dokusu"),
    ("Kirişsiz plak", "betonarme", (5, 8), "L/30, ≥18 cm", "Düz tavan, hızlı kalıp; zımbalama kritik"),
    ("Başlıklı/tablalı kirişsiz", "betonarme", (7, 10), "L/32-L/35", "Kolon üstünde kalınlaştırma"),
    ("Ard-germeli döşeme", "betonarme", (8, 14), "L/40-L/45", "İnce döşeme, uzman uygulama"),
    ("Kompozit çelik döşeme", "çelik", (9, 18), "kiriş L/20-L/25", "Trapez sac + beton; hızlı montaj"),
    ("Çelik kafes / uzay kafes", "çelik", (20, 100), "L/15-L/30", "Spor salonu, hangar, sergi"),
    ("Masif ahşap kiriş", "ahşap", (3, 5), "L/17-L/20", "Konut döşemesi, aralık 40-60 cm"),
    ("Lamine (glulam) kiriş", "ahşap", (8, 30), "L/17", "Büyük açıklık, sıcak iç mekân"),
    ("CLT panel döşeme", "ahşap", (4, 7), "L/30", "Prefabrik, çok katlı ahşap"),
    ("Ahşap makas çatı", "ahşap", (6, 20), "makas ~L/4", "Kırma/beşik çatı"),
]


def sistem_oner(aciklik_m: float, kullanim: str = "konut", malzeme: str | None = None) -> dict:
    uygun = []
    for ad, mal, (a1, a2), oran, nt in SISTEMLER:
        if malzeme and malzeme not in mal:
            continue
        if a1 <= aciklik_m <= a2:
            uygun.append({"sistem": ad, "malzeme": mal, "ekonomik_aciklik_m": f"{a1}-{a2}", "yukseklik_orani": oran, "not": nt})
    return {
        "aciklik_m": aciklik_m,
        "kullanim": kullanim,
        "uygun_sistemler": uygun,
        "tum_sistemler": [{"sistem": a, "malzeme": m, "ekonomik_aciklik_m": f"{r[0]}-{r[1]}", "yukseklik_orani": o}
                          for a, m, r, o, _ in SISTEMLER],
        "not": "Açıklık aralıkları literatürdeki yaygın ekonomik aralıklardır, kesin sınır değildir.",
    }
