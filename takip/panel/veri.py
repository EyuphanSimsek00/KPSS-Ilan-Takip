"""Panelin okuduğu her şey burada. Veritabanına ve dosyalara hiçbir yerde yazmıyoruz:
panel bozulsa ya da kapansa tarama ve bekçi etkilenmesin."""

import re
import sqlite3
from datetime import datetime, timedelta

from .. import bekci
from ..__main__ import KOK, SAGLIK_ESIGI
from ..db import YOL
from ..mesaj import kaynak_adi

KILIT = KOK / "data" / "tarama.kilit"
LOGLAR = {"takip": KOK / "logs" / "takip.log", "bekci": KOK / "logs" / "bekci.log"}
KADEMELER = ("A", "B", "INCELE", "ALARM", "D")

# Hata mesajları ve yığın izleri Telegram adresini (bot token'ı dahil) içerebiliyor; ekrana düşmesin.
_TOKEN = re.compile(r"bot\d+:[\w-]+")


def baglan():
    """Salt okunur bağlantı. db.baglan() her açılışta şema scripti çalıştırıp yazdığı için burada kullanmıyoruz."""
    db = sqlite3.connect(f"{YOL.as_uri()}?mode=ro", uri=True, timeout=5)
    db.row_factory = sqlite3.Row
    return db


def tarama_suruyor() -> bool:
    """Kilidi almadan bakıyoruz: panel kilidi alsaydı tam o anda başlayan gerçek tarama "başka tarama sürüyor" diye atlanırdı.
    Windows'ta başka süreçten kilitli bölgeyi okumak PermissionError verir, kilit buna dayanıyor."""
    try:
        with open(KILIT, "rb") as f:
            f.read(1)
        return False
    except PermissionError:
        return True
    except OSError:
        return False


def sonraki_tarama(simdi: datetime) -> datetime:
    adaylar = [
        (simdi + timedelta(days=gun)).replace(hour=saat, minute=0, second=0, microsecond=0)
        for gun in (0, 1) for saat in bekci.SAATLER
    ]
    return min(a for a in adaylar if a > simdi)


def _kaynak(satir) -> dict:
    s = dict(satir)
    s["ad"] = kaynak_adi(s["kaynak"])
    if s["ardisik_hata"] >= SAGLIK_ESIGI:
        s["durum"] = "hata"
    elif s["ardisik_hata"] > 0 or not s["son_basari"]:
        s["durum"] = "dikkat"
    else:
        s["durum"] = "iyi"
    return s


def durum() -> dict:
    simdi = datetime.now()
    suruyor = tarama_suruyor()
    # Projeyi yeni kuran birinde veritabanı ilk taramada oluşuyor. Dosya yokken salt okunur bağlantı hata veriyor;
    # bunu "sunucu hatası" diye göstermek yerine ne yapılacağını söyleyen ayrı bir durum dönüyoruz.
    if not YOL.exists():
        return {
            "simdi": simdi.isoformat(timespec="seconds"),
            "saglik": "kurulum",
            "baslik": "Henüz tarama yapılmadı",
            "suruyor": suruyor,
            "son_tarama": None,
            "kacan": None,
            "sonraki_tarama": sonraki_tarama(simdi).isoformat(timespec="seconds"),
            "kaynaklar": [],
            "sayim": {k: {"toplam": 0, "bildirilen": 0} for k in KADEMELER},
        }
    db = baglan()
    try:
        son = bekci.son_tarama_oku(db)
        kacan = bekci.kacan_tarama(son, simdi)
        kaynaklar = [_kaynak(r) for r in db.execute(
            "SELECT kaynak, ardisik_hata, son_basari, son_hata FROM kaynak_saglik ORDER BY kaynak")]
        sayim = {k: {"toplam": 0, "bildirilen": 0} for k in KADEMELER}
        for kademe, n, b in db.execute("SELECT kademe, COUNT(*), SUM(bildirildi) FROM ilanlar GROUP BY kademe"):
            sayim[kademe] = {"toplam": n, "bildirilen": b or 0}
    finally:
        db.close()

    sorunlu = [k for k in kaynaklar if k["durum"] == "hata"]
    # Kaçan tarama en ağır durum: kullanıcı haberi hiç almamış olabilir. Tek tek kaynak hataları ise "dikkat".
    if kacan:
        saglik, baslik = "kotu", f"{kacan:%d.%m %H:%M} taraması yapılmamış"
    elif son is None:
        saglik, baslik = "kotu", "Henüz hiç tarama kaydı yok"
    elif sorunlu:
        saglik, baslik = "dikkat", f"{len(sorunlu)} kaynak okunamıyor"
    else:
        saglik, baslik = "iyi", "Her şey yolunda"

    return {
        "simdi": simdi.isoformat(timespec="seconds"),
        "saglik": saglik,
        "baslik": baslik,
        "suruyor": suruyor,
        "son_tarama": son.isoformat(timespec="seconds") if son else None,
        "kacan": kacan.isoformat(timespec="seconds") if kacan else None,
        "sonraki_tarama": sonraki_tarama(simdi).isoformat(timespec="seconds"),
        "kaynaklar": kaynaklar,
        "sayim": sayim,
    }


def ilanlar(kademe: str, limit: int = 100) -> list[dict]:
    """kademe: 'onemli' (D hariç hepsi) ya da tek bir kademe."""
    if kademe == "onemli":
        kosul, arg = "kademe != 'D'", ()
    elif kademe in KADEMELER:
        kosul, arg = "kademe = ?", (kademe,)
    else:
        raise ValueError("geçersiz kademe")
    if not YOL.exists():
        return []
    db = baglan()
    try:
        satirlar = db.execute(
            f"SELECT kimlik, kaynak, url, baslik, kurum, il, kademe, gerekce, son_basvuru, ilk_gorulme, bildirildi "
            f"FROM ilanlar WHERE {kosul} ORDER BY ilk_gorulme DESC, rowid DESC LIMIT ?", (*arg, limit)).fetchall()
    finally:
        db.close()
    sonuc = []
    for r in satirlar:
        d = dict(r)
        d["kaynak_adi"] = kaynak_adi(d["kaynak"])
        sonuc.append(d)
    return sonuc


def log_son(ad: str, satir: int = 60) -> list[str]:
    yol = LOGLAR[ad]
    try:
        with open(yol, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 96 * 1024))
            metin = f.read().decode("utf-8", errors="replace")
    except OSError:
        return []
    return [_TOKEN.sub("bot***", s) for s in metin.splitlines()[-satir:]]
