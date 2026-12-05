import ezdxf
import pytest

from architect_tr import tasiyici as ts
from architect_tr.cizimler import ahsap, doseme, plan, yapi


# ------------------------------------------------------------ ön boyut
def test_plak_tek_dogrultu():
    s = ts.doseme_on_boyut("plak", 3.0, 7.0, mesnet="surekli")
    assert s["calisma"].startswith("tek")
    assert s["kalinlik_m"] == 0.10  # 3/30 = 0.10


def test_plak_alt_sinir():
    assert ts.doseme_on_boyut("plak", 2.0, 2.5)["kalinlik_m"] == 0.08


def test_disli_kurallar():
    s = ts.doseme_on_boyut("disli", 6.0, 6.0, nervur_aks_araligi_m=0.80, nervur_genisligi_m=0.12)
    assert s["toplam_yukseklik_m"] >= 6.0 / 25
    assert s["ust_plak_kalinligi_m"] >= 0.07
    assert s["dagitma_nervuru_sayisi"] == 1
    assert not s["sorunlar"]
    kotu = ts.doseme_on_boyut("disli", 6.0, nervur_aks_araligi_m=0.90, nervur_genisligi_m=0.08)
    assert len(kotu["sorunlar"]) == 2


def test_kirissiz():
    assert ts.doseme_on_boyut("kirissiz", 4, 5)["kalinlik_m"] == 0.18
    assert ts.doseme_on_boyut("kirissiz", 7, 7.5)["kalinlik_m"] == 0.25


def test_kiris_tbdy():
    s = ts.kiris_on_boyut(6.0, 0.15, 0.25)
    assert s["onerilen_kesit_m"]["yukseklik"] >= 0.45
    assert s["onerilen_kesit_m"]["yukseklik"] <= 3.5 * s["onerilen_kesit_m"]["genislik"] + 1e-9


def test_kolon_tbdy():
    s = ts.kolon_on_boyut(25, 5, fck_mpa=30)  # 1500 kN -> Ac >= 125000 mm²
    assert s["onerilen_kesit_m"]["kisa"] >= 0.30
    assert s["onerilen_kesit_m"]["kisa"] * s["onerilen_kesit_m"]["uzun"] * 1e6 >= 125000 - 1


def test_temel_tekil():
    s = ts.temel_on_boyut("tekil", kolon_yuku_kn=1000, zemin_emniyet_kpa=200, kolon_boyut_m=0.40)
    B = s["taban_m"]["en"]
    assert B * B >= 1.1 * 1000 / 200 - 1e-9
    assert s["yukseklik_m"] >= max(0.25, (B - 0.40) / 2 / 4)


def test_temel_sec():
    assert ts.temel_sec("iyi", 2)["oneri"] == "tekil"
    assert ts.temel_sec("orta", 5)["oneri"] == "surekli"
    assert ts.temel_sec("orta", 5, bodrum=True)["oneri"] == "radye"
    assert ts.temel_sec("cok_zayif", 5)["oneri"] == "kazikli"


def test_ahsap():
    assert ts.ahsap_on_boyut("kiris", 4.0)["kesit_cm"]["yukseklik"] == 24  # 4/18=0.222 -> 24
    assert ts.ahsap_on_boyut("makas", 10)["tip"].startswith("W")


# ------------------------------------------------------------ çizimler
def _dxf_katmanlari(yol):
    doc = ezdxf.readfile(yol)
    return {e.dxf.layer for e in doc.modelspace()}


ODALAR = [
    {"ad": "Salon", "x": 0, "y": 0, "en": 5, "boy": 4.5},
    {"ad": "Mutfak", "x": 5, "y": 0, "en": 3, "boy": 3},
    {"ad": "Banyo", "x": 5, "y": 3, "en": 3, "boy": 1.5},
    {"ad": "Yatak odası", "x": 0, "y": 4.5, "en": 8, "boy": 3.5},
]


def test_plan(tmp_path):
    c, oz = plan.plan_ciz(ODALAR, [{"oda": "Salon", "kenar": "guney", "tip": "pencere", "genislik": 2},
                                   {"oda": "Mutfak", "kenar": "bati", "tip": "kapi"}], olcek=50)
    d = c.kaydet(str(tmp_path), "plan")
    assert {"DUVAR", "KAPI", "PENCERE", "OLCU", "AKS"} <= _dxf_katmanlari(d["dxf"])
    salon = next(o for o in oz["odalar"] if o["ad"] == "Salon")
    # salon: batı ve güney dış duvar (0.125), doğu ve kuzey iç duvar (0.05)
    assert salon["net_m"] == [pytest.approx(5 - 0.175), pytest.approx(4.5 - 0.175)]
    assert oz["brut_alan_m2"] == pytest.approx(8.25 * 8.25, abs=0.01)
    assert not oz["uyarilar"]
    banyo = next(o for o in oz["yonetmelik_piyes_kontrolu"] if o["ad"] == "Banyo")
    assert banyo["uygun"] is False  # net dar kenar 1.40 < 1.50


def test_plan_ortusme_uyarisi():
    _, oz = plan.plan_ciz([{"ad": "A", "x": 0, "y": 0, "en": 4, "boy": 4}, {"ad": "B", "x": 3, "y": 0, "en": 4, "boy": 4}])
    assert oz["uyarilar"]


@pytest.mark.parametrize("tur", ["tekil", "surekli", "radye", "kazikli"])
def test_temel_cizimleri(tmp_path, tur):
    c, oz = yapi.temel_ciz(tur, [5, 5], [4.5], kat_sayisi=5)
    d = c.kaydet(str(tmp_path), tur)
    assert "TEMEL" in _dxf_katmanlari(d["dxf"])
    assert oz["kolon_sayisi"] == 6


@pytest.mark.parametrize("tur,kirisli", [("kirisli_plak", True), ("disli", True), ("kaset", True), ("kaset", False), ("kirissiz", False)])
def test_doseme_cizimleri(tmp_path, tur, kirisli):
    c, oz = doseme.doseme_ciz(tur, [8, 8], [8], kirisli=kirisli)
    d = c.kaydet(str(tmp_path), tur)
    assert "KOLON" in _dxf_katmanlari(d["dxf"])
    if tur in ("disli", "kaset"):
        assert oz["kalip_adedi"] > 0


def test_kaset_kalip_adedi():
    # 9 m aks, 30 cm kiriş -> net 8.70 m; 0.80 modül, 0.12 nervür -> 10 kaset / doğrultu
    _, oz = doseme.doseme_ciz("kaset", [9], [9])
    assert oz["kalip_adedi"] == 100


def test_kesit_ve_merdiven(tmp_path):
    c, oz = yapi.kesit_ciz([5, 5], [3.6, 3, 3], [3.0], temel_turu="radye", cati="egik")
    c.kaydet(str(tmp_path), "kesit")
    assert oz["kotlar"] == [-3.0, 0.0, 3.6, 6.6, 9.6]
    c, oz = yapi.merdiven_ciz(300)
    d = c.kaydet(str(tmp_path), "merdiven")
    assert "MERDIVEN" in _dxf_katmanlari(d["dxf"])
    assert oz["oneri"]["riht_sayisi"] == 17


def test_ahsap_cizimleri(tmp_path):
    for c, _ in (ahsap.ahsap_doseme_ciz(5, 4), ahsap.karkas_duvar_ciz(6, bosluklar=[{"x": 1, "en": 1.2, "alt": 0.9, "yukseklik": 1.3}]),
                 ahsap.cati_makasi_ciz(7), ahsap.cati_makasi_ciz(12)):
        d = c.kaydet(str(tmp_path), "a")
        assert "AHSAP" in _dxf_katmanlari(d["dxf"])
