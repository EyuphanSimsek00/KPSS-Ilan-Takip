"""Ana akış: kaynakları tara → yeni ilanları değerlendir → Telegram'a bildir.

Kullanım:
    py -m takip                 normal çalıştırma (Görev Zamanlayıcı bunu çağırıyor)
    py -m takip --deneme        hiçbir şey göndermez, veritabanına yazmaz; mesajları ekrana basar
    py -m takip --test-bildirim Telegram ayarını denemek için tek bir test mesajı yollar
    py -m takip --ozet          haftalık özeti beklemeden hemen gönderir
    py -m takip --yoklama       günlük yoklama mesajını hemen gönderir (bildirim testi için)
"""

import argparse
import logging
from logging.handlers import RotatingFileHandler
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import yaml
from html import escape
from dotenv import load_dotenv

from . import db as vt
from . import mesaj, telegram
from .kademe import degerlendir
from .kaynaklar import KAYNAKLAR, genel, resmigazete
from .metin import iceriyor_mu, tr_kucuk
from .model import Degerlendirme, Ilan

KOK = Path(__file__).resolve().parent.parent
log = logging.getLogger("takip")

SAGLIK_ESIGI = 2  # Kaynak 2 çalıştırma üst üste okunamazsa (günde iki çalıştırmayla ~1 gün) uyarı gönderiliyor.


def yaml_oku(ad: str) -> dict:
    with open(KOK / "config" / ad, encoding="utf-8") as f:
        return yaml.safe_load(f)


def profil_oku() -> dict:
    # Kişisel profil depoya girmiyor, sadece örneği var. İlk kurulumda kopyalanmadıysa
    # FileNotFoundError yerine ne yapılacağını söyleyen bir hata daha işe yarıyor.
    if not (KOK / "config" / "profil.yaml").exists():
        raise SystemExit("config/profil.yaml bulunamadı. config/profil.ornek.yaml dosyasını profil.yaml adıyla "
                         "kopyalayıp kendi bölümüne, iline ve unvanlarına göre düzenle.")
    return yaml_oku("profil.yaml")


def gunluk_kur():
    (KOK / "logs").mkdir(exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        # Sistem aylarca çalışacak; günlük 1 MB'ı geçince yenisine geçiyor, son 3 dosya tutuluyor.
        handlers=[RotatingFileHandler(KOK / "logs" / "takip.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8"),
                  logging.StreamHandler(sys.stdout)],
    )


def osym_alarm_mi(ilan: Ilan, profil: dict) -> bool:
    b = tr_kucuk(ilan.baslik)
    kural = profil["osym_alarm"]
    return all(iceriyor_mu(b, k) for k in kural["zorunlu"]) and any(k in b for k in kural["herhangi"])


def suresi_gecmis(ilan: Ilan) -> bool:
    try:
        g, a, y = map(int, ilan.son_basvuru.split("."))
        return date(y, a, g) < date.today()
    except ValueError:
        return False  # Tarih bulunamadıysa ilanı gizlemiyoruz; eksik bilgi yüzünden fırsat kaçmasın.


def ayni_ilan_bildirildi_mi(db, ilan: Ilan) -> bool:
    # Aynı ilan hem memurlar.net'te hem Resmî Gazete'de çıkıyor. Son başvuru tarihi ve kurum adının ilk kelimesi
    # aynıysa ikinci kez bildirmiyoruz.
    if not ilan.son_basvuru:
        return False
    ilk_kelime = (tr_kucuk(ilan.kurum or ilan.baslik).split() or [""])[0]
    for r in db.execute("SELECT baslik, kurum FROM ilanlar WHERE bildirildi=1 AND son_basvuru=?", (ilan.son_basvuru,)):
        if ilk_kelime and ilk_kelime in tr_kucuk(f"{r['baslik']} {r['kurum']}"):
            return True
    return False


class Gonderici:
    """Deneme modunda mesajları göndermek yerine ekrana basıyor; ana akış iki durumu ayırt etmek zorunda kalmıyor."""

    def __init__(self, deneme: bool):
        self.deneme = deneme
        self.sayi = 0  # Bu çalıştırmada kaç mesaj gitti; günlük yoklamanın gerekip gerekmediğine buna bakarak karar veriyoruz.

    def __call__(self, metin: str):
        self.sayi += 1
        if self.deneme:
            print("\n----- [DENEME] gönderilecek mesaj -----\n" + metin + "\n---------------------------------------")
            return
        telegram.gonder(metin)


def kaynak_tara(ad: str, modul, ayar: dict, db, gonder) -> tuple[list[Ilan], bool]:
    try:
        ilanlar = modul.listele(ayar)
        # Kurum sayfalarında o gün personel ilanı olmaması normal; boş liste orada hata sayılmıyor.
        hata = "" if ilanlar or getattr(modul, "BOS_NORMAL", False) else "liste boş geldi"
    except Exception as e:
        ilanlar, hata = [], f"{type(e).__name__}: {e}"

    durum = vt.saglik_guncelle(db, ad, basarili=not hata, hata=hata)
    if hata:
        log.warning("%s okunamadı (%s. kez): %s", ad, durum["ardisik_hata"], hata)
        if durum["ardisik_hata"] >= SAGLIK_ESIGI and not durum["uyari_gonderildi"]:
            gonder(mesaj.saglik_uyarisi(ad, durum["ardisik_hata"], hata))
            vt.uyari_isaretle(db, ad, True)
    else:
        log.info("%s: %d ilan listelendi", ad, len(ilanlar))
        if durum["uyari_gonderildi"]:
            gonder(mesaj.saglik_duzeldi(ad))
            vt.uyari_isaretle(db, ad, False)
    return ilanlar, not hata


def ilan_isle(ilan: Ilan, modul, profil: dict) -> Degerlendirme:
    if ilan.kaynak == "osym":
        return Degerlendirme("ALARM" if osym_alarm_mi(ilan, profil) else "D", ["ÖSYM duyurusu"])

    # Önce başlığa bakıyoruz: başlıktan elenen ilan için detay sayfasını hiç indirmiyoruz, çalıştırma kısa sürüyor.
    on = degerlendir(ilan, profil)
    if on.kademe == "D" and any("başlıkta" in g for g in on.gerekceler):
        return on

    try:
        modul.detay(ilan)
        time.sleep(0.5)  # Kamu sitelerine art arda yüklenmemek için.
    except Exception as e:
        log.warning("detay okunamadı %s: %s", ilan.url, e)

    if ilan.kaynak == "resmigazete" and ilan.metin and not resmigazete.personel_ilani_mi(ilan):
        return Degerlendirme("D", ["personel alım ilanı değil"])
    return degerlendir(ilan, profil)


def haftalik_ozet_gerekli_mi(db, zorla: bool) -> bool:
    if zorla:
        return True
    simdi = datetime.now()
    hafta = f"{simdi.isocalendar().year}-{simdi.isocalendar().week}"
    return simdi.weekday() == 6 and simdi.hour >= 17 and vt.ayar_oku(db, "son_haftalik") != hafta


def haftalik_ozet(db) -> str:
    baslangic = (datetime.now() - timedelta(days=7)).isoformat(timespec="seconds")
    sayim = vt.haftalik_sayim(db, baslangic)
    toplam = sum(sayim.values())
    kademeler = " · ".join(f"{mesaj.SIMGE.get(k, '')}{mesaj.ETIKET.get(k, k)}: {sayim.get(k, 0)}"
                           for k in ["A", "B", "C", "INCELE", "D"])
    saglik = "\n".join(
        f"{'✅' if s['ardisik_hata'] == 0 else '⚠️'} {mesaj.kaynak_adi(s["kaynak"])}"
        f" — son başarılı: {(s['son_basari'] or '-')[:16].replace('T', ' ')}"
        for s in vt.saglik_listesi(db)
    )
    return (f"📊 <b>Haftalık özet</b>\nSon 7 günde {toplam} yeni ilan tarandı.\n{kademeler}\n\n<b>Kaynaklar</b>\n{saglik}\n\n"
            "Hatırlatma: ilan.gov.tr, Hacı Bayram Veli Üniversitesi ve Danıştay henüz otomatik "
            "taranmıyor, haftada bir elle bak.")


def kaynak_listesi(kaynak_ayar: dict):
    """(ad, modül, ayar) üçlüleri: önce sabit kaynaklar, sonra kaynaklar.yaml'daki kurum sayfaları."""
    for ad, modul in KAYNAKLAR.items():
        ayar = kaynak_ayar.get(ad) or {}
        if ayar.get("aktif", False):
            yield ad, modul, ayar
    for kurum in kaynak_ayar.get("kurumlar") or []:
        if kurum.get("aktif", True):
            yield f"kurum:{kurum['ad']}", genel, kurum


def calistir(deneme: bool, ozet_zorla: bool, yoklama_zorla: bool = False):
    load_dotenv(KOK / ".env")
    profil, kaynak_ayar = profil_oku(), yaml_oku("kaynaklar.yaml")
    gonder = Gonderici(deneme)
    if not deneme and not telegram.ayarli_mi():
        log.error(".env içinde Telegram ayarı yok; önce --deneme ile çalıştır ya da .env'i doldur.")
        return 1

    db = vt.baglan()
    ilk_calisma = vt.bos_mu(db)
    bildirilecek: list[tuple[Ilan, Degerlendirme]] = []
    okunan, hatali, yeni_ilan = 0, [], 0  # Tarama yoklaması mesajı için sayaçlar.

    for ad, modul, ayar in kaynak_listesi(kaynak_ayar):
        # Sisteme yeni eklenen bir kaynağın sayfasında aylardır duran duyurular var; ilk taramada bunları
        # "yeni ilan" diye bildirmek mesaj yağmuru olur. O yüzden kaynağın ilk taraması sessiz: sadece
        # son başvuru tarihi belli ve henüz geçmemiş A/B ilanları bildiriliyor, gerisi "görüldü" olarak kaydediliyor.
        # "Başlatıldı" işareti, o gün hiç ilan bulunmayan kurum sayfasının ilk gerçek ilanını da susturmasın diye var.
        baslatildi = vt.ayar_oku(db, f"baslatildi:{ad}") or not vt.kaynak_bos_mu(db, ad)
        kaynak_yeni = not ilk_calisma and not baslatildi
        ilanlar, basarili = kaynak_tara(ad, modul, ayar, db, gonder)
        if basarili:
            vt.ayar_yaz(db, f"baslatildi:{ad}", vt.simdi())
            okunan += 1
        else:
            hatali.append(mesaj.kaynak_adi(ad))
        for ilan in ilanlar:
            if vt.gorulmus_mu(db, ilan):
                continue
            yeni_ilan += 1
            d = ilan_isle(ilan, modul, profil)
            bildir = False
            if d.kademe == "ALARM":
                # İlk çalıştırmada eski ÖSYM duyuruları alarm sayılmasın; sadece bundan sonra çıkanlar önemli.
                if not ilk_calisma and not kaynak_yeni:
                    gonder(mesaj.osym_alarmi(ilan, profil))
                    bildir = True
            elif kaynak_yeni and not (d.kademe in ("A", "B") and ilan.son_basvuru):
                pass
            elif d.kademe != "D" and not suresi_gecmis(ilan) and not ayni_ilan_bildirildi_mi(db, ilan):
                bildirilecek.append((ilan, d))
                bildir = True
            vt.ilan_kaydet(db, ilan, d, bildirildi=bildir)
            log.info("[%s] %s — %s", d.kademe, ilan.baslik[:90], "; ".join(d.gerekceler)[:160])

    if ilk_calisma and bildirilecek:
        # İlk gün her ilanı ayrı mesajla göndermek yerine, şu an yayında olan uygun ilanları tek özette topluyoruz.
        gonder(mesaj.gunluk_ozet(bildirilecek, "Başlangıç taraması — şu an yayında olan uygun ilanlar"))
    elif bildirilecek:
        # A ve B hemen ayrı mesaj olarak gidiyor ki bildirimde gözden kaçmasın; C ve İncele tek özette toplanıyor.
        for ilan, d in bildirilecek:
            if d.kademe in ("A", "B"):
                gonder(mesaj.ilan_blogu(ilan, d))
        digerleri = [(i, d) for i, d in bildirilecek if d.kademe in ("C", "INCELE")]
        if digerleri:
            gonder(mesaj.gunluk_ozet(digerleri, "Gözden geçirilecek ilanlar"))

    if haftalik_ozet_gerekli_mi(db, ozet_zorla):
        gonder(haftalik_ozet(db))
        simdi = datetime.now()
        vt.ayar_yaz(db, "son_haftalik", f"{simdi.isocalendar().year}-{simdi.isocalendar().week}")

    # Tarama yoklaması: sistem yalnızca söyleyecek bir şey olunca yazdığı için sessiz bir taramada "çalıştı mı?"
    # sorusu cevapsız kalıyordu. Her tarama hiç mesaj üretmediyse "çalıştım, uygun ilan yok" diye haber veriyor;
    # böylece 09:00 ve 18:00 taramalarının ikisi de görünür oluyor. İlan ya da uyarı mesajı gittiyse ayrıca
    # yoklama atmıyoruz, sistemin çalıştığı o mesajdan zaten belli.
    if yoklama_zorla or gonder.sayi == 0:
        gonder(mesaj.yoklama(okunan, okunan + len(hatali), yeni_ilan, hatali))

    if deneme:
        db.rollback()  # Deneme modunda hiçbir ilan "görüldü" sayılmasın; gerçek ilk çalıştırma her şeyi baştan görsün.
        log.info("Deneme bitti, veritabanına yazılmadı. Bildirilecek ilan sayısı: %d", len(bildirilecek))
    else:
        # Bekçi (takip/bekci.py) taramanın kaçıp kaçmadığına bu zamana bakıyor. Bildirimler gidemeyip
        # tarama çökerse buraya hiç gelinmiyor; bekçi de o taramayı "yapılmamış" sayıp tekrarlıyor.
        vt.ayar_yaz(db, "son_tarama", vt.simdi())
        db.commit()
    db.close()
    return 0


def kilit_al():
    """Aynı anda tek tarama çalışsın diye dosya kilidi. Açılışta hem asıl görev hem bekçi taramayı başlatabiliyor;
    ikisi birden çalışırsa aynı ilanlar iki kez bildirilir. Kilit süreç bitince Windows tarafından kendiliğinden bırakılıyor."""
    import msvcrt
    yol = KOK / "data" / "tarama.kilit"
    yol.parent.mkdir(exist_ok=True)
    f = open(yol, "a+")
    try:
        f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        f.close()
        return None
    return f


def main():
    p = argparse.ArgumentParser(prog="takip", description="KPSS ilan takip")
    p.add_argument("--deneme", action="store_true", help="göndermeden ve kaydetmeden çalıştır")
    p.add_argument("--test-bildirim", action="store_true", help="Telegram'a test mesajı gönder")
    p.add_argument("--ozet", action="store_true", help="haftalık özeti hemen gönder")
    p.add_argument("--yoklama", action="store_true", help="günlük yoklama mesajını hemen gönder (test için)")
    a = p.parse_args()
    gunluk_kur()
    if a.test_bildirim:
        load_dotenv(KOK / ".env")
        telegram.gonder("✅ KPSS ilan takip: Telegram bağlantısı çalışıyor.")
        print("Test mesajı gönderildi.")
        return 0
    kilit = None if a.deneme else kilit_al()  # Değişkende tutuyoruz; dosya kapanırsa kilit de bırakılır.
    if not a.deneme and kilit is None:
        log.info("Başka bir tarama zaten sürüyor; bu çalıştırma atlandı.")
        return 0
    try:
        return calistir(deneme=a.deneme, ozet_zorla=a.ozet, yoklama_zorla=a.yoklama)
    except Exception as e:
        # Kaynak hataları zaten sağlık uyarısıyla bildiriliyor; buraya düşen şey kodun kendisindeki beklenmedik bir hata.
        # Görev Zamanlayıcı arka planda çalıştığı için bunu ancak Telegram'dan görebiliriz.
        log.exception("takip çalışırken beklenmedik hata")
        if not a.deneme:
            try:
                load_dotenv(KOK / ".env")
                telegram.gonder(f"❌ <b>KPSS ilan takip hata verdi</b>\n<code>{escape(type(e).__name__)}: "
                                f"{escape(str(e)[:300])}</code>\nAyrıntı: logs/takip.log")
            except Exception:
                log.exception("hata bildirimi de gönderilemedi")
        return 1


if __name__ == "__main__":
    sys.exit(main())
