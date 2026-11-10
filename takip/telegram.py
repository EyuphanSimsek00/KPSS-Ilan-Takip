"""Telegram bildirimi. Token ve sohbet kimliği .env dosyasından okunuyor; koda ve git'e girmesin diye."""

import os

import requests

SINIR = 4000  # Telegram tek mesajda 4096 karaktere izin veriyor; biçimlendirme payı bırakıyoruz.


def ayarli_mi() -> bool:
    return bool(os.getenv("TELEGRAM_BOT_TOKEN") and os.getenv("TELEGRAM_CHAT_ID"))


def gonder(metin: str):
    token, sohbet = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if not (token and sohbet):
        raise RuntimeError(".env içinde TELEGRAM_BOT_TOKEN ve TELEGRAM_CHAT_ID tanımlı değil")
    for parca in _bol(metin):
        r = requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": sohbet, "text": parca, "parse_mode": "HTML", "disable_web_page_preview": True},
            timeout=30,
        )
        if not r.ok:
            raise RuntimeError(f"Telegram hatası {r.status_code}: {r.text[:200]}")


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
