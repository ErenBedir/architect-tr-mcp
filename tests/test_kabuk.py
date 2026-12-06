import numpy as np
import pytest

from architect_tr.form.cikti import hepsini_kaydet
from architect_tr.form.kabuk import (KabukTanimi, kabuk_kur, kure_merkezi_coz, rasyonellestir,
                                     secenekleri_uret, sydney_onayari)


def test_kure_merkezi_kosullari():
    R, a, H, L = 75.0, 24.0, 54.0, 34.0
    C = kure_merkezi_coz(R, a, H, L)
    assert np.linalg.norm(C - np.array([a, 0, 0])) == pytest.approx(R, abs=1e-6)
    assert C[2] + np.sqrt(R * R - C[0] ** 2) == pytest.approx(H, abs=1e-6)


def test_kurulamayan_kabuk_hata_verir():
    with pytest.raises(ValueError):
        kure_merkezi_coz(10.0, 30.0, 25.0, 5.0)


def test_sydney_sifir_sapma():
    sonuc, rapor = rasyonellestir(sydney_onayari(), R=75)
    k = rapor["kontroller"]
    assert k["kureden_en_fazla_sapma_mm"] < 1e-6
    assert k["zemin_altina_inen_nokta"] is False
    assert k["sonuc"] == "GEÇTİ"
    assert rapor["kabuk_sayisi"] == 4 and rapor["kaburga_sayisi"] == 4 * 2 * 24


def test_kaburgalar_ayni_egrilikte_ve_mahyada_bulusur():
    s = kabuk_kur(KabukTanimi("X", 18, 36, 0, 22, 1), 75, 12, 30)
    sag, sol = s.yarilar
    for y in s.yarilar:
        for kb in y.kaburgalar:
            assert np.allclose(np.linalg.norm(kb - y.merkez, axis=1), 75)
            assert kb[-1][0] == pytest.approx(0, abs=1e-9)  # mahya x=0 düzleminde
    # iki yarının mahya noktaları aynı (simetri, çatlak yok)
    for a, b in zip(sag.kaburgalar, sol.kaburgalar):
        assert np.allclose(a[-1], b[-1], atol=1e-9)


def test_segment_sayimi():
    _, r = rasyonellestir([KabukTanimi("X", 18, 36, 0, 22, 1)], R=75, kaburga_sayisi=10, segment_boyu=4.5)
    ps = r["prefabrik_segment"]
    assert ps["toplam"] >= ps["standart_segment_adedi"] > 0
    assert ps["farkli_kalip_sayisi"] <= 1 + 20


def test_secenekler_araziye_sigar():
    sec = secenekleri_uret(100, 140, 45, 4)
    assert [s["kod"] for s in sec] == ["A", "B", "C"]
    for s in sec:
        assert s["ayak_izi_m"][0] <= 100 + 1e-6 and s["ayak_izi_m"][1] <= 140 + 1e-6
        kur = [kabuk_kur(KabukTanimi(**k), s["kure_yaricapi_m"], 8, 12) for k in s["kabuklar"]]
        V = np.concatenate([y.yuzey[0] for k in kur for y in k.yarilar])
        assert abs(V[:, 0].min() + V[:, 0].max()) < 1e-6  # ortalanmış


def test_ciktilar(tmp_path):
    import ezdxf
    import ifcopenshell

    sonuc, rapor = rasyonellestir([KabukTanimi("X", 18, 36, 0, 22, 1)], R=75, kaburga_sayisi=8)
    d = hepsini_kaydet(sonuc, rapor, str(tmp_path), "test")
    doc = ezdxf.readfile(d["dxf_3b"])
    turler = {e.dxftype() for e in doc.modelspace()}
    assert {"MESH", "POLYLINE"} <= turler
    f = ifcopenshell.open(d["ifc"])
    assert f.schema == "IFC4"
    assert len(f.by_type("IfcRoof")) == 2 and len(f.by_type("IfcMember")) == 16
    assert len(f.by_type("IfcBuildingStorey")) == 1
    html = open(d["html_3b"], encoding="utf-8").read()
    assert "three" in html and '"R": 75' in html
