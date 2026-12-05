"""Planlı Alanlar İmar Yönetmeliği'nden alınan sayısal değerler.

Her değerin yanında madde numarası var. Kaynak: 3 Temmuz 2017 tarihli,
30113 sayılı Resmî Gazete'de yayımlanan yönetmeliğin 1 Temmuz 2026 itibarıyla
değişikliklerle birleştirilmiş metni.

Uygulama imar planı notları, plan hükümleri ve belediyelerin kendi imar
yönetmelikleri bu değerlerden önce gelir. Bu dosya bir hatırlatıcıdır;
ruhsat projesi için resmi metne bakılmalıdır.
"""

KAYNAK = (
    "Planlı Alanlar İmar Yönetmeliği (RG 03.07.2017/30113, "
    "01.07.2026 itibarıyla konsolide metin)"
)

UYARI = (
    "Plan notları, uygulama imar planı ve yerel imar yönetmelikleri önceliklidir. "
    "Ruhsat projesinde resmi metinle kontrol edin."
)

# Md. 5(6): plan aksini söylemiyorsa ayrık/blok nizamda TAKS en fazla 0.40
TAKS_VARSAYILAN_UST = 0.40
# Md. 5(8): emsal harici alanların toplamı emsale esas alanın %30'unu aşamaz
EMSAL_HARICI_ORAN = 0.30

# Md. 23(1): bahçe mesafeleri (m)
ON_BAHCE = 5.00
YAN_BAHCE = 3.00
ARKA_BAHCE = 3.00
# Md. 23(1)(ç): 4 kattan sonraki her kat için yan ve arka bahçeye +0.50 m
BAHCE_KAT_ESIGI = 4
BAHCE_KAT_ARTISI = 0.50

# Md. 5(27): asansör
ASANSOR_YER_BIRAKMA_KAT = 3  # bodrum dahil 3 katlı binada asansör yeri bırakılır
ASANSOR_ZORUNLU_KAT = 4      # 4 ve daha fazla katta asansör zorunlu

# Md. 28: kat yükseklikleri, döşeme üstünden döşeme üstüne, en fazla (m)
KAT_YUKSEKLIGI = {
    "ticaret": {"zemin": 4.50, "zemin_asma_katli": 5.50, "normal": 4.00},
    "karma": {"zemin": 4.50, "konut": 3.60, "konut_disi": 4.00},
    "konut": {"zemin": 3.60, "normal": 3.60, "en_fazla_3_katli_bina": 4.00},
}
IC_YUKSEKLIK_MIN = 2.60          # iskân edilen katlar
IC_YUKSEKLIK_MIN_HAVA = 2.40     # hava manevrası olan parsellerde
IC_YUKSEKLIK_ISLAK_MIN = 2.20    # banyo, tuvalet, kiler vb.
IC_YUKSEKLIK_GARAJ_MIN = 2.20    # garaj, kazan dairesi vb.

# Md. 29(1): asgari piyes ölçüleri -> (dar kenar m, net alan m²)
PIYES = {
    "oturma": (3.00, 12.00),
    "yatak": (2.50, 9.00),
    "mutfak": (1.50, 3.30),
    "banyo": (1.50, 3.00),
    "wc": (1.00, 1.20),
}
PIYES_ADLARI = {
    "oturma": "Oturma odası",
    "yatak": "Yatak odası",
    "mutfak": "Mutfak / yemek pişirme yeri",
    "banyo": "Banyo / yıkanma yeri",
    "wc": "Tuvalet",
}
# Md. 29(3)
KORIDOR_MIN = 1.20
# Md. 30(1): bina giriş koridoru
GIRIS_KORIDORU = {"umumi": 2.20, "diger": 1.50}

# Md. 31: merdivenler
MERDIVEN_GENISLIK = {
    "konut_ortak": 1.20,   # kaçış hesabına göre, en az
    "diger": 1.50,         # konut dışı yapılarda ortak merdiven
    "bagimsiz_bolum_ici": 1.00,
}
RIHT_MAX_ASANSORSUZ = 0.16
RIHT_MAX_ASANSORLU = 0.18
BASAMAK_MIN = 0.27
BLONDEL_ALT = 60  # 2a + b, cm
BLONDEL_UST = 64
BALANSLI_DAR_KENAR_MIN = 0.10

# Md. 30(11)-(13): rampa eğimleri; (yükseklik üst sınırı cm, en fazla eğim, yönetmelikteki oran)
RAMPA_EGIM = [
    (15, 0.08, "1:12"),
    (50, 0.07, "1:14"),
    (100, 0.06, "1:16"),
    (None, 0.05, "1:20"),
]
RAMPA_KUPESTE = (0.90, 0.70)  # 1. ve 2. düzey küpeşte yüksekliği (m)

# Md. 34: asansör kabini
ASANSOR_KABIN = {"dar_kenar": 1.20, "alan": 1.80, "kapi": 0.90}
ASANSOR_SAHANLIK = {"surgulu": 1.20, "disa_acilan": 1.50}

# Md. 38: korkuluk
KORKULUK_MIN = 1.10
KORKULUK_BOSLUK_MAX = 0.10

# Md. 39(1): kapılar
KAPI = {
    "yukseklik": 2.10,
    "bina_giris": 1.50,
    "bagimsiz_bolum_giris": 1.00,
    "diger": 0.90,
}

# Md. 32(2)-(3): ışıklık -> (dar kenar m, alan m²)
ISIKLIK = {"1-6_kat": (1.50, 4.50), "7+_kat": (2.00, 9.00)}
HAVA_BACASI_MIN = 0.60
