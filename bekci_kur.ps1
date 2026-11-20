# Bekçi görevini Windows Görev Zamanlayıcı'ya kaydeder (takip/bekci.py).
# Asıl görev yalnızca oturum açıkken çalışıyor; 20.11.2026'da bilgisayar yeniden başlayıp oturum açılmayınca
# iki tarama da sessizce kaçtı. Bekçi "S4U" ile kuruluyor: oturum açılmamış olsa da çalışıyor ve şifre saklanmıyor.
# S4U ve açılış tetikleyicisi yönetici yetkisi istediği için bu betik yönetici PowerShell'de çalıştırılmalı.
# Tekrar çalıştırılırsa mevcut görevi günceller.

$ErrorActionPreference = "Stop"
$proje = $PSScriptRoot
$python = Join-Path $proje ".venv\Scripts\pythonw.exe"
$gorevAdi = "KPSS Ilan Takip Bekci"

$yonetici = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $yonetici) { throw "Bu betik yönetici yetkisiyle çalıştırılmalı (PowerShell'e sağ tık > Yönetici olarak çalıştır)." }
if (-not (Test-Path $python)) { throw "Sanal ortam bulunamadı: $python" }

$eylem = New-ScheduledTaskAction -Execute $python -Argument "-X utf8 -m takip.bekci" -WorkingDirectory $proje

# Asıl taramalardan bir saat sonra kontrol ediyor; bilgisayar açılınca da bakıyor ki gece kapalı kaldıysa
# sabah oturum açılmasını beklemeden kaçan tarama yapılsın. Açılışta 5 dk bekleme ağ bağlantısı otursun diye.
$acilis = New-ScheduledTaskTrigger -AtStartup
$acilis.Delay = "PT5M"
$tetikler = @(
    (New-ScheduledTaskTrigger -Daily -At 10:00),
    (New-ScheduledTaskTrigger -Daily -At 19:00),
    $acilis
)

# Ayarlar asıl görevle aynı mantıkta: uykudan uyandır, kaçırırsa ilk fırsatta çalıştır, pilde de çalış.
$ayarlar = New-ScheduledTaskSettingsSet `
    -WakeToRun `
    -StartWhenAvailable `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 30) `
    -RunOnlyIfNetworkAvailable `
    -MultipleInstances IgnoreNew

$kullanici = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$kimlik = New-ScheduledTaskPrincipal -UserId $kullanici -LogonType S4U -RunLevel Limited

Register-ScheduledTask -TaskName $gorevAdi -Action $eylem -Trigger $tetikler -Settings $ayarlar -Principal $kimlik `
    -Description "KPSS ilan takip bekçisi: 09:00/18:00 taraması kaçtıysa Telegram'a haber verir ve taramayı başlatır." `
    -Force | Out-Null

Write-Host "Görev kaydedildi: $gorevAdi (10:00, 19:00 ve bilgisayar açılışında; oturumdan bağımsız)"
