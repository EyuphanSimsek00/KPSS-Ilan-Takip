"""Telegram bildirimi. Token ve sohbet kimliği .env dosyasından okunuyor; koda ve git'e girmesin diye."""

import os
import time

import requests

SINIR = 4000  # Telegram tek mesajda 4096 karaktere izin veriyor; biçimlendirme payı bırakıyoruz.
# 20.11.2026'da Telegram dakikalarca 502 verdi ve tarama mesajı gönderemeden çöktü. Kısa kesintileri
# atlatmak için birkaç kez bekleyip yeniden deniyoruz; süreler toplamda görev zaman sınırının çok altında.
BEKLEMELER = (5, 20, 60)


def ayarli_mi() -> bool:
    return bool(os.getenv("TELEGRAM_BOT_TOKEN") and os.getenv("TELEGRAM_CHAT_ID"))


def gonder(metin: str):
    token, sohbet = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if not (token and sohbet):
        raise RuntimeError(".env içinde TELEGRAM_BOT_TOKEN ve TELEGRAM_CHAT_ID tanımlı değil")
    for parca in _bol(metin):
        _parca_gonder(token, sohbet, parca)


def _parca_gonder(token: str, sohbet: str, parca: str):
    # Her parça kendi içinde yeniden deneniyor; uzun özetin ilk parçası gittiyse tekrar gönderilmesin.
    for deneme, bekle in enumerate((*BEKLEMELER, None), start=1):
        try:
            r = requests.post(
                f"https://api.telegram.org/bot{token}/sendMessage",
                json={"chat_id": sohbet, "text": parca, "parse_mode": "HTML", "disable_web_page_preview": True},
                timeout=30,
            )
            if r.ok:
                return
            hata = f"Telegram hatası {r.status_code}: {r.text[:200]}"
            # 4xx (429 hariç) bizim mesajımızdaki bir sorun demek; beklemek düzeltmez, hemen hata veriyoruz.
            if r.status_code < 500 and r.status_code != 429:
                raise RuntimeError(hata)
        except requests.RequestException as e:
            hata = f"Telegram'a bağlanılamadı: {type(e).__name__}: {e}"
        if bekle is None:
            raise RuntimeError(f"{hata} ({deneme} deneme sonunda)")
        time.sleep(bekle)


def _bol(metin: str):
    # Uzun günlük özetleri ilan bloklarının ortasından değil, boş satırlardan bölüyoruz ki HTML etiketleri yarım kalmasın.
    parca = ""
    for blok in metin.split("\n\n"):
        if parca and len(parca) + len(blok) + 2 > SINIR:
            yield parca
            parca = ""
        parca = f"{parca}\n\n{blok}" if parca else blok
    if parca:
        yield parca[:SINIR]
