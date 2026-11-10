from dataclasses import dataclass, field


@dataclass
class Ilan:
    """Her kaynaktan dönen ortak ilan yapısı. Kaynaklar farklı olsa da kademe ve bildirim tarafı tek tip veriyle çalışsın diye."""

    kaynak: str
    url: str
    baslik: str
    kurum: str = ""
    tarih: str = ""
    metin: str = ""  # İlanın tam metni; detay sayfası okunamadıysa boş kalır ve kademe "İncele"ye düşebilir.
    son_basvuru: str = ""

    @property
    def kimlik(self) -> str:
        # Aynı ilanı iki kez bildirmemek için URL'yi kimlik olarak kullanıyoruz; kaynak önekiyle çakışma ihtimali de kalkıyor.
        return f"{self.kaynak}:{self.url}"


@dataclass
class Degerlendirme:
    kademe: str  # A, B, C, INCELE, D
    gerekceler: list[str] = field(default_factory=list)  # ✅ ile başlayan olumlu tespitler
    uyarilar: list[str] = field(default_factory=list)  # ⚠️ ile gösterilecek dikkat noktaları
    il: str = ""
