"""Panelin veri katmanı ve güvenlik kapıları. Panel yalnızca okuyor; asıl riskler yanlış sağlık durumu göstermek,
yazma yapmak ve yerel sunucuyu dışarıdan tetiklenebilir bırakmak olduğu için onları sınıyoruz."""

import json
import threading
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from http.server import ThreadingHTTPServer

import pytest

from takip import db as vt
from takip.model import Degerlendirme, Ilan
from takip.panel import __main__ as sunucu
from takip.panel import veri


@pytest.fixture
def veritabani(tmp_path, monkeypatch):
    yol = tmp_path / "takip.db"
    monkeypatch.setattr(veri, "YOL", yol)
    monkeypatch.setattr(veri, "KILIT", tmp_path / "tarama.kilit")  # dosya yok: tarama sürmüyor
    db = vt.baglan(yol)
    yield db
    db.close()


def _ilan(db, kimlik, kademe, bildirildi=False):
    ilan = Ilan(kaynak="memurlar", url=f"https://ornek.gov.tr/{kimlik}", baslik=f"İlan {kimlik}", kurum="Örnek Kurum")
    vt.ilan_kaydet(db, ilan, Degerlendirme(kademe, ["gerekçe"], [], "Ankara"), bildirildi)


def _taramayi_kaydet(db, zaman: datetime):
    vt.ayar_yaz(db, "son_tarama", zaman.isoformat(timespec="seconds"))
    db.commit()


def test_guncel_tarama_saglikli_gorunur(veritabani):
    _taramayi_kaydet(veritabani, datetime.now() - timedelta(minutes=5))
    d = veri.durum()
    assert d["saglik"] in ("iyi", "kotu")  # saat dilimine göre planlı tarama penceresi dışında kalabilir
    if d["kacan"] is None:
        assert d["saglik"] == "iyi"


def test_eski_tarama_kotu_gorunur(veritabani):
    _taramayi_kaydet(veritabani, datetime.now() - timedelta(days=5))
    d = veri.durum()
    assert d["saglik"] == "kotu"
    assert d["kacan"] is not None


def test_bos_veritabaninda_kurulum_durumu(veritabani):
    # --deneme ve bekçi veritabanını boş olarak oluşturuyor; bu "tarama kaçtı" değil, ilk kurulum sayılmalı.
    d = veri.durum()
    assert d["saglik"] == "kurulum"
    assert d["son_tarama"] is None and d["kacan"] is None


def test_veritabani_yoksa_kurulum_durumu(tmp_path, monkeypatch):
    # Projeyi yeni kuran biri paneli ilk taramadan önce açarsa hata değil yol gösteren bir durum görmeli.
    yol = tmp_path / "takip.db"
    monkeypatch.setattr(veri, "YOL", yol)
    monkeypatch.setattr(veri, "KILIT", tmp_path / "tarama.kilit")
    d = veri.durum()
    assert d["saglik"] == "kurulum"
    assert d["kaynaklar"] == [] and d["son_tarama"] is None
    assert veri.ilanlar("onemli") == []
    assert not yol.exists()  # panel veritabanını kendisi oluşturmamalı


def test_ardisik_hata_esigi_kaynagi_hataya_cevirir(veritabani):
    vt.saglik_guncelle(veritabani, "kurum:Yargıtay", False, "zaman aşımı")
    vt.saglik_guncelle(veritabani, "memurlar", True)
    veritabani.commit()
    d = veri.durum()
    durumlar = {k["kaynak"]: k["durum"] for k in d["kaynaklar"]}
    assert durumlar == {"kurum:Yargıtay": "dikkat", "memurlar": "iyi"}  # 1 hata henüz uyarı eşiği değil

    vt.saglik_guncelle(veritabani, "kurum:Yargıtay", False, "zaman aşımı")
    veritabani.commit()
    assert {k["kaynak"]: k["durum"] for k in veri.durum()["kaynaklar"]}["kurum:Yargıtay"] == "hata"
    assert next(k for k in veri.durum()["kaynaklar"] if k["kaynak"] == "kurum:Yargıtay")["ad"] == "Yargıtay"


def test_ilan_filtresi(veritabani):
    for i, k in enumerate(["A", "B", "INCELE", "D", "D"]):
        _ilan(veritabani, f"x{i}", k)
    veritabani.commit()
    assert sorted(i["kademe"] for i in veri.ilanlar("onemli")) == ["A", "B", "INCELE"]
    assert len(veri.ilanlar("D")) == 2
    assert veri.durum()["sayim"]["D"]["toplam"] == 2
    with pytest.raises(ValueError):
        veri.ilanlar("A'; DROP TABLE ilanlar; --")


def test_panel_veritabanina_yazamaz(veritabani):
    db = veri.baglan()
    with pytest.raises(Exception):
        db.execute("INSERT INTO ayar VALUES ('x', 'y')")
    db.close()


def test_log_icindeki_bot_token_gizlenir(tmp_path, monkeypatch):
    log = tmp_path / "takip.log"
    log.write_text("ERROR https://api.telegram.org/bot123456:ABC-def_GHI/sendMessage hata\nikinci satır\n", encoding="utf-8")
    monkeypatch.setitem(veri.LOGLAR, "takip", log)
    satirlar = veri.log_son("takip")
    assert "123456" not in "".join(satirlar)
    assert "bot***" in satirlar[0]
    assert satirlar[-1] == "ikinci satır"


def test_log_yoksa_bos_doner(tmp_path, monkeypatch):
    monkeypatch.setitem(veri.LOGLAR, "bekci", tmp_path / "yok.log")
    assert veri.log_son("bekci") == []


@pytest.fixture
def canli(veritabani, monkeypatch):
    """Gerçek sunucuyu boş bir portta ayağa kaldırıp HTTP seviyesindeki kapıları deniyoruz."""
    s = ThreadingHTTPServer(("127.0.0.1", 0), sunucu.Isleyici)
    adres = f"127.0.0.1:{s.server_address[1]}"
    monkeypatch.setattr(sunucu, "IZINLI_HOST", {adres})
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield adres
    s.shutdown()
    s.server_close()


def _istek(adres, yol, yontem="GET", basliklar=None):
    r = urllib.request.Request(f"http://{adres}{yol}", method=yontem, headers=basliklar or {})
    try:
        with urllib.request.urlopen(r, timeout=5) as c:
            return c.status, c.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def test_sayfa_ve_api_cevap_verir(canli):
    kod, govde = _istek(canli, "/")
    assert kod == 200 and b"KPSS" in govde
    kod, govde = _istek(canli, "/api/durum")
    assert kod == 200 and "saglik" in json.loads(govde)


def test_yabanci_host_reddedilir(canli):
    # DNS rebinding: Host başlığı bizim adresimiz değilse veri verilmemeli.
    assert _istek(canli, "/api/durum", basliklar={"Host": "kotu-site.example"})[0] == 403


def test_kapat_ozel_baslik_olmadan_calismaz(canli):
    assert _istek(canli, "/api/kapat", "POST")[0] == 404
    assert _istek(canli, "/api/kapat", "GET")[0] == 404


def test_gecersiz_kademe_400(canli):
    assert _istek(canli, "/api/ilanlar?kademe=zzz")[0] == 400
    assert _istek(canli, "/api/log?ad=../../.env")[0] == 400


def test_ikinci_sunucu_ayni_porta_baglanamaz():
    # Windows'ta SO_REUSEADDR yüzünden ikinci panel sessizce aynı porta binebiliyordu; "zaten açık" kontrolü bu yüzden çalışmıyordu.
    ilk = sunucu.Sunucu(("127.0.0.1", 0), sunucu.Isleyici)
    try:
        with pytest.raises(OSError):
            sunucu.Sunucu(ilk.server_address, sunucu.Isleyici)
    finally:
        ilk.server_close()
