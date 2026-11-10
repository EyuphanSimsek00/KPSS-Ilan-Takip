"""Yerel Yönetimler Genel Müdürlüğü duyuruları — belediyelerin personel ilanları tek yerde (rapor 4.1)."""

import re
from urllib.parse import urljoin

from ..metin import bosluk_duzelt, html_getir, html_metne, pdf_metni, son_basvuru_bul, soup, tr_kucuk
from ..model import Ilan

ANA = "https://yerelyonetimler.csb.gov.tr/duyurular"


def listele(ayar: dict) -> list[Ilan]:
    ilanlar = []
    s = soup(ANA)
    for a in s.select("a.duyurular-wrapper"):
        url = a.get("href", "")
        if not re.search(r"duyuru-\d+$", url):
            continue
        baslik_el = a.select_one(".info")
        tarih_el = a.select_one(".date span")
        baslik = bosluk_duzelt(baslik_el.get_text(" ") if baslik_el else a.get_text(" ")).rstrip(".")
        if "iptal" in tr_kucuk(baslik):
            continue  # İptal duyuruları yeni kadro getirmiyor.
        ilanlar.append(Ilan(
            kaynak="yerelyonetim",
            url=url,
            baslik=baslik,
            kurum=baslik.split(" BELEDİYE")[0].title() if " BELEDİYE" in baslik else "",
            tarih=bosluk_duzelt(tarih_el.get_text(" ")) if tarih_el else "",
        ))
    return ilanlar


def detay(ilan: Ilan) -> Ilan:
    html = html_getir(ilan.url)
    ilan.metin = html_metne(html)
    # Bazı belediyeler ilan metnini sayfaya değil ek PDF'e koyuyor. Sayfa metni kısa kalırsa,
    # duyuruya ait (adresinde "dokuman" geçen) PDF'leri de okuyup ekliyoruz.
    if len(ilan.metin) < 2500:
        for pdf in dict.fromkeys(re.findall(r'href="([^"]+\.pdf)"', html, flags=re.I)):
            if "dokuman" not in pdf.lower() or "meclis" in pdf.lower():
                continue
            try:
                ilan.metin += " " + pdf_metni(urljoin(ilan.url, pdf))
            except Exception:
                pass  # Ek okunamazsa sayfa metniyle devam; kademe gerekirse "İncele"ye düşürür.
    ilan.son_basvuru = son_basvuru_bul(ilan.metin)
    return ilan
