# KPSS İlan Takip

[![Testler](https://github.com/EyuphanSimsek00/KPSS-Ilan-Takip/actions/workflows/ci.yml/badge.svg)](https://github.com/EyuphanSimsek00/KPSS-Ilan-Takip/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.14-3776AB)
![Platform](https://img.shields.io/badge/platform-Windows-0078D6)
![Lisans](https://img.shields.io/badge/lisans-MIT-blue)

Kamu kurumlarının personel ilanlarını her gün otomatik tarayan, her ilanı senin bölümüne, nitelik koduna ve hedef illerine göre değerlendiren ve yalnızca başvurabileceğin ilanları Telegram'a gönderen bir sistem. Bilgisayarda çalışır. Sunucuya ya da hesaba ihtiyaç duymaz.

> **In English:** KPSS İlan Takip is a personal job-alert bot for Turkish public sector postings. Twice a day it collects announcements from about 30 sources (Resmî Gazete, Kariyer Kapısı, memurlar.net, ÖSYM, municipal and institutional pages), reads the full text or PDF of each candidate posting, checks it against the user's own profile (degree level, ÖSYM qualification codes, target cities, job titles, exclusion words) and sorts it into tiers. Only relevant postings are sent to Telegram; anything that cannot be verified is flagged for manual review instead of being dropped. All criteria live in a YAML profile, so it works for any graduate without touching the code. Python, SQLite, Windows Task Scheduler, a small local web panel, tests run on every push.

<p align="center">
  <img src="docs/ekranlar/panel.png" width="720" alt="Yerel durum paneli">
</p>

## Neden

KPSS puanıyla başvurulabilecek kadrolar yalnızca merkezi yerleştirmede çıkmıyor. Üniversiteler ve kurumlar yıl boyunca kendi 4/B sözleşmeli ilanlarını açıyor. Bu ilanlar dağınık yerlerde yayımlanıyor (Resmî Gazete, Kariyer Kapısı, kurum siteleri) ve başvuru süreleri genelde 10-15 gün. Her gün elle taramak hem yorucu hem de gözden kaçırmaya açık.

Asıl engel çoğu zaman puan değil, bölüm şartıdır: ilanın nitelik kodu ya da bölüm adı tutmuyorsa puan ne olursa olsun başvurulamaz. Bu sistem her ilanın metnini okuyup bu şartı kontrol ediyor, uygun olanları öne çıkarıyor ve alakasız ilanları ayıklıyor.

## Özellikler

- **Geniş kaynak listesi:** memurlar.net (4/B, KPSS-B, genel ilanlar), Resmî Gazete İlân Bölümü, Yerel Yönetimler duyuruları, ÖSYM duyuruları, Kariyer Kapısı aktif ilanları ve 20'den fazla kurumun kendi duyuru sayfası. Yeni kurum eklemek için `config/kaynaklar.yaml` dosyasına bir satır eklemek yeterli.
- **Tam metin okuma:** Başlıktan elenmeyen ilanların sayfası ya da PDF'i indiriliyor. Metinde öğrenim düzeyi, nitelik kodu, bölüm adı, puan türü, askerlik, yaş, yabancı dil, tecrübe ve sınav şartları aranıyor.
- **Kademeli bildirim:** Hedef ildeki uygun ilanlar hemen ve ayrı mesaj olarak gidiyor. Diğerleri günlük özette toplanıyor.
- **Emin olunamayan ilan atılmıyor:** Hedef ilde olup şartları metinden doğrulanamayan ilanlar "İncele" olarak geliyor. Uygun bir ilanı kaçırmak, birkaç gereksiz mesajdan çok daha pahalı.
- **Kendini denetleyen yapı:** Bir kaynak iki çalıştırma üst üste okunamazsa uyarı geliyor, yani site tasarımı değişince sistem sessizce körleşmiyor. Her taramadan sonra "çalıştım" yoklaması, her pazar haftalık özet gidiyor. Bilgisayar kapalı kaldığı için kaçan bir taramayı ayrı bir bekçi görevi yakalayıp yeniden başlatıyor.
- **ÖSYM alarmı:** KPSS tercih kılavuzu ya da yerleştirme duyurusu çıkarsa 🚨 alarm ve kılavuzda izlenecek adımlar geliyor.
- **Sessiz ilk tarama:** Sisteme yeni eklenen bir kaynağın sayfasında aylardır duran duyurular bildirim yağmuruna dönmüyor. İlk taramada yalnızca süresi geçmemiş uygun ilanlar bildiriliyor.
- **Yerel panel:** Son tarama zamanı, kaynakların sağlık durumu, kademelere göre ilanlar ve günlük kayıtları tarayıcıda görülebiliyor. Panel yalnızca `127.0.0.1`'e bağlanıyor.

### Kademeler

| Kademe | Anlamı | Bildirim |
|---|---|---|
| 🟢 A | Hedef il + bölümle örtüşen unvan | Hemen, ayrı mesaj |
| 🔵 B | Hedef il + kabul edilen büro unvanı | Hemen, ayrı mesaj |
| 🟠 C | Başka il + bölümle örtüşen unvan | Günlük özet |
| ⚪ İncele | Hedef ilde ama şartlar metinden doğrulanamadı | Günlük özet |
| ⚫ D | Uygun değil | Bildirilmez |

<p align="center">
  <img src="docs/ekranlar/panel-a-kademesi.png" width="720" alt="Panelde A kademesindeki ilanlar">
</p>

Örnek bir A mesajı:

```
🟢 A — Örnek Üniversitesi 3 programcı alacak
✅ Ön lisans · ✅ Nitelik kodu 3249 · ✅ "bilgisayar programcılığı" · ✅ KPSSP93
ℹ️ İl: Ankara (metin)
⚠️ Askerlik: "askerliğini yapmış" geçiyor
⚠️ Sözlü sınav var (lehine)
📅 Son başvuru: 30.12.2026 (14 gün)
🔗 İlanı aç · Kariyer Kapısı
```

## Kendi profilini kur

Değerlendirme kurallarının hepsi `config/profil.yaml` dosyasından okunuyor; koda dokunmak gerekmiyor. Depoda yalnızca örneği var (`config/profil.ornek.yaml`: Bilgisayar Programcılığı ön lisans mezunu, hedef il Ankara ve Kırıkkale). Kendi profilin için:

```powershell
copy config\profil.ornek.yaml config\profil.yaml
```

Sonra şu alanları kendine göre düzenle:

| Alan | Ne işe yarıyor |
|---|---|
| `hedef_iller` | A/B kademesini belirleyen iller |
| `uygun_kodlar` | Başvurabildiğin ÖSYM nitelik kodları (ör. 3249 Bilgisayar Programcılığı, 3001 tüm ön lisans) |
| `kapali_kodlar` | Alanına yakın ama sana kapalı kodlar; bunlar varken uygun kod yoksa ilan elenir |
| `uygun_bolum_ifadeleri` | Nitelik kodu verilmeyen ilanlarda bölüm şartının yazıyla geçtiği ifadeler |
| `onlisans_ifadeleri`, `puan_turu_ifadeleri` | Öğrenim düzeyi ve puan türünün metindeki yazılışları |
| `bilisim_unvanlari` | Bölümünle örtüşen unvanlar (A ve C kademesi) |
| `buro_unvanlari` | Hedef ilde kalmak için kabul ettiğin diğer unvanlar (B kademesi) |
| `eleme_basliklari` | Başlıkta geçerse ilanı doğrudan eleyen kelimeler |
| `kurum_il` | İlan metninde il adı geçmeyen kurumların hangi ilde olduğu |
| `osym_alarm` | ÖSYM duyurularında alarm verecek ifadeler |

Kelimeler küçük harfle ve Türkçe karakterle yazılmalı. `re:` ile başlayan satırlar düzenli ifade olarak okunuyor. Taranacak kurum sayfaları `config/kaynaklar.yaml` dosyasında; örnek liste Ankara ve Kırıkkale kurumlarından oluşuyor.

## Teknik yapı

| Katman | Kullanılanlar |
|---|---|
| Toplama | `requests`, `beautifulsoup4` + `lxml`, PDF metni için `pdfplumber`, eksik SSL zincirli siteler için `truststore` |
| Değerlendirme | YAML profilinden okunan kurallar (`takip/kademe.py`), Türkçe küçük harf ve kelime sınırı eşleştirmesi |
| Veri | SQLite: görülen ilanlar, kaynak sağlığı, ayarlar |
| Bildirim | Telegram Bot API |
| Zamanlama | Windows Görev Zamanlayıcı (09:00 ve 18:00, uykudan uyandırır) + kaçan taramayı yakalayan bekçi görevi |
| Panel | Python'un yerleşik `http.server` modülü, düz HTML/CSS/JS |
| Test | pytest, her gönderimde GitHub Actions'ta çalışır |

```
config/
  profil.ornek.yaml     örnek profil: kodlar, iller, unvanlar, eleme kelimeleri, kurum→il eşlemesi
  kaynaklar.yaml        taranacak kaynaklar ve kurum sayfaları
takip/
  kaynaklar/            her site için bir toplayıcı + kurum sayfaları için genel toplayıcı
  kademe.py             A/B/C/İncele/D kararı
  metin.py              Türkçe metin eşleştirme, son başvuru tarihi bulma
  db.py                 SQLite erişimi
  mesaj.py, telegram.py mesaj şablonları ve gönderim
  bekci.py              kaçan taramayı yakalayan bekçi
  panel/                yerel durum paneli
  __main__.py           ana akış
tests/                  gerçek ilanlardan alınmış örneklerle kural testleri
gorev_kur.ps1           tarama görevini Görev Zamanlayıcı'ya kaydeder
bekci_kur.ps1           bekçi görevini kaydeder (yönetici yetkisi ister)
panel_kisayol.ps1       masaüstüne panel kısayolu koyar
```

Her kaynak aynı iki fonksiyonu sunuyor: `listele` yalnızca liste sayfasını okur, `detay` ilanın tam metnini doldurur. Yavaş olan detay okuması yalnızca yeni ve başlıktan elenmemiş ilanlar için yapılıyor. Aynı ilan birden fazla kaynakta çıkarsa tek bildirime indiriliyor.

## Kurulum

Gerekenler: Windows, Python 3.14, bir Telegram botu ([BotFather](https://t.me/BotFather) ile oluşturulur) ve botla yazışacağın sohbetin kimliği.

```powershell
git clone https://github.com/EyuphanSimsek00/KPSS-Ilan-Takip.git
cd KPSS-Ilan-Takip
py -3.14 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env                          # Telegram token ve sohbet kimliğini doldur
copy config\profil.ornek.yaml config\profil.yaml # kendi profiline göre düzenle
.venv\Scripts\python.exe -X utf8 -m takip --test-bildirim
powershell -ExecutionPolicy Bypass -File .\gorev_kur.ps1
```

İsteğe bağlı olarak bekçi görevi (yönetici PowerShell'de) ve panel kısayolu:

```powershell
powershell -ExecutionPolicy Bypass -File .\bekci_kur.ps1
powershell -ExecutionPolicy Bypass -File .\panel_kisayol.ps1
```

Bilgisayarı uykudan uyandırabilmesi için güç ayarlarında "Uyandırma zamanlayıcılarına izin ver" (şarjdayken) **Etkinleştir** olmalı. Bazı modemlerin DNS'i `kariyerkapisi.gov.tr` adresini çözemiyor; bu durumda DNS'i 8.8.8.8 yapmak sorunu çözüyor.

## Kullanım

```powershell
.venv\Scripts\python.exe -X utf8 -m takip              # normal tarama
.venv\Scripts\python.exe -X utf8 -m takip --deneme     # göndermeden ve kaydetmeden dene, mesajları ekrana bas
.venv\Scripts\python.exe -X utf8 -m takip --ozet       # haftalık özeti hemen gönder
.venv\Scripts\python.exe -X utf8 -m takip.panel        # yerel paneli aç (ayrıntı: Paneli kullanma)
.venv\Scripts\python.exe -m pytest                     # testler
```

Günlük kayıtlar `logs/` klasöründe, görülen ilanlar `data/takip.db` dosyasında tutuluyor.

## Paneli kullanma

Panel, sistemin durumunu tarayıcıda gösteren küçük bir sayfa. Projeyle birlikte geliyor, ayrıca bir şey kurmak gerekmiyor.

1. **İlk taramayı yap.** Panel bilgileri taramanın oluşturduğu `data/takip.db` dosyasından okuyor. Bu dosya ilk normal taramada oluşuyor:
   ```powershell
   .venv\Scripts\python.exe -X utf8 -m takip
   ```
   `--deneme` veritabanına yazmadığı için paneli doldurmaz. Görev Zamanlayıcı kuruluysa bir sonraki planlı taramayı beklemek de yeterli.
   İlk taramadan önce açılan panel "Henüz tarama yapılmadı" der ve bu komutu gösterir.
2. **Paneli aç.** En kolayı masaüstü kısayolu: `panel_kisayol.ps1` bir kez çalıştırılınca masaüstüne **KPSS Panel** kısayolu gelir.
   Çift tıklayınca panel arka planda başlar ve tarayıcıda `http://127.0.0.1:8765` açılır; panel zaten açıksa ikinci kopya başlamaz, sadece sayfa açılır.
   Kısayol istemiyorsan: `.venv\Scripts\python.exe -X utf8 -m takip.panel`
3. **Sayfada neler var:**
   - **Durum kartı:** sistem sağlıklı mı (yeşil/turuncu/kırmızı), son ve sonraki tarama zamanı. Planlı bir tarama kaçtıysa burada görünür.
   - **İlanlar:** Önemli, A, B, İncele, Alarm ve D filtreleri. İlana tıklayınca ilanın kendi sayfası açılır; yanında bildirilip bildirilmediği yazar.
   - **Kaynaklar:** okunamayan kaynaklar üstte, sorunsuzlar katlanmış hâlde.
   - **Günlükler:** son tarama kayıtları. Telegram token'ı maskeli gösterilir.
4. **Kapat.** Sayfadaki **Paneli Kapat** düğmesi yeterli. Hiç sekme açık değilse panel 30 dakika sonra kendiliğinden de kapanır.
   Paneli açıp kapatmak taramaları etkilemez; panel veritabanına hiç yazmaz.

Panel yalnızca bu bilgisayardan açılabilir (`127.0.0.1`); aynı ağdaki başka cihazlar erişemez. Panelde şifre olmadığı için bu bilerek böyle.

## Yol haritası

- **Lisans mezunları:** Öğrenim düzeyi şu an ön lisans ifadeleriyle kontrol ediliyor. Lisans ve ortaöğretim için düzey seçimini profile taşımak.
- **ilan.gov.tr:** Doğrudan isteklere 403 veriyor (bot koruması); tarayıcı otomasyonuyla eklenebilir.
- **JavaScript ile yüklenen kurum sayfaları:** Bazı kurumların duyuru listesi tarayıcıda oluşturulduğu için şimdilik taranamıyor. Gerekçeler `config/kaynaklar.yaml` dosyasının sonunda.
- **Tercih kılavuzu ayrıştırma:** KPSS tercih kılavuzundaki kadro tablosunu profildeki kodlarla süzüp geçmiş taban puanlarla eşleştirmek.

## Lisans

[MIT](LICENSE) © Eyüphan Şimşek
