# Masaüstüne "KPSS Panel" kısayolu koyar. Kısayola çift tıklayınca panel arka planda başlar ve tarayıcıda açılır;
# zaten açıksa sadece sayfayı öne getirir. Kapatmak için sayfadaki "Paneli Kapat" düğmesi yeter.
# Yönetici yetkisi gerekmez. Tekrar çalıştırılırsa kısayolu günceller.

$ErrorActionPreference = "Stop"
$proje = $PSScriptRoot
$python = Join-Path $proje ".venv\Scripts\pythonw.exe"   # pythonw: siyah konsol penceresi açılmasın
if (-not (Test-Path $python)) { throw "Sanal ortam bulunamadı: $python" }

# Masaüstü OneDrive'a taşınmış olabilir; yolu sabit yazmak yerine Windows'a soruyoruz.
$masaustu = [Environment]::GetFolderPath("Desktop")
$yol = Join-Path $masaustu "KPSS Panel.lnk"

$kisayol = (New-Object -ComObject WScript.Shell).CreateShortcut($yol)
$kisayol.TargetPath = $python
$kisayol.Arguments = "-X utf8 -m takip.panel"
$kisayol.WorkingDirectory = $proje
$kisayol.Description = "KPSS ilan takip durum paneli"
$kisayol.WindowStyle = 7   # küçültülmüş; pythonw zaten pencere açmıyor
$kisayol.Save()

Write-Host "Kısayol oluşturuldu: $yol"
