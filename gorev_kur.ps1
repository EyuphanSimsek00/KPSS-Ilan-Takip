# KPSS ilan takip görevini Windows Görev Zamanlayıcı'ya kaydeder.
# Yönetici yetkisi gerekmez; görev oturum açmış kullanıcı adına çalışır.
# Tekrar çalıştırılırsa mevcut görevi günceller.

$ErrorActionPreference = "Stop"
$proje = $PSScriptRoot
$python = Join-Path $proje ".venv\Scripts\pythonw.exe"   # pythonw: her çalıştırmada siyah konsol penceresi açılmasın
$gorevAdi = "KPSS Ilan Takip"

if (-not (Test-Path $python)) { throw "Sanal ortam bulunamadı: $python" }

$eylem = New-ScheduledTaskAction -Execute $python -Argument "-X utf8 -m takip" -WorkingDirectory $proje

# Sabah gece çıkan Resmî Gazete ilanlarını, akşam gün içinde çıkan kurum ilanlarını yakalamak için iki tetikleyici.
$tetikler = @(
    (New-ScheduledTaskTrigger -Daily -At 09:00),
    (New-ScheduledTaskTrigger -Daily -At 18:00)
)

# WakeToRun: bilgisayar uykudaysa uyandırıp çalıştırır; tarama bitince Windows kendi uyku ayarıyla tekrar uyur.
# StartWhenAvailable: bilgisayar tamamen kapalıysa, açıldığında kaçırdığı taramayı hemen yapar.
# Pil ayarları: dizüstünde şarja takılı değilken de çalışsın; aksi halde Windows görevi sessizce atlıyor.
$ayarlar = New-ScheduledTaskSettingsSet `
    -WakeToRun `
    -StartWhenAvailable `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 30) `
    -RunOnlyIfNetworkAvailable `
    -MultipleInstances IgnoreNew

Register-ScheduledTask -TaskName $gorevAdi -Action $eylem -Trigger $tetikler -Settings $ayarlar `
    -Description "KPSS 2026/2 ilan takip: siteleri tarar, uygun ilanları Telegram'a bildirir." -Force | Out-Null

Write-Host "Görev kaydedildi: $gorevAdi (her gün 09:00 ve 18:00)"
Write-Host "Not: Uykudan uyandırma için Güç Seçenekleri > Gelişmiş > Uyku > 'Uyandırma zamanlayıcılarına izin ver' açık olmalı."
