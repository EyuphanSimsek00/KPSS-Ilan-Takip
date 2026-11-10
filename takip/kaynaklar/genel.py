"""Kurum sayfaları için tek bir genel toplayıcı (rapor 4.2).

Her kurumun sitesi farklı ama ortak nokta şu: bir duyuru listesi var ve personel ilanının link metninde
"personel", "alım", "sözleşmeli" gibi kelimeler geçiyor. Kurum başına ayrı kod yazmak yerine liste sayfasındaki
linkleri bu kelimelerle süzüyoruz; asıl karar zaten ilan metni okunduktan sonra kademe.py'de veriliyor.
"""

import re
from urllib.parse import urljoin

from ..metin import bosluk_duzelt, html_getir, html_metne, pdf_metni, son_basvuru_bul, tr_kucuk
from ..model import Ilan
from bs4 import BeautifulSoup

# Kurum sayfasında o gün hiç personel ilanı olmaması normal; sağlık uyarısını "liste boş" yerine
# "sayfa açılmadı ya da yapısı bozuldu" durumuna göre veriyoruz (bkz. __main__.kaynak_tara).
BOS_NORMAL = True

# Tek başına "personel" kelimesi yetmiyor ("İdari Personel Birimi", "personelle bayramlaşma" gibi); ilan kelimesi de aranıyor.
PERSONEL = re.compile(r"alım|alımı|alacak|ilanı|istihdam|sözleşmeli|programcı|tekniker|atanmak üzere", re.I)
# İhale ve satın alma duyuruları da "alım" kelimesi taşıyor; akademik ilanlar ve sonuç duyuruları bizim için yeni kadro değil.
HARIC = re.compile(r"ihale|mal alım|hizmet alım|yapım işi|akademik|öğretim üye|öğretim eleman|araştırma görevlisi|"
                   r"sonuç|staj|görevde yükselme|[uü]nvan değişikliği|emekli|etik ilke|istatistik|kılavuz|otomasyon|nakil|"
                   r"yer değiştirme|bayramlaş|eğitim|görevlendir|yedek|evrak|sınav metin|değerlendirme kriter|özlük|"
                   r"kadroya geçiş|heyet|ziyaret|tören|kira|taşınmaz|genel kurul|satış|meclis|mülakat|ertelen", re.I)
EN_FAZLA = 60  # Menüsü kalabalık sitelerde (ör. Adalet PGM) yüzlerce link çıkıyor; ilk taramayı makul tutmak için sınır.


def listele(ayar: dict) -> list[Ilan]:
    url = ayar["url"]
    s = BeautifulSoup(html_getir(url), "lxml")
    linkler = s.find_all("a", href=True)
    if len(linkler) < 10:
        # Sayfa JavaScript ile yükleniyor ya da tasarım değişmiş; bu durumda sessizce boş dönmek körleşmek olurdu.
        raise RuntimeError(f"sayfada yalnızca {len(linkler)} link var, yapı değişmiş olabilir")

    ilanlar, gorulen = [], set()
    for a in linkler:
        metin = bosluk_duzelt(a.get_text(" "))
        href = urljoin(url, a["href"].strip())
        if len(metin) < 15 or not href.startswith("http") or href in gorulen:
            continue
        # re.I Türkçe I/İ harflerini eşlemiyor ("ALIM İLANI" kaçıyordu); önce Türkçe küçük harfe çeviriyoruz.
        kucuk = tr_kucuk(metin)
        if not PERSONEL.search(kucuk) or HARIC.search(kucuk):
            continue
        gorulen.add(href)
        ilanlar.append(Ilan(kaynak=f"kurum:{ayar['ad']}", url=href, baslik=metin[:200], kurum=ayar["ad"]))
        if len(ilanlar) >= EN_FAZLA:
            break
    return ilanlar


def detay(ilan: Ilan) -> Ilan:
    adres = ilan.url.lower().split("?")[0]
    if adres.endswith(".pdf"):
        ilan.metin = pdf_metni(ilan.url)
    elif adres.endswith((".jpg", ".jpeg", ".png")):
        # Bazı belediyeler ilanı resim olarak yayımlıyor; metin çıkaramıyoruz, kademe başlığa göre "İncele" diyecek.
        return ilan
    else:
        html = html_getir(ilan.url)
        ilan.metin = html_metne(html)
        # İlan metni çoğu zaman sayfanın kendisinde değil, ekli PDF'te. Link metninde ya da adresinde
        # "ilan" geçen ilk iki PDF'i okuyup ekliyoruz; hepsini okumak yavaş ve gereksiz.
        s = BeautifulSoup(html, "lxml")
        eklenen = 0
        for a in s.find_all("a", href=True):
            h = a["href"]
            if not h.lower().split("?")[0].endswith(".pdf"):
                continue
            if not re.search(r"ilan|alım|alim|personel", h + " " + a.get_text(" "), re.I):
                continue
            try:
                ilan.metin += " " + pdf_metni(urljoin(ilan.url, h))
                eklenen += 1
            except Exception:
                pass  # Ek açılmazsa sayfa metniyle devam ediyoruz.
            if eklenen >= 2:
                break
    ilan.son_basvuru = son_basvuru_bul(ilan.metin)
    return ilan
