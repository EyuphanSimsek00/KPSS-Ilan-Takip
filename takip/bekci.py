"""Bekçi: 09:00 / 18:00 taraması yapılmamışsa Telegram'a haber verir ve taramayı kendisi başlatır.

20.11.2026'da bilgisayar sabah yeniden başladı, akşama kadar oturum açılmadı. Asıl görev yalnızca oturum açıkken
çalıştığı için iki tarama da sessizce atlandı. Hata mesajı betiğin içinden gittiği için betik hiç başlamayınca
haber de gelmedi. Bekçi ayrı bir görev olarak oturumdan bağımsız çalışıyor (bkz. bekci_kur.ps1) ve bu boşluğu kapatıyor.

Kullanım:
    py -m takip.bekci           kontrol et, kaçan tarama varsa uyar ve tara
    py -m takip.bekci --deneme  sadece ne yapacağını yaz; mesaj göndermez, tarama başlatmaz
"""

import argparse
import logging
import subprocess
import sys
from datetime import datetime, timedelta

from dotenv import load_dotenv

from . import db as vt
from . import telegram
from .__main__ import KOK

log = logging.getLogger("bekci")

SAATLER = (9, 18)  # gorev_kur.ps1'deki tetikleyicilerle aynı olmalı.
# Tarama yaklaşık 3 dakika sürüyor; Windows uyanınca görevi birkaç dakika gecikmeli de başlatabiliyor.
# Planlanan saatten bu kadar süre geçmeden o taramayı "kaçtı" saymıyoruz, yoksa süren taramaya yanlış alarm veririz.
PAY = timedelta(minutes=45)


def son_beklenen(simdi: datetime) -> datetime:
    """Şu ana kadar bitmiş olması gereken en son planlı taramanın saati."""
    adaylar = [
        (simdi - timedelta(days=gun)).replace(hour=saat, minute=0, second=0, microsecond=0)
        for gun in (0, 1) for saat in SAATLER
    ]
    return max(a for a in adaylar if a + PAY <= simdi)


def kacan_tarama(son_tarama: datetime | None, simdi: datetime) -> datetime | None:
    """Kaçan taramanın planlı saatini döner; her şey yolundaysa None."""
    beklenen = son_beklenen(simdi)
    return beklenen if son_tarama is None or son_tarama < beklenen else None


def son_tarama_oku(db) -> datetime | None:
    deger = vt.ayar_oku(db, "son_tarama")
    if not deger:
        # "son_tarama" kaydı eklenmeden önceki taramalar için kaynakların son başarılı okunma zamanına bakıyoruz;
        # o da yalnızca tarama başarıyla bittiğinde kaydediliyor.
        deger = db.execute("SELECT MAX(son_basari) FROM kaynak_saglik").fetchone()[0] or ""
    return datetime.fromisoformat(deger) if deger else None


def kontrol(deneme: bool) -> int:
    load_dotenv(KOK / ".env")
    db = vt.baglan()
    simdi = datetime.now()
    son = son_tarama_oku(db)
    kacan = kacan_tarama(son, simdi)
    if kacan is None:
        log.info("Sorun yok. Son tarama: %s", son)
        db.close()
        return 0

    son_yazi = son.strftime("%d.%m.%Y %H:%M") if son else "hiç yok"
    log.warning("%s taraması yapılmamış (son tarama: %s)", kacan.strftime("%d.%m %H:%M"), son_yazi)
    if deneme:
        print(f"[DENEME] {kacan:%d.%m %H:%M} taraması kaçmış; uyarı gönderilip tarama başlatılacaktı.")
        db.close()
        return 0

    # Aynı kaçan tarama için bir kez uyarıyoruz. Tarama yine başarısız olursa asıl betik kendi ❌ mesajını gönderiyor;
    # bekçinin her çalışmasında aynı uyarıyı tekrarlamak sadece gürültü olur.
    if vt.ayar_oku(db, "bekci_uyari") != kacan.isoformat():
        try:
            telegram.gonder(f"⚠️ <b>{kacan:%d.%m %H:%M} taraması yapılmamış</b>\n"
                            f"Son başarılı tarama: {son_yazi}\nBekçi taramayı şimdi başlatıyor.")
            vt.ayar_yaz(db, "bekci_uyari", kacan.isoformat())
            db.commit()
        except Exception:
            log.exception("bekçi uyarısı gönderilemedi")
    db.close()

    # Taramayı ayrı süreçte çalıştırıyoruz: asıl betiğin kilidi, hata bildirimi ve günlüğü olduğu gibi devrede kalsın.
    sonuc = subprocess.run([sys.executable, "-X", "utf8", "-m", "takip"], cwd=KOK,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=25 * 60)
    log.info("Bekçinin başlattığı tarama bitti, çıkış kodu: %s", sonuc.returncode)
    return sonuc.returncode


def main():
    p = argparse.ArgumentParser(prog="takip.bekci", description="Kaçan taramayı yakalayan bekçi")
    p.add_argument("--deneme", action="store_true", help="göndermeden ve taramadan sadece kontrol et")
    a = p.parse_args()
    # Ayrı günlük dosyası: bekçi ile başlattığı tarama aynı anda yazarsa takip.log'un dönüşü (rotasyonu) bozulabiliyor.
    (KOK / "logs").mkdir(exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.FileHandler(KOK / "logs" / "bekci.log", encoding="utf-8"),
                                  logging.StreamHandler(sys.stdout)])
    try:
        return kontrol(a.deneme)
    except Exception:
        log.exception("bekçi çalışırken hata")
        return 1


if __name__ == "__main__":
    sys.exit(main())
