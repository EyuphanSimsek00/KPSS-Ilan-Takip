"""Bir ilanı rapordaki A/B/C/D kademelerine ayıran kurallar (rapor bölüm 3.3 ve 5).

Temel ilke: emin olamadığımız ilanı atmıyoruz. Hedef ilde olup bölüm şartını metinden doğrulayamadığımız
ilanlar "INCELE" olarak geliyor; yanlışlıkla bir A ilanını kaçırmak, birkaç gereksiz mesajdan çok daha pahalı.
"""

import re

from .metin import iceriyor_mu, tr_kucuk
from .model import Degerlendirme, Ilan

# İl adları; "diğer il" tespiti için gerekli. Ankara ve Kırıkkale profil dosyasından geliyor ama listede de durmaları zararsız.
ILLER = [
    "adana", "adıyaman", "afyonkarahisar", "ağrı", "aksaray", "amasya", "ankara", "antalya", "ardahan", "artvin",
    "aydın", "balıkesir", "bartın", "batman", "bayburt", "bilecik", "bingöl", "bitlis", "bolu", "burdur", "bursa",
    "çanakkale", "çankırı", "çorum", "denizli", "diyarbakır", "düzce", "edirne", "elazığ", "erzincan", "erzurum",
    "eskişehir", "gaziantep", "giresun", "gümüşhane", "hakkari", "hatay", "ığdır", "ısparta", "isparta", "istanbul",
    "izmir", "kahramanmaraş", "karabük", "karaman", "kars", "kastamonu", "kayseri", "kilis", "kırıkkale",
    "kırklareli", "kırşehir", "kocaeli", "konya", "kütahya", "malatya", "manisa", "mardin", "mersin", "muğla",
    "muş", "nevşehir", "niğde", "ordu", "osmaniye", "rize", "sakarya", "samsun", "şanlıurfa", "siirt", "sinop",
    "sivas", "şırnak", "tekirdağ", "tokat", "trabzon", "tunceli", "uşak", "van", "yalova", "yozgat", "zonguldak",
]

# Merkezi kurumların ilanlarında çoğu zaman il adı hiç geçmiyor ama kadro merkezde, yani Ankara'da oluyor.
# Kurum listesinde olmayan bir "Bakanlığı/Başkanlığı" ilanını da bu yüzden muhtemel Ankara sayıyoruz.
# İncele kademesi "emin olamadık" demek; ama hiç ilan olmayan duyurular (nakil, tören...) bu kapıdan girmesin diye
# başlığın bir alım ilanına benzemesini şart koşuyoruz.
# Tek başına "ilan" yetmiyor: "taşınmaz kiraya verilme ilanı", "genel kurul ilanı" da ilan.
_ILAN_GIBI = re.compile(r"alım|alımı|alacak|istihdam|atanmak üzere")

_MERKEZI_KURUM = re.compile(r"bakanlığı|başkanlığı|genel müdürlüğü|kurumu|kurulu|sayıştay|yargıtay|danıştay")


# YAML anahtarları ASCII; mesajda Türkçe görünsünler diye.
UYARI_ADI = {"askerlik": "Askerlik", "yas_siniri": "Yaş sınırı", "yabanci_dil": "Yabancı dil",
             "tecrube": "Tecrübe", "sertifika": "Sertifika"}


def _herhangi(metin: str, ifadeler) -> list[str]:
    return [i for i in ifadeler if iceriyor_mu(metin, i)]


def il_tespit(ilan: Ilan, profil: dict) -> tuple[str, str]:
    """(il, nasıl bulunduğu) döner. İl bulunamazsa ("", "")."""
    # Kurum tespitini başlık + kurum + metnin başıyla sınırlıyoruz; metnin tamamına bakarsak
    # "başvurular Ankara'daki adrese yapılır" gibi cümleler yüzünden yanlış il çıkıyor.
    bas = tr_kucuk(" ".join([ilan.baslik, ilan.kurum, ilan.metin[:400]]))
    for il, kurumlar in profil["kurum_il"].items():
        for k in kurumlar:
            if iceriyor_mu(bas, k):
                return il, f"kurum: {k}"

    # Önce başlık ve kurum adında il arıyoruz; belediye ilanlarında il adı burada geçiyor ("Ankara İli Etimesgut Belediyesi").
    kisa = tr_kucuk(ilan.baslik + " " + ilan.kurum)
    for il in ILLER:
        if iceriyor_mu(kisa, il):
            return il, "başlık"

    # Metinde tek bir il geçiyorsa o ildir; birden fazla geçiyorsa kadrolar birden çok ile dağılmış olabilir,
    # hedef il varsa onu öne alıyoruz ki Ankara kadrosu gözden kaçmasın.
    metin = tr_kucuk(ilan.metin)
    bulunan = [il for il in ILLER if iceriyor_mu(metin, il)]
    for hedef in profil["hedef_iller"]:
        if hedef in bulunan:
            return hedef, "metin"
    if bulunan:
        return bulunan[0], "metin"

    # Sadece başlık ve kurum adına bakıyoruz: metindeki "Başkanlığı" gibi kelimeler (ör. "Rektörlük ... Daire Başkanlığı")
    # taşradaki üniversiteleri de Ankara gösteriyordu. Üniversiteler merkezi kurum sayılmıyor, kendi illerindeler.
    if _MERKEZI_KURUM.search(kisa) and "üniversite" not in kisa:
        return "ankara", "merkezi kurum (muhtemel)"
    return "", ""


def degerlendir(ilan: Ilan, profil: dict) -> Degerlendirme:
    baslik = tr_kucuk(ilan.baslik)
    metin = tr_kucuk(ilan.metin)
    tum = baslik + " " + metin
    metin_var = len(metin) > 300  # Kısa metin genelde sadece özet; şart tespiti için yetersiz.

    elenen = _herhangi(baslik, profil["eleme_basliklari"])
    # Çok unvanlı ilanlarda ("Zabıt Kâtibi, Mübaşir, Koruma ve Güvenlik Görevlisi...") başlıkta uygun bir unvan da
    # geçiyorsa ilanı elemiyoruz; içindeki uygun kadro kaçmasın.
    # Genel kalıplar ("re:memur...", "tekniker") bu hakkı vermiyor; yoksa "hat bakım onarım memuru" da kurtulurdu.
    belirgin = profil["bilisim_unvanlari"] + [u for u in profil["buro_unvanlari"] if not u.startswith("re:") and u != "tekniker"]
    if elenen and _herhangi(baslik, belirgin):
        elenen = []
    if elenen:
        return Degerlendirme("D", [f"başlıkta '{elenen[0]}' geçiyor"])

    il, il_kaynagi = il_tespit(ilan, profil)
    hedef_ilde = il in profil["hedef_iller"]

    ilan_gibi = bool(_ILAN_GIBI.search(baslik))
    bilisim = _herhangi(tum, profil["bilisim_unvanlari"])
    buro = _herhangi(tum, profil["buro_unvanlari"])

    gerekce, uyari = [], []
    if il:
        # str.title() "izmir"i "Izmir" yapıyor; Türkçe büyük harf için ilk harfi elle çeviriyoruz.
        gorunen = ("İ" if il[0] == "i" else il[0].upper()) + il[1:]
        gerekce.append(f"İl: {gorunen} ({il_kaynagi})")

    if not metin_var:
        # Metni okuyamadıysak sadece başlığa güvenebiliriz; hedef ildeki makul ilanları elle bakılsın diye gönderiyoruz.
        if hedef_ilde and ilan_gibi:
            return Degerlendirme("INCELE", gerekce + ["ilan metni okunamadı, şartlar doğrulanmadı"], [], il)
        return Degerlendirme("D", gerekce + ["metin yok, başlık ilgisiz ya da hedef il dışı"], [], il)

    if not _herhangi(metin, profil["onlisans_ifadeleri"]):
        # Metinde başka bir öğrenim düzeyi yazıyorsa ön lisans kadrosu gerçekten yok demektir.
        # Hiçbir düzey geçmiyorsa kadro tablosu resim ya da ek dosyadadır; bu "yok" değil "bilinmiyor" demek.
        if re.search(r"(?<!\w)(lisans|ortaöğretim|lise|yüksek ?okul)", metin):
            return Degerlendirme("D", gerekce + ["ön lisans kadrosu yok"], [], il)
        if hedef_ilde and ilan_gibi and (bilisim or buro):
            return Degerlendirme("INCELE", gerekce + ["öğrenim düzeyi metinde yok (kadro tablosu ekte olabilir)"], [], il)
        return Degerlendirme("D", gerekce + ["öğrenim düzeyi belirsiz, hedef il dışı"], [], il)
    gerekce.append("✅ Ön lisans")

    kodlar_uygun = [k for k in profil["uygun_kodlar"] if re.search(rf"(?<!\d){k}(?!\d)", metin)]
    kodlar_kapali = [k for k in profil["kapali_kodlar"] if re.search(rf"(?<!\d){k}(?!\d)", metin)]
    bolum = _herhangi(metin, profil["uygun_bolum_ifadeleri"])

    if kodlar_uygun:
        gerekce.append("✅ Nitelik kodu " + "/".join(kodlar_uygun))
    if bolum:
        gerekce.append(f"✅ \"{bolum[0]}\"")
    bolum_uygun = bool(kodlar_uygun or bolum)

    if kodlar_kapali and not bolum_uygun:
        return Degerlendirme("D", gerekce + [f"yalnızca kapalı kod(lar): {'/'.join(kodlar_kapali)}"], [], il)

    if _herhangi(metin, profil["puan_turu_ifadeleri"]):
        gerekce.append("✅ KPSSP93")
    else:
        uyari.append("KPSSP93 metinde geçmiyor, puan türünü kontrol et")

    for ad, ifadeler in profil["uyarilar"].items():
        bulunan = _herhangi(metin, ifadeler)
        if not bulunan:
            continue
        if ad == "sinav":
            uyari.append(f"{bulunan[0].capitalize()} var (lehine)")
        else:
            uyari.append(f"{UYARI_ADI.get(ad, ad)}: \"{bulunan[0]}\" geçiyor")

    if not bolum_uygun:
        # Ön lisans var ama bölüm şartımız metinden çıkmadı; başka bölüme açık bir kadro olabilir.
        if hedef_ilde and ilan_gibi and (bilisim or buro):
            return Degerlendirme("INCELE", gerekce + ["bölüm şartı doğrulanamadı"], uyari, il)
        return Degerlendirme("D", gerekce + ["bölüm şartı tutmuyor"], uyari, il)

    if hedef_ilde and bilisim:
        return Degerlendirme("A", gerekce, uyari, il)
    if hedef_ilde and buro:
        return Degerlendirme("B", gerekce, uyari, il)
    if hedef_ilde and ilan_gibi:
        # Bölüm uygun ama unvanı tanıyamadık (ör. "sözleşmeli personel" diye genel yazılmış); elle bakılsın.
        return Degerlendirme("INCELE", gerekce + ["unvan tanınamadı"], uyari, il)
    if bilisim:
        return Degerlendirme("C", gerekce, uyari, il)
    return Degerlendirme("D", gerekce + ["hedef il dışı ve bilişim unvanı değil"], uyari, il)
