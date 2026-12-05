"""mimar-mcp: mimarlık için Türkçe MCP sunucusu."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field

try:  # mcp >= 2
    from mcp.server.mcpserver import MCPServer as _Sunucu
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP as _Sunucu

from . import gunes, imar, mekan, merdiven, olcek
from . import yonetmelik as Y

TALIMAT = """Bu sunucu Türk imar mevzuatına göre mimari hesaplar yapar:
emsal/TAKS, bahçe mesafeleri, merdiven ve rampa boyutları, asgari oda ölçüleri,
kat yükseklikleri, ihtiyaç programı, güneş açısı ve gölge boyu, ölçek ve pafta.
Sonuçları kullanıcıya aktarırken madde numaralarını ve 'plan notları ile yerel
yönetmelik önceliklidir' uyarısını koru. Ölçüler aksi yazmadıkça metredir;
merdiven ve rampada santimetredir."""

mcp = _Sunucu("mimar-mcp", instructions=TALIMAT)


# ---------------------------------------------------------------- imar
@mcp.tool()
def emsal_hesapla(
    parsel_alani: Annotated[float, Field(description="Net parsel alanı, m²")],
    kaks: Annotated[float, Field(description="KAKS / emsal, örn. 1.50")],
    taks: Annotated[float | None, Field(description="TAKS, örn. 0.30. Boşsa 0.40 kabul edilir")] = None,
    onerilen_taban_alani: Annotated[float | None, Field(description="Tasarımdaki taban alanı, m²")] = None,
    onerilen_toplam_alan: Annotated[float | None, Field(description="Tasarımdaki emsale esas toplam alan, m²")] = None,
    emsal_harici_alan: Annotated[float | None, Field(description="Tasarımdaki emsal harici alan, m²")] = None,
) -> dict:
    """Parselde yapılabilecek en fazla taban alanını, emsale esas toplam alanı ve
    emsal harici alan sınırını hesaplar; tasarım değerleri verilirse uygunluğunu kontrol eder."""
    return imar.emsal_hesapla(parsel_alani, kaks, taks, onerilen_taban_alani, onerilen_toplam_alan, emsal_harici_alan)


@mcp.tool()
def bahce_mesafeleri(
    kat_sayisi: Annotated[int, Field(description="Bina kat adedi", ge=1, le=60)],
) -> dict:
    """Kat sayısına göre ön, yan ve arka bahçe mesafelerini verir (Md. 23)."""
    return imar.bahce_mesafeleri(kat_sayisi)


# ---------------------------------------------------------------- merdiven / rampa
@mcp.tool()
def merdiven_tasarla(
    kat_yuksekligi_cm: Annotated[float, Field(description="Döşemeden döşemeye kat yüksekliği, cm (örn. 300)")],
    tur: Annotated[
        Literal["konut_ortak", "diger", "bagimsiz_bolum_ici"],
        Field(description="konut_ortak: apartman merdiveni; diger: konut dışı yapı; bagimsiz_bolum_ici: dubleks içi"),
    ] = "konut_ortak",
    asansor_var: Annotated[bool, Field(description="Binada asansör var mı (rıht sınırını değiştirir)")] = True,
    kol_sayisi: Annotated[int, Field(description="Kol sayısı: 1 tek kollu, 2 sahanlıklı U/L", ge=1, le=4)] = 2,
    genislik_cm: Annotated[float | None, Field(description="Düşünülen kol genişliği, cm")] = None,
) -> dict:
    """Kat yüksekliğinden rıht sayısı, rıht ve basamak ölçüsü (2a+b=60-64), eğim ve
    kol uzunluklarını önerir; yönetmelikteki genişlik ve rıht sınırlarını kontrol eder."""
    return merdiven.merdiven_tasarla(kat_yuksekligi_cm, tur, asansor_var, kol_sayisi, genislik_cm)


@mcp.tool()
def rampa_tasarla(
    yukseklik_cm: Annotated[float, Field(description="Rampanın aşacağı kot farkı, cm")],
    genislik_cm: Annotated[float | None, Field(description="Rampa genişliği, cm (alan hesabı için)")] = None,
) -> dict:
    """Engelli rampası için kot farkına göre en fazla eğimi ve gereken en kısa yatay uzunluğu verir."""
    return merdiven.rampa_tasarla(yukseklik_cm, genislik_cm)


# ---------------------------------------------------------------- mekan
@mcp.tool()
def piyes_kontrol(
    odalar: Annotated[
        list[dict],
        Field(description='Oda listesi. Her biri {"ad": "Yatak 1", "en": 2.8, "boy": 3.4} '
                          'ya da {"ad": "Mutfak", "alan": 6.2, "dar_kenar": 1.8}. '
                          'İsteğe bağlı "tur": oturma|yatak|mutfak|banyo|wc|koridor. Ölçüler metre.'),
    ],
) -> dict:
    """Konut odalarını yönetmelikteki asgari alan ve dar kenar ölçüleriyle karşılaştırır (Md. 29)."""
    return mekan.piyes_kontrol(odalar)


@mcp.tool()
def kat_yuksekligi_kontrol(
    bolge: Annotated[Literal["konut", "ticaret", "karma"], Field(description="Plan kullanım bölgesi")],
    kat: Annotated[
        str,
        Field(description="konut: zemin|normal|en_fazla_3_katli_bina; ticaret: zemin|zemin_asma_katli|normal; "
                          "karma: zemin|konut|konut_disi"),
    ],
    yukseklik_m: Annotated[float, Field(description="Döşemeden döşemeye kat yüksekliği, m")],
    ic_yukseklik_m: Annotated[float | None, Field(description="Net iç yükseklik, m")] = None,
) -> dict:
    """Kat yüksekliğini Md. 28'deki en fazla değerlerle, iç yüksekliği en az 2.60 m ile karşılaştırır."""
    return mekan.kat_yuksekligi_kontrol(bolge, kat, yukseklik_m, ic_yukseklik_m)


@mcp.tool()
def ihtiyac_programi(
    mekanlar: Annotated[
        list[dict],
        Field(description='Mekân listesi: {"ad": "Atölye", "alan": 60, "adet": 1, "grup": "Eğitim"}. Alan m².'),
    ],
    sirkulasyon_orani: Annotated[float, Field(description="Net alana eklenecek sirkülasyon payı (0.25 = %25)", ge=0, le=1)] = 0.25,
    duvar_orani: Annotated[float, Field(description="Duvar ve taşıyıcı payı (0.10 = %10)", ge=0, le=0.5)] = 0.10,
    hedef_brut_m2: Annotated[float | None, Field(description="Hedef brüt alan, m² (örn. proje sınırı 500)")] = None,
) -> dict:
    """Mekân listesinden net alan, grup dağılımı ve brüt alan çıkarır; hedef brüt alanla karşılaştırır."""
    return mekan.ihtiyac_programi(mekanlar, sirkulasyon_orani, duvar_orani, hedef_brut_m2)


# ---------------------------------------------------------------- güneş
@mcp.tool()
def gunes_konumu(
    tarih: Annotated[str, Field(description="YYYY-AA-GG, örn. 2026-12-21")],
    saat: Annotated[str, Field(description="Yerel saat SS:DD, örn. 14:30")] = "12:00",
    il: Annotated[str | None, Field(description="İl adı (listede olanlar için), örn. Samsun")] = None,
    enlem: Annotated[float | None, Field(description="Enlem, derece")] = None,
    boylam: Annotated[float | None, Field(description="Boylam, derece")] = None,
    nesne_yuksekligi_m: Annotated[float | None, Field(description="Gölgesi hesaplanacak bina/nesne yüksekliği, m")] = None,
    utc_farki: Annotated[float, Field(description="Saat dilimi farkı; Türkiye için 3")] = 3.0,
) -> dict:
    """Belirli yer ve saatte güneşin yükseklik açısını, yönünü ve gölge boyunu hesaplar."""
    return gunes.gunes_konumu(tarih, saat, il, enlem, boylam, nesne_yuksekligi_m, utc_farki)


@mcp.tool()
def gun_boyu_golge(
    tarih: Annotated[str, Field(description="YYYY-AA-GG")],
    il: Annotated[str | None, Field(description="İl adı")] = None,
    enlem: Annotated[float | None, Field(description="Enlem, derece")] = None,
    boylam: Annotated[float | None, Field(description="Boylam, derece")] = None,
    nesne_yuksekligi_m: Annotated[float, Field(description="Bina/nesne yüksekliği, m")] = 10.0,
    adim_dakika: Annotated[int, Field(description="Tablo aralığı, dakika", ge=10, le=240)] = 60,
) -> dict:
    """Bir gün boyunca gün doğumu, batımı, öğle açısı ve saat saat gölge boyu/yönü tablosu."""
    return gunes.gun_boyu_golge(tarih, il, enlem, boylam, nesne_yuksekligi_m, adim_dakika)


@mcp.tool()
def kritik_gunler_golge(
    il: Annotated[str | None, Field(description="İl adı")] = None,
    enlem: Annotated[float | None, Field(description="Enlem, derece")] = None,
    boylam: Annotated[float | None, Field(description="Boylam, derece")] = None,
    nesne_yuksekligi_m: Annotated[float, Field(description="Bina/nesne yüksekliği, m")] = 10.0,
    yil: Annotated[int | None, Field(description="Yıl; boşsa bu yıl")] = None,
) -> dict:
    """Gündönümleri ve ekinokslar için öğle açısı ve 09:00/12:00/15:00 gölgeleri (gölge etüdü için)."""
    return gunes.kritik_gunler(il, enlem, boylam, nesne_yuksekligi_m, yil)


# ---------------------------------------------------------------- ölçek
@mcp.tool()
def olcek_cevir(
    deger: Annotated[float, Field(description="Çevrilecek ölçü")],
    olcek: Annotated[int, Field(description="Ölçek paydası; 1/50 için 50")],
    yon: Annotated[Literal["gercekten_cizime", "cizimden_gercege"], Field(description="Dönüşüm yönü")] = "gercekten_cizime",
    birim: Annotated[Literal["m", "cm", "mm"], Field(description="Gerçek ölçünün birimi")] = "m",
) -> dict:
    """Gerçek ölçüyü çizim/maket ölçüsüne ya da çizimdeki milimetreyi gerçek ölçüye çevirir."""
    return olcek.olcek_cevir(deger, olcek, yon, birim)


@mcp.tool()
def pafta_sec(
    en_m: Annotated[float, Field(description="Çizilecek alanın gerçek eni, m")],
    boy_m: Annotated[float, Field(description="Çizilecek alanın gerçek boyu, m")],
    olcek: Annotated[int, Field(description="Ölçek paydası")],
    kenar_boslugu_mm: Annotated[float, Field(description="Kağıt kenar boşluğu, mm")] = 20.0,
) -> dict:
    """Bir planın verilen ölçekte A4-A0 kağıtlardan hangisine sığdığını ve her kağıda sığan en büyük ölçeği bulur."""
    return olcek.pafta_sec(en_m, boy_m, olcek, kenar_boslugu_mm)


@mcp.tool()
def maket_malzeme(
    olcek: Annotated[int, Field(description="Maket ölçeği paydası, örn. 50")],
    gercek_kalinliklar_cm: Annotated[
        dict[str, float] | None,
        Field(description='Eleman adı → gerçek kalınlık cm, örn. {"dış duvar": 30}. Boşsa yaygın elemanlar.'),
    ] = None,
) -> dict:
    """Duvar, döşeme, kolon gibi elemanların maketteki kalınlığını ve en yakın plaka kalınlığını verir."""
    return olcek.maket_malzeme(olcek, gercek_kalinliklar_cm)


# ---------------------------------------------------------------- kaynak
def yonetmelik_ozeti() -> str:
    s = [f"# Yönetmelik özeti\n\nKaynak: {Y.KAYNAK}\n\n> {Y.UYARI}\n"]
    s.append("## Yapılaşma\n")
    s.append(f"- TAKS üst sınırı (plan aksini söylemiyorsa, ayrık/blok): {Y.TAKS_VARSAYILAN_UST} — Md. 5(6)")
    s.append(f"- Emsal harici alanlar ≤ emsale esas alanın %{int(Y.EMSAL_HARICI_ORAN*100)}'u — Md. 5(8)")
    s.append(f"- Ön bahçe {Y.ON_BAHCE} m, yan {Y.YAN_BAHCE} m, arka {Y.ARKA_BAHCE} m; "
             f"{Y.BAHCE_KAT_ESIGI} kattan sonra her kat için yan/arka +{Y.BAHCE_KAT_ARTISI} m — Md. 23")
    s.append(f"- Bodrum dahil {Y.ASANSOR_YER_BIRAKMA_KAT} katta asansör yeri, {Y.ASANSOR_ZORUNLU_KAT}+ katta asansör zorunlu — Md. 5(27)")
    s.append("\n## Kat yükseklikleri (döşemeden döşemeye, en fazla) — Md. 28\n")
    for b, t in Y.KAT_YUKSEKLIGI.items():
        s.append(f"- {b}: " + ", ".join(f"{k} {v:.2f} m" for k, v in t.items()))
    s.append(f"- İç yükseklik en az {Y.IC_YUKSEKLIK_MIN} m; ıslak hacim/garaj en az {Y.IC_YUKSEKLIK_ISLAK_MIN} m")
    s.append("\n## Asgari piyes ölçüleri — Md. 29\n")
    s.append("| Piyes | Dar kenar (m) | Alan (m²) |\n|---|---|---|")
    for k, (d, a) in Y.PIYES.items():
        s.append(f"| {Y.PIYES_ADLARI[k]} | {d:.2f} | {a:.2f} |")
    s.append(f"\nHol/koridor en az {Y.KORIDOR_MIN} m. Bina giriş koridoru umumi {Y.GIRIS_KORIDORU['umumi']} m, diğer {Y.GIRIS_KORIDORU['diger']} m — Md. 30")
    s.append("\n## Merdiven — Md. 31\n")
    s.append(f"- Kol/sahanlık: konut ortak ≥ {Y.MERDIVEN_GENISLIK['konut_ortak']} m, diğer yapılar ≥ {Y.MERDIVEN_GENISLIK['diger']} m, "
             f"daire içi ≥ {Y.MERDIVEN_GENISLIK['bagimsiz_bolum_ici']} m")
    s.append(f"- Rıht ≤ {Y.RIHT_MAX_ASANSORSUZ} m (asansörsüz), ≤ {Y.RIHT_MAX_ASANSORLU} m (asansörlü)")
    s.append(f"- Basamak: 2a+b = {Y.BLONDEL_ALT}-{Y.BLONDEL_UST}, en az {Y.BASAMAK_MIN} m; balanslı dar uçta ≥ {Y.BALANSLI_DAR_KENAR_MIN} m")
    s.append("\n## Rampa — Md. 30\n")
    s.append("- ≤15 cm: %8 · 16-50 cm: %7 · 51-100 cm: %6 · >100 cm: %5; küpeşte 0.90 m ve 0.70 m")
    s.append("\n## Diğer\n")
    s.append(f"- Asansör kabini dar kenar ≥ {Y.ASANSOR_KABIN['dar_kenar']} m, alan ≥ {Y.ASANSOR_KABIN['alan']} m², kapı ≥ {Y.ASANSOR_KABIN['kapi']} m — Md. 34")
    s.append(f"- Korkuluk ≥ {Y.KORKULUK_MIN} m, boşluk ≤ {Y.KORKULUK_BOSLUK_MAX} m — Md. 38")
    s.append(f"- Kapı yüksekliği ≥ {Y.KAPI['yukseklik']} m; bina girişi ≥ {Y.KAPI['bina_giris']} m, daire girişi ≥ {Y.KAPI['bagimsiz_bolum_giris']} m, "
             f"diğer ≥ {Y.KAPI['diger']} m — Md. 39")
    s.append(f"- Işıklık: 1-6 kat {Y.ISIKLIK['1-6_kat'][0]} m / {Y.ISIKLIK['1-6_kat'][1]} m²; 7+ kat {Y.ISIKLIK['7+_kat'][0]} m / {Y.ISIKLIK['7+_kat'][1]} m² — Md. 32")
    return "\n".join(s)


@mcp.resource("mimar://yonetmelik-ozeti", name="yonetmelik-ozeti", mime_type="text/markdown",
              description="Planlı Alanlar İmar Yönetmeliği'nden sık kullanılan sayılar, madde numaralarıyla")
def _yonetmelik_kaynagi() -> str:
    return yonetmelik_ozeti()


@mcp.prompt(name="proje_kontrol", description="Bir konut projesini yönetmeliğe göre baştan sona kontrol et")
def proje_kontrol(proje_aciklamasi: str) -> str:
    return (
        "Aşağıdaki projeyi mimar-mcp araçlarıyla kontrol et. Sırasıyla: emsal_hesapla, "
        "bahce_mesafeleri, kat_yuksekligi_kontrol, merdiven_tasarla, piyes_kontrol ve gerekiyorsa "
        "rampa_tasarla. Her uygunsuzluğu madde numarasıyla listele, sonra düzeltme öner. "
        "Eksik bilgi varsa önce sor.\n\nProje:\n" + proje_aciklamasi
    )


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
