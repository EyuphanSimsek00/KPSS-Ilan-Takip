"""Yerel durum paneli sunucusu.

Kullanım:
    pythonw -m takip.panel              paneli başlatır ve tarayıcıda açar (zaten çalışıyorsa sadece açar)
    python  -m takip.panel --sessiz     tarayıcıyı açmadan başlatır

Kapatmak için sayfadaki "Kapat" düğmesi yeter. Hiçbir sayfa açık değilse panel kendiliğinden de kapanır.
Sunucu yalnızca 127.0.0.1'e bağlanır; aynı ağdaki başka cihazlar erişemez.
"""

import argparse
import json
import logging
import sys
import threading
import time
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from ..__main__ import KOK
from . import veri

PORT = 8765
WEB = Path(__file__).resolve().parent / "web"
# Sayfa açıkken birkaç saniyede bir istek geliyor; bu kadar süre hiç istek gelmediyse sekme kapanmış demektir.
BOSTA_KAPAN = 30 * 60
IZINLI_HOST = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}
STATIK = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/panel.css": ("panel.css", "text/css; charset=utf-8"),
    "/panel.js": ("panel.js", "text/javascript; charset=utf-8"),
}

log = logging.getLogger("panel")
_son_istek = time.monotonic()


class Sunucu(ThreadingHTTPServer):
    # Windows'ta SO_REUSEADDR başka bir sunucunun dinlediği porta da bağlanmaya izin veriyor; Python bunu varsayılan açıyor.
    # Açık kalırsa kısayola ikinci kez basınca "port dolu, panel zaten açık" kontrolü hiç çalışmaz, iki panel yan yana çalışır.
    allow_reuse_address = False


class Isleyici(BaseHTTPRequestHandler):
    server_version = "KpssPanel"

    def log_message(self, *args):
        pass  # pythonw'de stderr yok; istek başına günlük yazmaya da gerek görmedik.

    def _gonder(self, kod: int, govde: bytes, tur: str):
        self.send_response(kod)
        self.send_header("Content-Type", tur)
        self.send_header("Content-Length", str(len(govde)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(govde)

    def _json(self, veri_, kod: int = 200):
        self._gonder(kod, json.dumps(veri_, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def _host_tamam(self) -> bool:
        # DNS rebinding: kötü bir site kendi alan adını 127.0.0.1'e çevirip bu panele istek attırabilir.
        # Host başlığı bizim adreslerimizden biri değilse cevap vermiyoruz.
        if self.headers.get("Host") in IZINLI_HOST:
            return True
        self._gonder(403, b"Yasak", "text/plain; charset=utf-8")
        return False

    def do_GET(self):
        global _son_istek
        if not self._host_tamam():
            return
        yol = urlsplit(self.path)
        try:
            if yol.path in STATIK:
                dosya, tur = STATIK[yol.path]
                return self._gonder(200, (WEB / dosya).read_bytes(), tur)
            # Ping, kısayola ikinci kez basılınca gelen yoklama; sekme açık sayılmasın diye boşta sayacına dokunmuyor.
            if yol.path == "/api/ping":
                return self._json({"panel": "kpss-ilan-takip"})
            _son_istek = time.monotonic()
            q = parse_qs(yol.query)
            if yol.path == "/api/durum":
                return self._json(veri.durum())
            if yol.path == "/api/ilanlar":
                return self._json(veri.ilanlar(q.get("kademe", ["onemli"])[0]))
            if yol.path == "/api/log":
                ad = q.get("ad", ["takip"])[0]
                if ad not in veri.LOGLAR:
                    return self._json({"hata": "geçersiz günlük"}, 400)
                return self._json({"satirlar": veri.log_son(ad)})
            self._gonder(404, b"Bulunamadi", "text/plain; charset=utf-8")
        except ValueError:
            self._json({"hata": "geçersiz istek"}, 400)
        except Exception:
            log.exception("istek işlenemedi: %s", self.path)
            self._json({"hata": "sunucu hatası"}, 500)

    def do_POST(self):
        if not self._host_tamam():
            return
        # Özel başlık şart: başka bir sitedeki form bu başlığı gönderemez, yani oradan kapatma isteği atılamaz.
        if urlsplit(self.path).path == "/api/kapat" and self.headers.get("X-Panel") == "1":
            self._json({"tamam": True})
            log.info("Kapat düğmesine basıldı, panel kapanıyor.")
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return
        self._gonder(404, b"Bulunamadi", "text/plain; charset=utf-8")


def _bosta_bekci(sunucu: ThreadingHTTPServer):
    while True:
        time.sleep(60)
        if time.monotonic() - _son_istek > BOSTA_KAPAN:
            log.info("%d dakikadır istek yok, panel kapanıyor.", BOSTA_KAPAN // 60)
            sunucu.shutdown()
            return


def _bizim_panel_mi() -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/api/ping", timeout=2) as r:
            return json.load(r).get("panel") == "kpss-ilan-takip"
    except Exception:
        return False


def main() -> int:
    p = argparse.ArgumentParser(prog="takip.panel", description="KPSS ilan takip durum paneli")
    p.add_argument("--sessiz", action="store_true", help="tarayıcıyı açma")
    a = p.parse_args()

    (KOK / "logs").mkdir(exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.FileHandler(KOK / "logs" / "panel.log", encoding="utf-8")])
    adres = f"http://localhost:{PORT}/"
    try:
        sunucu = Sunucu(("127.0.0.1", PORT), Isleyici)
    except OSError:
        # Port doluysa büyük olasılıkla panel zaten açık: ikinci kopya başlatmak yerine sadece sayfayı öne getiriyoruz.
        if _bizim_panel_mi():
            log.info("Panel zaten çalışıyor, tarayıcı açılıyor.")
            if not a.sessiz:
                webbrowser.open(adres)
            return 0
        log.error("%d portu başka bir program tarafından kullanılıyor.", PORT)
        return 1

    log.info("Panel başladı: %s", adres)
    threading.Thread(target=_bosta_bekci, args=(sunucu,), daemon=True).start()
    if not a.sessiz:
        webbrowser.open(adres)
    try:
        sunucu.serve_forever()
    finally:
        sunucu.server_close()
        log.info("Panel kapandı.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
