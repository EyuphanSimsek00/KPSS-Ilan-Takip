"""HTTP isteği, kodlama çözme ve Türkçe metin karşılaştırma yardımcıları."""

import io
import re
import time

import requests
import truststore
from bs4 import BeautifulSoup

# Bazı kamu siteleri (ör. Anayasa Mahkemesi) sertifika zincirini eksik gönderiyor. Tarayıcılar eksik halkayı
# Windows sertifika deposundan tamamlıyor; truststore aynısını Python için yapıyor. Doğrulamayı kapatmaktan çok daha güvenli.
truststore.inject_into_ssl()

# Bazı kamu siteleri tarayıcı olmayan istemcilere farklı sayfa döndürüyor; sıradan bir tarayıcı gibi görünmek yeterli.
TARAYICI = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"

_oturum = requests.Session()
_oturum.headers.update({"User-Agent": TARAYICI, "Accept-Language": "tr-TR,tr;q=0.9"})


def tr_kucuk(s: str) -> str:
    # Python'un lower()'ı "I"yı "i"ye çeviriyor; Türkçede "ı" olmalı. Yoksa "İŞÇİ" ile "işçi" eşleşmez.
    s = s.replace("I", "ı").replace("İ", "i").lower()
    # Bazı sitelerde "i̇" birleşik nokta karakteriyle geliyor; temizlemezsek aramalar kaçıyor.
    return s.replace("i̇", "i")


def bosluk_duzelt(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def iceriyor_mu(metin_kucuk: str, ifade: str) -> bool:
    # "re:" ile başlayan profil satırları düzenli ifade; "memur" gibi her ilanda geçen "Memurları Kanunu"
    # kalıbını dışarıda bırakmak için gerekiyor.
    if ifade.startswith("re:"):
        return re.search(r"(?<!\w)" + ifade[3:], metin_kucuk) is not None
    # Kelimenin başında sınır arıyoruz ama sonunda aramıyoruz: "memur" → "memuru", "programcı" → "programcılığı" yakalansın,
    # ama "ebe" kelimesi "nebevi" içinde eşleşmesin.
    return re.search(r"(?<!\w)" + re.escape(ifade), metin_kucuk) is not None


def getir(url: str, deneme: int = 2, zaman_asimi: int = 25) -> requests.Response:
    """Kısa ağ dalgalanmalarında hemen hata vermemek için bir kez daha deniyor."""
    son_hata = None
    for i in range(deneme):
        try:
            r = _oturum.get(url, timeout=zaman_asimi)
            r.raise_for_status()
            return r
        except requests.RequestException as e:
            son_hata = e
            time.sleep(2 * (i + 1))
    raise son_hata


def post_json(url: str, govde: dict, basliklar: dict | None = None, zaman_asimi: int = 30) -> dict:
    """JSON servis çağrısı (Kariyer Kapısı gibi sayfasını JavaScript ile dolduran siteler için)."""
    son_hata = None
    for i in range(2):
        try:
            r = _oturum.post(url, json=govde, headers=basliklar or {}, timeout=zaman_asimi)
            r.raise_for_status()
            return r.json()
        except (requests.RequestException, ValueError) as e:
            son_hata = e
            time.sleep(2 * (i + 1))
    raise son_hata


def html_getir(url: str) -> str:
    r = getir(url)
    # memurlar.net ISO-8859-9, Resmî Gazete Windows-1254 kullanıyor. Başlıkta kodlama yoksa requests
    # varsayılan olarak Latin-1 seçip Türkçe harfleri bozuyor; o durumda sayfanın kendi meta etiketine bakıyoruz.
    if "charset" not in r.headers.get("Content-Type", "").lower():
        m = re.search(rb'charset=["\']?([\w-]+)', r.content[:3000])
        r.encoding = m.group(1).decode() if m else r.apparent_encoding
    return r.text


def soup(url: str) -> BeautifulSoup:
    return BeautifulSoup(html_getir(url), "lxml")


def html_metne(html: str) -> str:
    s = BeautifulSoup(html, "lxml")
    for etiket in s(["script", "style", "noscript"]):
        etiket.decompose()
    return bosluk_duzelt(s.get_text(" "))


def pdf_metni(url: str, en_fazla_sayfa: int = 15) -> str:
    import pdfplumber  # Yalnızca PDF okunacağı zaman yükleniyor; her çalıştırmada açılış süresini uzatmasın.

    r = getir(url, zaman_asimi=40)
    parcalar = []
    with pdfplumber.open(io.BytesIO(r.content)) as pdf:
        for sayfa in pdf.pages[:en_fazla_sayfa]:
            parcalar.append(sayfa.extract_text() or "")
    return bosluk_duzelt(" ".join(parcalar))


_AYLAR = {
    "ocak": 1, "şubat": 2, "mart": 3, "nisan": 4, "mayıs": 5, "haziran": 6,
    "temmuz": 7, "ağustos": 8, "eylül": 9, "ekim": 10, "kasım": 11, "aralık": 12,
}


def son_basvuru_bul(metin: str) -> str:
    """İlandaki en geç tarihi son başvuru tarihi kabul ediyoruz.

    İlanlarda başvuru aralığı "11.11.2026-25.11.2026" gibi yazılıyor; ayrıca "son başvuru tarihi 25 Kasım 2026"
    şeklinde de geçebiliyor. Sınav tarihi gibi daha geç tarihler nadiren ilan metninde oluyor, o yüzden önce
    "son başvuru" ifadesinin yakınına bakıp bulamazsak tüm metindeki tarihlere dönüyoruz.
    """
    kucuk = tr_kucuk(metin)

    def tarihler(parca: str):
        sonuc = []
        for g, a, y in re.findall(r"(\d{1,2})[./](\d{1,2})[./](20\d{2})", parca):
            sonuc.append((int(y), int(a), int(g)))
        for g, ay, y in re.findall(r"(\d{1,2})\s+(" + "|".join(_AYLAR) + r")\s+(20\d{2})", parca):
            sonuc.append((int(y), _AYLAR[ay], int(g)))
        return [t for t in sonuc if 1 <= t[1] <= 12 and 1 <= t[2] <= 31]

    yakin = []
    for m in re.finditer(r"son başvuru|başvurular?,?\s.*?tarihleri arasında", kucuk):
        yakin += tarihler(kucuk[max(0, m.start() - 60): m.end() + 120])
    adaylar = yakin or tarihler(kucuk)
    if not adaylar:
        return ""
    y, a, g = max(adaylar)
    return f"{g:02d}.{a:02d}.{y}"
