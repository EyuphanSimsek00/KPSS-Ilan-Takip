"""Resmî Gazete İlân Bölümü — üniversite ve kurum alım ilanlarının hukuken geçerli metni (rapor 4.1).

Günlük ilan sayfaları /ilanlar/eskiilanlar/YYYY/MM/YYYYMMDD-N.htm adresinde. N her gün değişebiliyor
(yargı ilanları, artırma-eksiltme, çeşitli ilanlar...), o yüzden bölüm numarasına değil başlığa bakıyoruz:
personel alım ilanları "ÇEŞİTLİ İLÂNLAR" bölümünde çıkıyor.
"""

from datetime import date, timedelta
from urllib.parse import urljoin

import requests

from ..metin import bosluk_duzelt, pdf_metni, son_basvuru_bul, soup, tr_kucuk
from ..model import Ilan

TABAN = "https://www.resmigazete.gov.tr/ilanlar/eskiilanlar/"


def _gunun_bolumleri(gun: date):
    # Gelecek bir günün sayfası yok; gece yarısından önce çalışırsa boşuna 8 istek atmasın.
    if gun > date.today():
        return
    for n in range(1, 9):
        url = f"{TABAN}{gun:%Y/%m/%Y%m%d}-{n}.htm"
        try:
            yield url, soup(url)
        except requests.HTTPError:
            # Numaralar ardışık değil: bazı günler -1 yok ama -4 var. O yüzden 404'te durmuyoruz, sadece atlıyoruz.
            continue


def listele(ayar: dict) -> list[Ilan]:
    ilanlar = []
    bugun = date.today()
    for geri in range(ayar.get("geriye_gun", 3)):
        gun = bugun - timedelta(days=geri)
        for url, s in _gunun_bolumleri(gun):
            sayfa = tr_kucuk(s.get_text(" "))
            if "çeşitli ilânlar" not in sayfa and "çeşitli ilanlar" not in sayfa:
                continue
            for a in s.find_all("a", href=True):
                if not a["href"].lower().endswith(".pdf"):
                    continue
                kurum = bosluk_duzelt(a.get_text(" ")).rstrip(":")
                if not kurum:
                    continue
                ilanlar.append(Ilan(
                    kaynak="resmigazete",
                    url=urljoin(url, a["href"]),
                    baslik=kurum,  # Resmî Gazete listesinde sadece kurum adı var; asıl başlık PDF'in içinde.
                    kurum=kurum,
                    tarih=gun.isoformat(),
                ))
    return ilanlar


def detay(ilan: Ilan) -> Ilan:
    ilan.metin = pdf_metni(ilan.url)
    # Başlık olarak PDF'in ilk cümlesini kullanıyoruz ("... SÖZLEŞMELİ PERSONEL ALIM İLANI" gibi), mesajda daha anlamlı duruyor.
    ilk = ilan.metin[len(ilan.kurum) + 1: len(ilan.kurum) + 120].strip(" :")
    if ilk:
        ilan.baslik = f"{ilan.kurum} — {ilk}"
    ilan.son_basvuru = son_basvuru_bul(ilan.metin)
    return ilan


def personel_ilani_mi(ilan: Ilan) -> bool:
    # Çeşitli İlanlar'da ihale, yönetmelik, akademik ilan da var. Personel alımı olmayanları kademeye sokmuyoruz
    # ki "ön lisans yok" diye D'ye düşen yüzlerce ihale ilanı kayıtları kirletmesin.
    m = tr_kucuk(ilan.metin[:3000])
    return any(k in m for k in ("personel alım", "personeli alım", "sözleşmeli personel", "istihdam edilmek üzere",
                                "alım ilanı", "atanmak üzere", "kpss"))
