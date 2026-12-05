import pytest

from architect_tr import gunes, imar, mekan, merdiven, olcek


def test_emsal_temel():
    s = imar.emsal_hesapla(1000, 1.5, 0.30, onerilen_taban_alani=320, onerilen_toplam_alan=1400)
    assert s["en_fazla_taban_alani_m2"] == 300
    assert s["en_fazla_emsale_esas_alan_m2"] == 1500
    assert s["en_fazla_emsal_harici_alan_m2"] == 450
    assert s["tam_kat_sayisi"] == 5
    assert s["kontrol"]["taban_alani"]["uygun"] is False
    assert s["kontrol"]["emsale_esas_alan"]["uygun"] is True
    assert s["kontrol"]["emsale_esas_alan"]["kalan_m2"] == 100


def test_emsal_taks_varsayilan():
    s = imar.emsal_hesapla(500, 1.2)
    assert s["taks"] == 0.40 and s["taks_kaynagi"] == "varsayılan"


def test_bahce_mesafeleri():
    assert imar.bahce_mesafeleri(4)["yan_bahce_m"] == 3.0
    b = imar.bahce_mesafeleri(7)
    assert b["yan_bahce_m"] == 4.5 and b["arka_bahce_m"] == 4.5 and b["on_bahce_m"] == 5.0


def test_merdiven_300_asansorlu():
    s = merdiven.merdiven_tasarla(300, asansor_var=True)
    o = s["oneri"]
    assert o["riht_sayisi"] == 17  # 300/18 = 16.7 -> 17
    assert o["riht_cm"] <= 18
    assert o["basamak_cm"] >= 27
    assert 60 <= o["2a+b"] <= 64
    assert sum(o["kol_basina_riht"]) == 17


def test_merdiven_asansorsuz_daha_cok_riht():
    a = merdiven.merdiven_tasarla(300, asansor_var=True)["oneri"]["riht_sayisi"]
    b = merdiven.merdiven_tasarla(300, asansor_var=False)["oneri"]["riht_sayisi"]
    assert b == 19 and b > a


def test_merdiven_genislik():
    s = merdiven.merdiven_tasarla(320, tur="diger", genislik_cm=130)
    assert s["genislik_kontrolu"]["uygun"] is False
    assert s["en_az_kol_ve_sahanlik_genisligi_cm"] == 150


def test_merdiven_hatali_girdi():
    with pytest.raises(ValueError):
        merdiven.merdiven_tasarla(3.0)  # metre girilmiş


@pytest.mark.parametrize("h,egim", [(15, 8), (40, 7), (90, 6), (120, 5)])
def test_rampa(h, egim):
    s = merdiven.rampa_tasarla(h)
    assert s["en_fazla_egim_yuzde"] == egim
    assert s["en_az_yatay_uzunluk_cm"] == pytest.approx(h / (egim / 100), abs=0.1)


def test_piyes():
    s = mekan.piyes_kontrol([
        {"ad": "Salon", "en": 4, "boy": 5},
        {"ad": "Yatak odası 2", "en": 2.4, "boy": 4},
        {"ad": "Mutfak", "alan": 3.0, "dar_kenar": 1.6},
        {"ad": "WC", "en": 1.0, "boy": 1.2},
        {"ad": "Koridor", "en": 1.1, "boy": 6},
    ])
    durum = {o["ad"]: o["uygun"] for o in s["odalar"]}
    assert durum == {"Salon": True, "Yatak odası 2": False, "Mutfak": False, "WC": True, "Koridor": False}


def test_kat_yuksekligi():
    assert mekan.kat_yuksekligi_kontrol("konut", "normal", 3.2)["uygun"] is True
    assert mekan.kat_yuksekligi_kontrol("konut", "normal", 3.8)["uygun"] is False
    assert mekan.kat_yuksekligi_kontrol("ticaret", "zemin", 4.5)["uygun"] is True


def test_ihtiyac_programi():
    s = mekan.ihtiyac_programi(
        [{"ad": "Atölye", "alan": 100}, {"ad": "WC", "alan": 10, "adet": 2}],
        sirkulasyon_orani=0.25, duvar_orani=0.10, hedef_brut_m2=150,
    )
    assert s["net_alan_m2"] == 120
    assert s["brut_alan_m2"] == pytest.approx(120 * 1.25 * 1.10)
    assert s["hedef_karsilastirma"]["durum"] == "taşıyor"


def test_gunes_ankara_yaz_ogle():
    # 21 Haziran'da Ankara'da öğle yükseklik açısı ~ 90 - 39.93 + 23.44 = 73.5
    g = gunes.gun_boyu_golge("2026-06-21", il="Ankara")
    assert g["ogle_yukseklik_acisi"] == pytest.approx(73.5, abs=0.3)
    # güneş öğlesi ~ 12 + (45 - 32.86)/15 saat = ~12:48 (zaman denklemi ±2 dk)
    saat, dk = map(int, g["gunes_ogle_saati"].split(":"))
    assert abs(saat * 60 + dk - (12 * 60 + 49)) <= 4


def test_gunes_samsun_kis():
    g = gunes.gun_boyu_golge("2026-12-21", il="samsun", nesne_yuksekligi_m=10)
    assert g["ogle_yukseklik_acisi"] == pytest.approx(90 - 41.29 - 23.44, abs=0.3)
    assert g["ogle_golge_boyu_m"] > 18  # tan(25.3°) ~ 0.47


def test_gunes_azimut_ogleden_once_dogu():
    g = gunes.gunes_konumu("2026-03-20", "09:00", il="İstanbul", nesne_yuksekligi_m=3)
    assert 90 < g["gunes_azimutu_derece"] < 180
    assert g["golge_boyu_m"] > 0


def test_il_bilinmiyor():
    with pytest.raises(ValueError):
        gunes.gunes_konumu("2026-01-01", il="Atlantis")


def test_olcek():
    s = olcek.olcek_cevir(12, 50)
    assert s["cizim"]["mm"] == 240
    s = olcek.olcek_cevir(240, 50, yon="cizimden_gercege")
    assert s["gercek"]["m"] == 12


def test_pafta():
    s = olcek.pafta_sec(40, 25, 100)  # 400x250 mm
    assert s["en_kucuk_uygun_kagit"] == "A2"


def test_maket():
    s = olcek.maket_malzeme(50, {"dış duvar": 25})
    assert s["elemanlar"][0]["makette_mm"] == 5.0
    assert s["elemanlar"][0]["en_yakin_plaka_mm"] == 5
