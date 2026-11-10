"""Her kaynak iki fonksiyon sunuyor:

- listele(ayar) -> list[Ilan]: sadece liste sayfasını okur (hızlı, her çalıştırmada).
- detay(ilan) -> Ilan: ilanın tam metnini doldurur (yavaş; sadece yeni ve başlıktan elenmemiş ilanlar için çağrılıyor).
"""

from . import kariyerkapisi, memurlar, osym, resmigazete, yerelyonetim

KAYNAKLAR = {
    "memurlar": memurlar,
    "resmigazete": resmigazete,
    "yerelyonetim": yerelyonetim,
    "kariyerkapisi": kariyerkapisi,
    "osym": osym,
}
