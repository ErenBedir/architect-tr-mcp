# mimar-mcp

**Mimarlık için Türkçe MCP sunucusu.** Claude, Cursor ya da MCP destekleyen başka bir yapay zekâ asistanına bağlayınca asistan
Türk imar yönetmeliğine göre hesap yapabiliyor: emsal ve TAKS, bahçe mesafeleri, merdiven ve rampa boyutları, asgari oda
ölçüleri, kat yükseklikleri, ihtiyaç programı, güneş açısı ve gölge boyu, ölçek ve pafta seçimi.

Dil modelleri bu sayıları sık sık uydurur ya da başka ülkenin yönetmeliğiyle karıştırır. Bu sunucu hesabı kodla yapıyor ve
her sonucun yanına yönetmelikteki madde numarasını koyuyor.

```
Sen:    Samsun'da 820 m² parsel, emsal 1.50, TAKS 0.35. 6 katlı konut yapacağım. Ne kadar inşaat alanım var,
        bahçe mesafeleri ne olur, 3.00 m kat yüksekliğinde merdiveni nasıl çözerim?

Claude: [emsal_hesapla] [bahce_mesafeleri] [merdiven_tasarla]
        Taban alanın en fazla 287 m², emsale esas toplam alan 1230 m², emsal harici en fazla 369 m² (Md. 5(8)).
        6 katta ön bahçe 5.00 m, yan ve arka bahçe 4.00 m (Md. 23).
        Asansörlü binada 17 rıht × 17.65 cm, basamak 27 cm (2a+b = 62.3), iki kol 9 + 8 rıht...
```

## Araçlar

| Araç | Ne yapar |
|---|---|
| `emsal_hesapla` | Parsel alanı + KAKS + TAKS → en fazla taban alanı, toplam alan, emsal harici sınır; tasarımını kontrol eder |
| `bahce_mesafeleri` | Kat sayısına göre ön, yan, arka bahçe mesafeleri |
| `merdiven_tasarla` | Kat yüksekliğinden rıht sayısı, rıht/basamak ölçüsü, eğim, kol uzunlukları; genişlik kontrolü |
| `rampa_tasarla` | Kot farkına göre en fazla engelli rampası eğimi ve gereken yatay uzunluk |
| `piyes_kontrol` | Oda listesini asgari alan ve dar kenar ölçüleriyle karşılaştırır |
| `kat_yuksekligi_kontrol` | Konut, ticaret, karma bölgede kat yüksekliği ve iç yükseklik kontrolü |
| `ihtiyac_programi` | Mekân listesi → net alan, grup yüzdeleri, sirkülasyon ve duvar payıyla brüt alan; hedef alana sığıyor mu |
| `gunes_konumu` | Bir yer ve saatte güneşin yükseklik açısı, yönü, gölge boyu ve yönü |
| `gun_boyu_golge` | Bir gün boyunca saat saat gölge tablosu, gün doğumu ve batımı |
| `kritik_gunler_golge` | 21 Haziran, 21 Aralık ve ekinokslarda öğle açısı ve gölgeler (gölge etüdü için) |
| `olcek_cevir` | Gerçek ölçü ↔ çizim/maket ölçüsü |
| `pafta_sec` | Plan verilen ölçekte A4–A0'dan hangisine sığar, her kağıda sığan en büyük ölçek ne |
| `maket_malzeme` | Duvar, döşeme, kolon kalınlıklarının maketteki karşılığı ve en yakın plaka kalınlığı |

Bir **kaynak** (`mimar://yonetmelik-ozeti`, sık kullanılan sayıların madde numaralı özeti) ve bir **hazır istem**
(`proje_kontrol`, projeyi baştan sona kontrol ettirir) da var.

## Kurulum

Python 3.10+ ve [uv](https://docs.astral.sh/uv/) yeterli.

### Claude Desktop

`claude_desktop_config.json` dosyasına ekle (Ayarlar → Geliştirici → Yapılandırmayı düzenle):

```json
{
  "mcpServers": {
    "mimar": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/KULLANICI_ADI/mimar-mcp", "mimar-mcp"]
    }
  }
}
```

### Claude Code

```bash
claude mcp add mimar -- uvx --from git+https://github.com/KULLANICI_ADI/mimar-mcp mimar-mcp
```

### Yerelde geliştirme

```bash
git clone https://github.com/KULLANICI_ADI/mimar-mcp
cd mimar-mcp
pip install -e ".[test]"
pytest
mimar-mcp            # stdio üzerinden çalışır
```

## Kaynak ve sınırlar

Sayılar **Planlı Alanlar İmar Yönetmeliği**'nden (RG 03.07.2017 / 30113, 1 Temmuz 2026 itibarıyla değişikliklerle birlikte)
alındı ve [`src/mimar_mcp/yonetmelik.py`](src/mimar_mcp/yonetmelik.py) dosyasında madde numaralarıyla tek yerde duruyor.
Yönetmelik değişirse yalnızca o dosyayı güncellemek yeterli.

- Uygulama imar planı notları, plan hükümleri ve belediyelerin kendi imar yönetmelikleri (İstanbul, Mersin vb.) bu
  değerlerden önce gelir.
- Yangın yönetmeliği, otopark yönetmeliği ve TS 9111'in tamamı henüz kapsanmıyor.
- Güneş hesabı yaklaşık astronomik formüllerle yapılır (hata ~0.01°), atmosferik kırılma hesaba katılmaz; doğuş/batış
  saatleri resmi saatlerden birkaç dakika sapabilir.
- Bu bir çalışma aracı; ruhsat projesi için resmi metinle kontrol et.

## Katkı

Yeni araç önerileri ve düzeltmeler için issue ya da pull request açabilirsin. Özellikle aranan katkılar:

- Otopark Yönetmeliği'ne göre otopark ihtiyacı
- Binaların Yangından Korunması Hakkında Yönetmelik'e göre kaçış mesafesi ve çıkış genişliği
- Büyükşehir imar yönetmeliklerindeki farklar
- Daha fazla il koordinatı (`gunes.py` içindeki `ILLER`)

Yeni bir sayı eklerken `yonetmelik.py`'ye madde numarasıyla yaz ve `tests/` altına test ekle.

## Lisans

MIT
