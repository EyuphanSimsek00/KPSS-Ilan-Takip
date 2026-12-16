"""Profil şablonu: kişisel profil depoda yok, örneği var. Bu testler örneğin eksiksiz kaldığını
ve profil kurulmamışsa programın ne yapılacağını söylediğini kontrol ediyor."""

from pathlib import Path

import pytest
import yaml

import takip.__main__ as ana
from takip import mesaj
from takip.model import Ilan

CONFIG = Path(__file__).resolve().parent.parent / "config"
ORNEK = yaml.safe_load((CONFIG / "profil.ornek.yaml").read_text(encoding="utf-8"))


def test_profil_yoksa_anlasilir_hata(tmp_path, monkeypatch):
    monkeypatch.setattr(ana, "KOK", tmp_path)
    with pytest.raises(SystemExit, match="profil.ornek.yaml"):
        ana.profil_oku()


@pytest.mark.skipif(not (CONFIG / "profil.yaml").exists(), reason="kişisel profil yalnızca yerelde var")
def test_ornek_profil_kisisel_profille_ayni_alanlara_sahip():
    # Kişisel profile yeni bir alan eklenip örneğe eklenmezse, depodan kuran biri KeyError alır.
    kisisel = yaml.safe_load((CONFIG / "profil.yaml").read_text(encoding="utf-8"))
    assert set(ORNEK) == set(kisisel)


def test_osym_alarmi_profildeki_kodlari_kullanir():
    profil = {**ORNEK, "uygun_kodlar": ["4401", "3001"]}
    ilan = Ilan(kaynak="osym", baslik="KPSS-2026/2 Tercih Kılavuzu", url="https://www.osym.gov.tr/x")
    metin = mesaj.osym_alarmi(ilan, profil)
    assert "4401 + 3001" in metin
    assert "3249" not in metin


def test_osym_alarmi_tirnaksiz_kodlarda_cokmez():
    # profil.yaml'da "uygun_kodlar: [4401, 3001]" yazılırsa YAML bunları sayı olarak okuyor.
    profil = {**ORNEK, "uygun_kodlar": [4401, 3001]}
    ilan = Ilan(kaynak="osym", baslik="KPSS-2026/2 Tercih Kılavuzu", url="https://www.osym.gov.tr/x")
    assert "4401 + 3001" in mesaj.osym_alarmi(ilan, profil)
