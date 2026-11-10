"""SQLite erişimi. Veritabanına dokunan her şey burada; ileride Supabase'e geçilirse sadece bu dosya değişecek."""

import sqlite3
from datetime import datetime
from pathlib import Path

from .model import Degerlendirme, Ilan

YOL = Path(__file__).resolve().parent.parent / "data" / "takip.db"

_SEMA = """
CREATE TABLE IF NOT EXISTS ilanlar (
    kimlik       TEXT PRIMARY KEY,
    kaynak       TEXT NOT NULL,
    url          TEXT NOT NULL,
    baslik       TEXT,
    kurum        TEXT,
    il           TEXT,
    kademe       TEXT,
    gerekce      TEXT,
    son_basvuru  TEXT,
    ilk_gorulme  TEXT NOT NULL,
    bildirildi   INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS kaynak_saglik (
    kaynak           TEXT PRIMARY KEY,
    ardisik_hata     INTEGER NOT NULL DEFAULT 0,
    son_basari       TEXT,
    son_hata         TEXT,
    uyari_gonderildi INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS ayar (
    anahtar TEXT PRIMARY KEY,
    deger   TEXT
);
"""


def baglan(yol: Path = YOL) -> sqlite3.Connection:
    yol.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(yol)
    db.row_factory = sqlite3.Row
    db.executescript(_SEMA)
    return db


def simdi() -> str:
    return datetime.now().isoformat(timespec="seconds")


def gorulmus_mu(db, ilan: Ilan) -> bool:
    return db.execute("SELECT 1 FROM ilanlar WHERE kimlik=?", (ilan.kimlik,)).fetchone() is not None


def ilan_kaydet(db, ilan: Ilan, d: Degerlendirme, bildirildi: bool):
    db.execute(
        "INSERT OR REPLACE INTO ilanlar VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (ilan.kimlik, ilan.kaynak, ilan.url, ilan.baslik, ilan.kurum, d.il, d.kademe,
         " | ".join(d.gerekceler + d.uyarilar), ilan.son_basvuru, simdi(), int(bildirildi)),
    )


def bos_mu(db) -> bool:
    # İlk çalıştırmayı ayırt etmek için: o an yayında olan tüm ilanları "yeni" sayıp tek tek bildirmeyelim.
    return db.execute("SELECT COUNT(*) FROM ilanlar").fetchone()[0] == 0


def saglik_guncelle(db, kaynak: str, basarili: bool, hata: str = "") -> dict:
    """Kaynağın yeni durumunu döner; uyarı gönderilip gönderilmeyeceğine çağıran taraf karar veriyor."""
    db.execute("INSERT OR IGNORE INTO kaynak_saglik (kaynak) VALUES (?)", (kaynak,))
    if basarili:
        db.execute("UPDATE kaynak_saglik SET ardisik_hata=0, son_basari=?, son_hata=NULL WHERE kaynak=?", (simdi(), kaynak))
    else:
        db.execute("UPDATE kaynak_saglik SET ardisik_hata=ardisik_hata+1, son_hata=? WHERE kaynak=?", (hata[:300], kaynak))
    return dict(db.execute("SELECT * FROM kaynak_saglik WHERE kaynak=?", (kaynak,)).fetchone())


def uyari_isaretle(db, kaynak: str, gonderildi: bool):
    db.execute("UPDATE kaynak_saglik SET uyari_gonderildi=? WHERE kaynak=?", (int(gonderildi), kaynak))


def saglik_listesi(db) -> list[dict]:
    return [dict(r) for r in db.execute("SELECT * FROM kaynak_saglik ORDER BY kaynak")]


def ayar_oku(db, anahtar: str, varsayilan: str = "") -> str:
    r = db.execute("SELECT deger FROM ayar WHERE anahtar=?", (anahtar,)).fetchone()
    return r[0] if r else varsayilan


def ayar_yaz(db, anahtar: str, deger: str):
    db.execute("INSERT OR REPLACE INTO ayar VALUES (?,?)", (anahtar, deger))


def haftalik_sayim(db, baslangic: str) -> dict:
    satirlar = db.execute(
        "SELECT kademe, COUNT(*) FROM ilanlar WHERE ilk_gorulme >= ? GROUP BY kademe", (baslangic,)
    ).fetchall()
    return {k: n for k, n in satirlar}


def kaynak_bos_mu(db, kaynak: str) -> bool:
    # Yeni eklenen kaynağı ayırt etmek için: bu kaynaktan hiç kayıt yoksa ilk taraması sessiz yapılacak.
    return db.execute("SELECT 1 FROM ilanlar WHERE kaynak=? LIMIT 1", (kaynak,)).fetchone() is None
