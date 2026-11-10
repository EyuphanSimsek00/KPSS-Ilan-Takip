"""ÖSYM duyuruları — burada ilan aramıyoruz, KPSS-2026/2 tercih kılavuzunun çıktığı anı yakalıyoruz (rapor 3.4)."""

import re
from urllib.parse import urljoin

from ..metin import bosluk_duzelt, soup
from ..model import Ilan

ANA = "https://www.osym.gov.tr/"
_TARIH = re.compile(r"^(\d{1,2} \w+ 20\d{2})\s*")


def listele(ayar: dict) -> list[Ilan]:
    s = soup(ANA + "Duyurular/Index")
    ilanlar, gorulen = [], set()
    for a in s.find_all("a", href=True):
        metin = bosluk_duzelt(a.get_text(" "))
        m = _TARIH.match(metin)
        # Duyuru linkleri "4 Kasım 2026 2026 KPSS ..." biçiminde tarihle başlıyor; menü linklerini böyle ayırıyoruz.
        if not m:
            continue
        url = urljoin(ANA, a["href"].strip())
        if url in gorulen:
            continue
        gorulen.add(url)
        ilanlar.append(Ilan(kaynak="osym", url=url, baslik=metin[m.end():], kurum="ÖSYM", tarih=m.group(1)))
    return ilanlar


def detay(ilan: Ilan) -> Ilan:
    return ilan  # Alarm kararı başlıktan veriliyor, metne gerek yok.
