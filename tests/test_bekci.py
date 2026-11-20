"""Bekçinin "tarama kaçtı mı?" kararını sınıyoruz. Yanlış alarm da, kaçan taramayı görmemek de can sıkıcı;
sınır durumları (gece yarısı, tarama sürerken, bilgisayar sabah açıldığında) özellikle burada."""

from datetime import datetime

import pytest

from takip.bekci import kacan_tarama, son_beklenen


def t(s: str) -> datetime:
    return datetime.strptime(s, "%d.%m.%Y %H:%M")


@pytest.mark.parametrize("simdi, beklenen", [
    ("20.11.2026 10:00", "20.11.2026 09:00"),
    ("20.11.2026 19:00", "20.11.2026 18:00"),
    ("20.11.2026 09:30", "19.11.2026 18:00"),  # 09:00 taraması henüz sürüyor olabilir; pay dolmadan sayılmıyor
    ("20.11.2026 06:32", "19.11.2026 18:00"),  # sabah açılış: dünkü akşam taraması
    ("21.11.2026 00:10", "20.11.2026 18:00"),  # gece yarısını geçince dünü doğru buluyor
])
def test_son_beklenen(simdi, beklenen):
    assert son_beklenen(t(simdi)) == t(beklenen)


def test_bugunku_durum_yakalaniyor():
    # 20.11.2026'daki olay: son tarama 19.11 18:02, oturum 19:53'te açıldı.
    assert kacan_tarama(t("19.11.2026 18:02"), t("20.11.2026 19:55")) == t("20.11.2026 18:00")


def test_zamaninda_yapilan_tarama_alarm_vermez():
    assert kacan_tarama(t("20.11.2026 09:03"), t("20.11.2026 10:00")) is None
    assert kacan_tarama(t("20.11.2026 18:02"), t("20.11.2026 19:00")) is None


def test_elle_yapilan_gec_tarama_da_sayilir():
    # Kaçan sabah taramasını öğlen elle yaptıysak akşama kadar alarm yok.
    assert kacan_tarama(t("20.11.2026 13:00"), t("20.11.2026 17:00")) is None


def test_hic_tarama_yoksa_alarm():
    assert kacan_tarama(None, t("20.11.2026 10:00")) == t("20.11.2026 09:00")
