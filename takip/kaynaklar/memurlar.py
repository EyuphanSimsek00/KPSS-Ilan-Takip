"""ilan.memurlar.net — en hızlı toplayıcı (rapor 4.1)."""

import json
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from ..metin import html_getir, html_metne, son_basvuru_bul, soup
from ..model import Ilan

ANA = "https://ilan.memurlar.net/"


def listele(ayar: dict) -> list[Ilan]:
    ilanlar, gorulen = [], set()
    for kategori in ayar.get("kategoriler", []):
        # Expire=false: sadece yayında olan ilanlar; süresi geçmişlerle uğraşmaya gerek yok.
        s = soup(f"{ANA}kategori/{kategori}/?Expire=false")
        for a in s.select("div.content-items a.item"):
            url = urljoin(ANA, a.get("href", ""))
            if "/ilan/" not in url or url in gorulen:
                continue
            gorulen.add(url)  # Aynı ilan birden çok kategoride çıkabiliyor.
            zaman = a.find("time")
            ilanlar.append(Ilan(
                kaynak="memurlar",
                url=url,
                baslik=a.get("title") or a.get_text(" ", strip=True),
                tarih=(zaman.get("datetime", "") if zaman else "")[:10],
            ))
    return ilanlar


def detay(ilan: Ilan) -> Ilan:
    html = html_getir(ilan.url)
    s = BeautifulSoup(html, "lxml")
    # Sayfa, ilanın tam metnini JobPosting yapısal verisinin "qualifications" alanında taşıyor.
    # Sayfa tasarımı değişse bile bu veri genelde korunuyor, o yüzden HTML kazımaktan daha sağlam.
    for blok in s.find_all("script", type="application/ld+json"):
        try:
            veri = json.loads(blok.string or "", strict=False)
        except json.JSONDecodeError:
            continue
        if isinstance(veri, dict) and veri.get("@type") == "JobPosting":
            ilan.metin = html_metne(BeautifulSoup(veri.get("qualifications", ""), "lxml").get_text())
            ozet = veri.get("description", "")
            ilan.son_basvuru = son_basvuru_bul(ozet) or son_basvuru_bul(ilan.metin)
            # "Sayıştay Başkanlığından:" gibi ilk satır asıl kurumu veriyor.
            ilan.kurum = ilan.metin.split(":")[0][:80] if ":" in ilan.metin[:100] else ""
            return ilan
    # Yapısal veri yoksa sayfanın tüm metnine düşüyoruz; kademe tarafı yine çalışır, sadece daha gürültülü.
    ilan.metin = html_metne(html)
    ilan.son_basvuru = son_basvuru_bul(ilan.metin)
    return ilan
