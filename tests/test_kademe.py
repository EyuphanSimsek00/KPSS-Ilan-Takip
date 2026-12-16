"""Kademe kurallarını gerçek ilanlardan alınmış örneklerle sınıyoruz. Profil dosyası değiştiğinde bu testler
kuralların hâlâ beklendiği gibi çalıştığını gösteriyor."""

from pathlib import Path

import pytest
import yaml

from takip.kademe import degerlendir
from takip.metin import son_basvuru_bul, tr_kucuk
from takip.model import Ilan

# CI'da kişisel profil.yaml yok; kurallar örnek profille sınanıyor.
PROFIL = yaml.safe_load((Path(__file__).resolve().parent.parent / "config" / "profil.ornek.yaml").read_text(encoding="utf-8"))

# Metin 300 karakterin altında kalırsa "okunamadı" sayılıyor; testlerde gerçekçi uzunluk için genel şartları ekliyoruz.
GENEL = (" 657 sayılı Devlet Memurları Kanununun 48 inci maddesinde belirtilen genel şartları taşımak. "
         "Başvurular e-Devlet üzerinden Kariyer Kapısı aracılığıyla alınacaktır. Eksik belgeli başvurular "
         "değerlendirmeye alınmayacaktır. Gerçeğe aykırı beyanda bulunanların atamaları iptal edilecektir. ")


def ilan(baslik, metin="", kurum=""):
    return Ilan(kaynak="test", url="http://x", baslik=baslik, kurum=kurum, metin=metin + (GENEL if metin else ""))


SAYISTAY = (
    "Sayıştay Başkanlığından: SÖZLEŞMELİ ÇÖZÜMLEYİCİ & SÖZLEŞMELİ PROGRAMCI ALIM İLANI 3 sözleşmeli çözümleyici, "
    "9 sözleşmeli programcı (lisans), 4 sözleşmeli programcı (ön lisans) ön lisans mezunları için KPSSP93 puan "
    "türünde en az 60 puan. D-Programcı (Ön Lisans) pozisyonu: Yükseköğretim kurumlarının bilgisayar programcılığı "
    "ile ilgili bölümlerinden ön lisans düzeyinde mezun olmak. Yabancı Dil Sınavından (YDS) en az (D) düzeyinde. "
    "sözlü sınav yapılmak suretiyle. Başvurular, 11.11.2026-25.11.2026 tarihleri arasında alınacaktır."
)


def test_sayistay_programci_A():
    d = degerlendir(ilan("Sayıştay 16 sözleşmeli personel alacak", SAYISTAY), PROFIL)
    assert d.kademe == "A"
    assert d.il == "ankara"
    assert any("YDS" in u or "yds" in u for u in d.uyarilar)  # Dil şartı mutlaka göze sokulmalı.


def test_son_basvuru_araliktan():
    assert son_basvuru_bul(SAYISTAY) == "25.11.2026"
    assert son_basvuru_bul("Son başvuru tarihi 25 Kasım 2026") == "25.11.2026"


@pytest.mark.parametrize("baslik", [
    "TCDD 12 hat bakım onarım memuru alacak",
    "Kentsel Dönüşüm Başkanlığı 11 koruma ve güvenlik görevlisi alacak",
    "SGK 20 destek personeli alacak",
    "İzmir Bornova Belediyesi 10 İşçi Alacak",
    "KOSGEB sözleşmeli bilişim personeli alacak",
])
def test_eleme_basligi_D_ornekleri(baslik):
    assert degerlendir(ilan(baslik, SAYISTAY), PROFIL).kademe == "D"


def test_mgk_tekniker_3249_A():
    metin = ("Milli Güvenlik Kurulu Genel Sekreterliği sözleşmeli tekniker alımı. Ön lisans mezunları KPSSP93. "
             "Nitelik kodu 3249 Bilgisayar Programcılığı ön lisans programından mezun olmak.")
    assert degerlendir(ilan("MGK Genel Sekreterliği 2 tekniker alacak", metin), PROFIL).kademe == "A"


def test_ankara_belediye_buro_3001_B():
    metin = ("Ankara İli Etimesgut Belediye Başkanlığı büro personeli alımı. Ön lisans programlarının herhangi "
             "birinden mezun olmak. KPSSP93 puan türünden en az 60 puan.")
    assert degerlendir(ilan("Ankara Etimesgut Belediyesi 3 büro personeli alacak", metin), PROFIL).kademe == "B"


def test_diger_il_programci_C():
    metin = ("İzmir Bakırçay Üniversitesi sözleşmeli programcı. Ön lisans: Bilgisayar Programcılığı ön lisans "
             "programından mezun olmak. KPSSP93.")
    assert degerlendir(ilan("İzmir Bakırçay Üniversitesi 2 sözleşmeli programcı alacak", metin), PROFIL).kademe == "C"


def test_kapali_kod_D():
    metin = "Ankara Üniversitesi tekniker. Ön lisans 3248 nitelik kodlu programlardan mezun olmak. KPSSP93."
    assert degerlendir(ilan("Ankara Üniversitesi 1 tekniker alacak", metin), PROFIL).kademe == "D"


def test_sadece_lisans_D():
    metin = "Hacettepe Üniversitesi sözleşmeli personel. Lisans mezunu olmak, KPSSP3 puan türü."
    assert degerlendir(ilan("Hacettepe Üniversitesi 5 sözleşmeli personel alacak", metin), PROFIL).kademe == "D"


def test_metin_okunamadi_hedef_ilde_INCELE():
    d = degerlendir(ilan("Kırıkkale Üniversitesi 4 sözleşmeli personel alacak"), PROFIL)
    assert d.kademe == "INCELE"
    assert d.il == "kırıkkale"


def test_memurlari_kanunu_buro_sayilmaz():
    # "Devlet Memurları Kanunu" geçiyor diye her ilan büro unvanı sayılmamalı.
    metin = "Ankara Üniversitesi sözleşmeli personel. Ön lisans programlarının herhangi birinden mezun. KPSSP93."
    d = degerlendir(ilan("Ankara Üniversitesi sözleşmeli personel alacak", metin), PROFIL)
    assert d.kademe == "INCELE"  # Bölüm uygun ama unvan tanınamadı → elle bakılsın.


def test_turkce_kucuk_harf():
    assert tr_kucuk("İŞÇİ ALIMI") == "işçi alımı"
    assert tr_kucuk("KIRIKKALE") == "kırıkkale"


def test_tasra_universitesi_ankara_sayilmaz():
    # Metinde "Daire Başkanlığı" geçse de Marmara Üniversitesi merkezi kurum değil, Ankara sayılmamalı.
    metin = ("Marmara Üniversitesi Rektörlüğü Personel Daire Başkanlığı sözleşmeli personel. Ön lisans programlarının "
             "herhangi birinden mezun olmak. KPSSP93. Büro personeli.")
    d = degerlendir(ilan("Marmara Üniversitesi 10 sözleşmeli personel alacak", metin), PROFIL)
    assert d.il != "ankara"
    assert d.kademe == "D"


def test_ogrenim_duzeyi_yazmiyorsa_hedef_ilde_INCELE():
    # Belediye memur ilanlarında kadro tablosu çoğu zaman resim; metinde öğrenim düzeyi hiç geçmiyor.
    metin = "Ankara İli Etimesgut Belediye Başkanlığına ilk defa atanmak üzere memur alım ilanı. Unvan: Memur."
    d = degerlendir(ilan("Ankara Etimesgut Belediyesi 2 memur alacak", metin), PROFIL)
    assert d.kademe == "INCELE"


def test_ilan_olmayan_duyuru_INCELE_olmaz():
    # Adalet PGM'deki "nakil çalışması" duyurusu Ankara'da ve "memur" geçiyor ama alım ilanı değil.
    metin = "Adalet Bakanlığı kadrolu personelin isteğe bağlı nakil çalışması. Zabıt kâtibi ve memur unvanları."
    assert degerlendir(ilan("Kadrolu Personelin İsteğe Bağlı Nakil Çalışması", metin, "Adalet Bakanlığı"), PROFIL).kademe == "D"


def test_zabit_katibi_ankara_B():
    metin = ("Adalet Bakanlığı sözleşmeli zabıt kâtibi alım ilanı. Ön lisans programlarının herhangi birinden mezun "
             "olmak. KPSSP93 puan türünden en az 70 puan.")
    assert degerlendir(ilan("Sözleşmeli Zabıt Kâtibi Alımı İlanı", metin, "Adalet Bakanlığı"), PROFIL).kademe == "B"


def test_genel_suzgec_buyuk_harf():
    from takip.kaynaklar.genel import HARIC, PERSONEL
    b = tr_kucuk("SÖZLEŞMELİ PERSONEL ALIM İLANI")
    assert PERSONEL.search(b) and not HARIC.search(b)
    assert HARIC.search(tr_kucuk("GENEL SEKRETERİN PERSONELLE BAYRAMLAŞMASI"))


def test_cok_unvanli_ilan_elenmez():
    metin = ("Adalet Bakanlığı sözleşmeli zabıt kâtibi, mübaşir, koruma ve güvenlik görevlisi alım ilanı. Zabıt kâtibi "
             "için ön lisans programlarının herhangi birinden mezun olmak. KPSSP93.")
    baslik = "Sözleşmeli Zabıt Kâtibi, Mübaşir, Koruma ve Güvenlik Görevlisi Alım İlanı"
    assert degerlendir(ilan(baslik, metin, "Adalet Bakanlığı"), PROFIL).kademe == "B"


def test_kira_ilani_INCELE_olmaz():
    d = degerlendir(ilan("Emlak Müdürlüğümüzce 19 adet taşınmazın kiraya verilme ilanı", kurum="Kırıkkale Belediyesi"), PROFIL)
    assert d.kademe == "D"
