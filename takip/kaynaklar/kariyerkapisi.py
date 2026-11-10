"""Kariyer Kapısı — kamu kurumlarının 4/B ve diğer işe alım ilanlarının resmî portalı (rapor 4.1).

Site e-Devlet girişi istiyor ama sadece başvuru için. İlan listesi ve ilan metni, sitenin kendi sayfasının da
kullandığı herkese açık servislerden ("...Public") geliyor. Tarayıcı açmaya (Playwright) gerek kalmıyor.

Not: Modemin DNS'i bu alan adını çözemiyordu; Wi-Fi DNS'i 8.8.8.8 yapıldıktan sonra erişim açıldı.
Ethernet'e geçilirse ya da DNS geri alınırsa kaynak sağlığı uyarısı gelir.
"""

import re

from ..metin import bosluk_duzelt, post_json
from ..model import Ilan

API = "https://api.kariyerkapisi.gov.tr/api"
SITE = "https://kariyerkapisi.gov.tr"
# Sitenin kendi sayfası bu başlıklarla istek atıyor; servis farklı kaynaktan gelen istekleri reddedebilir.
BASLIKLAR = {"Origin": SITE, "Referer": f"{SITE}/isealim"}
BASVURULU = 1  # ilanTipi 1: Kariyer Kapısı üzerinden başvurulan ilan; 2: kurumun kendi sitesine yönlendiren ilan.


def _tarih(iso: str) -> str:
    # "2026-11-25T23:59:00" → "25.11.2026" (mesajlardaki ve son_basvuru_bul'daki biçimle aynı olsun diye)
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", iso or "")
    return f"{m.group(3)}.{m.group(2)}.{m.group(1)}" if m else ""


def listele(ayar: dict) -> list[Ilan]:
    # Filtresiz istek tüm aktif ilanları döndürüyor; filtrelemeyi kendi kademe kurallarımız yapıyor.
    veri = post_json(f"{API}/ilan/GetIseAlimPage", {"krM_ID": 0, "searchText": "", "il": "0", "ilanTuru": "0"}, BASLIKLAR)
    ilanlar = []
    for k in veri.get("searchIlan") or []:
        if k.get("ilanTipi") == BASVURULU or not k.get("basvuruLinki"):
            url = f"{SITE}/IlanDetay?i={k['guid']}"
        else:
            url = k["basvuruLinki"]
        ilan = Ilan(
            kaynak="kariyerkapisi",
            url=url,
            baslik=bosluk_duzelt(k.get("ilanBaslik", "")),
            kurum=bosluk_duzelt(k.get("kurumAdi", "")),
            tarih=_tarih(k.get("basTarih", "")),
            son_basvuru=_tarih(k.get("bitTarih", "")),
        )
        ilan.guid = k.get("guid")  # Detay servisi URL'yi değil guid'i istiyor.
        ilanlar.append(ilan)
    return ilanlar


def detay(ilan: Ilan) -> Ilan:
    guid = getattr(ilan, "guid", None) or (re.search(r"[?&]i=([\w-]+)", ilan.url) or [None, None])[1]
    if not guid:
        return ilan  # Kurumun kendi sitesine yönlendiren ilan; metin Kariyer Kapısı'nda yok.
    veri = post_json(f"{API}/ilan/GetIlanPreviewPublic", {"ilanGuid": guid}, BASLIKLAR)
    # İlan metni BBCode biçiminde ("[justify][size=14pt]..."); köşeli parantezli etiketleri atıyoruz.
    ham = veri.get("ilanMetni") or ""
    ilan.metin = bosluk_duzelt(re.sub(r"\[/?[a-zA-Z*]+(=[^\]]*)?\]", " ", ham))
    ilan.son_basvuru = _tarih(veri.get("bitTarih", "")) or ilan.son_basvuru
    return ilan
