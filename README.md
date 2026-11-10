# KPSS İlan Takip

KPSS ön lisans puanıyla (KPSSP93) başvurulabilecek kamu ilanlarını her gün otomatik tarayan ve
yalnızca işe yarayanları Telegram'a bildiren küçük bir sistem.

## Neden yaptım

KPSS ile başvurulabilecek kadrolarda çoğu zaman engel puan değil, bölüm şartıdır: ilanın nitelik kodu
ya da bölüm adı tutmuyorsa puan ne olursa olsun başvurulamaz. Bu yüzden
asıl fırsat çoğu zaman merkezi yerleştirmeden çok, kurumların kendi açtığı 4/B sözleşmeli
ilanlarda. Özellikle üniversite ve merkezi kurumların "programcı" ilanları bu fırsatlar arasında; bunlar çoğu zaman
KPSS sırası yerine sözlü veya yazılı sınavla alım yapıyor.

Bu ilanlar dağınık yerlerde yayımlanıyor (Resmî Gazete, memurlar.net, Yerel Yönetimler, kurum siteleri), başvuru
süreleri de genelde 10–15 gün. Bunları her gün elle taramak hem zor hem de gözden kaçmaya açık. KPSS puanı sınırlı
bir süre geçerli; yanlış bir kadroya yerleşmek puanı yaktığı için doğru ilanı zamanında görmek, her ilana başvurmaktan
daha önemli.

Amaç şu: Ankara ve Kırıkkale'deki bilişim kadrolarını hiç kaçırmamak, alakasız ilanlarla da hiç uğraşmamak.

## Nasıl çalışıyor

Her gün 09:00 ve 18:00'de Windows Görev Zamanlayıcı bilgisayarı gerekirse uykudan uyandırıp taramayı başlatıyor.

1. **Topla:** memurlar.net (4/B, KPSS-B, genel ilanlar), Resmî Gazete Çeşitli İlânlar, Yerel Yönetimler duyuruları,
   ÖSYM duyuruları, Kariyer Kapısı aktif ilanları ve 22 kurumun kendi duyuru sayfası (Ankara üniversiteleri, Yargıtay, Adalet Bakanlığı, KVKK, Kırıkkale Üniversitesi…).
2. **Ele:** Başlıkta işçi, güvenlik, zabıta, hemşire, uzman yardımcısı gibi alanımla ilgisiz unvanlar geçen ilanlar hemen eleniyor.
3. **Oku:** Kalan ilanların tam metni (gerekirse PDF'i) indiriliyor. Metinde ön lisans, nitelik kodu, bölüm adı, KPSSP93, askerlik, yaş, yabancı dil gibi şartlar aranıyor.
4. **Kademelendir:**

| Kademe | Anlamı | Bildirim |
|---|---|---|
| 🟢 A | Ankara/Kırıkkale + bilişim unvanı | Hemen, ayrı mesaj |
| 🔵 B | Ankara/Kırıkkale + büro unvanı | Hemen, ayrı mesaj |
| 🟠 C | Başka il + bilişim unvanı | Günlük özet |
| ⚪ İncele | Hedef ilde ama şartlar metinden doğrulanamadı | Günlük özet |
| ⚫ D | Uygun değil | Bildirilmez |

Emin olunamayan ilan atılmıyor, "İncele" olarak geliyor. Bir A ilanını kaçırmak, birkaç gereksiz mesajdan çok daha pahalı.

Ayrıca:
- ÖSYM'de KPSS tercih kılavuzu ya da yerleştirme duyurusu çıkarsa 🚨 alarm gelir.
- Bir kaynak iki çalıştırma üst üste okunamazsa uyarı gelir. Site tasarımı değişirse sistem sessizce körleşmez.
- Her pazar akşamı haftalık özet gelir.

Sisteme yeni eklenen bir kaynağın ilk taraması sessiz yapılıyor: sayfada aylardır duran eski duyurular bildirim yağmuruna
dönmesin diye sadece son başvurusu geçmemiş A/B ilanları bildiriliyor. Yeni kurum eklemek için `config/kaynaklar.yaml`
dosyasındaki `kurumlar` listesine bir satır eklemek yeterli.

Kriterlerin hepsi (`config/profil.yaml`) koddan ayrı tutuluyor. Bir unvanı, kurumu ya da eleme kelimesini eklemek için koda dokunmak gerekmiyor.

## Kurulum

```powershell
cd C:\dev\kpss-ilan-takip
py -3.14 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env      # Telegram token ve sohbet kimliğini doldur
.venv\Scripts\python.exe -X utf8 -m takip --test-bildirim
powershell -ExecutionPolicy Bypass -File .\gorev_kur.ps1
```

Uykudan uyandırma için güç ayarlarında "Uyandırma zamanlayıcılarına izin ver" seçeneği (şarjdayken) **Etkinleştir** olmalı.

## Kullanım

```powershell
.venv\Scripts\python.exe -X utf8 -m takip              # normal tarama
.venv\Scripts\python.exe -X utf8 -m takip --deneme     # göndermeden ve kaydetmeden dene, mesajları ekrana bas
.venv\Scripts\python.exe -X utf8 -m takip --ozet       # haftalık özeti hemen gönder
.venv\Scripts\python.exe -m pytest                     # kademe kurallarının testleri
```

Günlük kayıtlar `logs/takip.log` dosyasında, görülen ilanlar `data/takip.db` (SQLite) dosyasında tutuluyor.

## Proje yapısı

```
config/profil.yaml      kriterler: kodlar, iller, unvanlar, eleme kelimeleri, kurum→il eşlemesi
config/kaynaklar.yaml   hangi kaynakların taranacağı
takip/kaynaklar/        her site için toplayıcı (memurlar, resmigazete, yerelyonetim, kariyerkapisi, osym) + kurum sayfaları için genel.py
takip/kademe.py         A/B/C/İncele/D kararı
takip/db.py             SQLite erişimi (ileride Supabase'e geçilirse değişecek tek dosya)
takip/telegram.py       bildirim
takip/mesaj.py          mesaj şablonları
takip/__main__.py       ana akış
tests/                  rapordaki gerçek örneklerle kural testleri
gorev_kur.ps1           Görev Zamanlayıcı kaydı
```

## Henüz yapılmayanlar

- **ilan.gov.tr:** Doğrudan isteklere 403 veriyor (bot koruması). Playwright ile eklenebilir; o zamana kadar haftada bir elle bakılmalı.
- **Kariyer Kapısı için DNS notu:** Modemin DNS'i (Superonline) `kariyerkapisi.gov.tr` adresini çözemiyor. Wi-Fi DNS'i 8.8.8.8 yapıldı.
- **Eklenemeyen kurumlar:** Hacı Bayram Veli Üniversitesi ve Danıştay (JavaScript), Sayıştay (bot koruması), KİK (sertifika),
  Kırıkkale İl Özel İdaresi (site erişilemiyor). Gerekçeleri `config/kaynaklar.yaml` dosyasının sonunda.
- **KPSS-2026/2 Tablo-2 ayrıştırma:** Kılavuz Aralık'ta çıkınca 3249/3001 kadrolarını geçmiş taban puanlarla eşleştirme.
