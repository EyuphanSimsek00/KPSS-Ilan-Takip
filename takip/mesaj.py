"""Telegram mesaj şablonları. Mesajı tek bakışta karar verilebilecek kadar kısa tutmaya çalışıyoruz."""

from datetime import date, datetime
from html import escape

from .model import Degerlendirme, Ilan

SIMGE = {"A": "🟢", "B": "🔵", "C": "🟠", "INCELE": "⚪", "D": "⚫"}
ETIKET = {"A": "A", "B": "B", "C": "C", "INCELE": "İncele", "D": "D"}

KAYNAK_ADI = {
    "memurlar": "ilan.memurlar.net",
    "resmigazete": "Resmî Gazete",
    "yerelyonetim": "Yerel Yönetimler",
    "osym": "ÖSYM",
    "kariyerkapisi": "Kariyer Kapısı",
}


def kaynak_adi(kaynak: str) -> str:
    # Kurum kaynakları veritabanında "kurum:Hacettepe Üniversitesi" diye tutuluyor; mesajda sadece kurum adı görünsün.
    return KAYNAK_ADI.get(kaynak, kaynak.split(":", 1)[-1])


def _kalan_gun(son_basvuru: str) -> str:
    try:
        g, a, y = map(int, son_basvuru.split("."))
        kalan = (date(y, a, g) - date.today()).days
    except ValueError:
        return ""
    if kalan < 0:
        return " (süresi geçmiş)"
    return " (bugün son gün!)" if kalan == 0 else f" ({kalan} gün)"


def ilan_blogu(ilan: Ilan, d: Degerlendirme) -> str:
    satirlar = [f"{SIMGE[d.kademe]} <b>{ETIKET[d.kademe]}</b> — {escape(ilan.baslik[:160])}"]
    if ilan.kurum and ilan.kurum.lower() not in ilan.baslik.lower():
        satirlar.append(escape(ilan.kurum))
    olumlu = [g for g in d.gerekceler if g.startswith("✅")]
    diger = [g for g in d.gerekceler if not g.startswith("✅")]
    if olumlu:
        satirlar.append(" · ".join(escape(g) for g in olumlu))
    for g in diger:
        satirlar.append("ℹ️ " + escape(g))
    for u in d.uyarilar:
        satirlar.append("⚠️ " + escape(u))
    if ilan.son_basvuru:
        satirlar.append(f"📅 Son başvuru: {ilan.son_basvuru}{_kalan_gun(ilan.son_basvuru)}")
    satirlar.append(f'🔗 <a href="{escape(ilan.url)}">İlanı aç</a> · {escape(kaynak_adi(ilan.kaynak))}')
    return "\n".join(satirlar)


def gunluk_ozet(kayitlar: list[tuple[Ilan, Degerlendirme]], baslik: str) -> str:
    sirali = sorted(kayitlar, key=lambda x: "A B C INCELE".split().index(x[1].kademe))
    bloklar = [f"<b>{escape(baslik)}</b> · {datetime.now():%d.%m.%Y %H:%M}"]
    bloklar += [ilan_blogu(i, d) for i, d in sirali]
    return "\n\n".join(bloklar)


def osym_alarmi(ilan: Ilan, profil: dict) -> str:
    # Kodlar profilden geliyor; kılavuzda filtrelenecek kodlar herkesin kendi bölümüne göre değişiyor.
    # YAML tırnaksız yazılan kodları sayı olarak okuyor; kademe kuralları bunu sorunsuz karşılıyor, burada da çökmesin
    kodlar = " + ".join(str(k) for k in profil["uygun_kodlar"])
    return (
        f"🚨 <b>ÖSYM duyurusu</b>\n{escape(ilan.baslik)}\n🔗 <a href=\"{escape(ilan.url)}\">Duyuruyu aç</a>\n\n"
        "Kılavuz çıktıysa izlenecek adımlar:\n"
        "1. Genel Bilgiler: puan yılı, tercih hakkı\n"
        "2. Nitelik kodları: kodların kapsamı değişmiş mi?\n"
        f"3. Tablo-2'yi {escape(kodlar)} ile filtrele\n"
        "4. Her kadro için Özel Koşullar (askerlik, yaş...)\n"
        "5. Geçmiş tabanlarla karşılaştır\n"
        "6. A/B/C/D'ye ayır, D'yi yazma\n"
        "7. Tercihi gönder, ücreti süresinde yatır"
    )


def saglik_uyarisi(kaynak: str, ardisik: int, hata: str) -> str:
    ad = kaynak_adi(kaynak)
    return (f"⚠️ <b>{escape(ad)} okunamıyor</b>\n{ardisik} çalıştırmadır üst üste başarısız.\n"
            f"Son hata: <code>{escape(hata or 'liste boş geldi')}</code>\n"
            "Site tasarımı değişmiş ya da site erişilemez olabilir; bu arada o kaynağa elle bak.")


def saglik_duzeldi(kaynak: str) -> str:
    return f"✅ {escape(kaynak_adi(kaynak))} yeniden okunabiliyor."


def yoklama(okunan: int, toplam: int, yeni: int, hatali: list[str]) -> str:
    """Uygun ilan çıkmayan taramalarda sistemin çalıştığını gösteren kısa mesaj (her taramadan sonra)."""
    durum = "✅" if not hatali else "⚠️"
    satirlar = [f"{durum} <b>Tarama yoklaması</b> · {datetime.now():%d.%m.%Y %H:%M}",
                f"{okunan}/{toplam} kaynak okundu · {yeni} yeni ilan tarandı · uygun ilan yok"]
    if hatali:
        satirlar.append("Okunamayan: " + escape(", ".join(hatali)))
    return "\n".join(satirlar)
