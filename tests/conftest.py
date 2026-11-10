import sys
from pathlib import Path

# Testler proje kökünden "takip" paketini bulabilsin diye; paketi kurmadan çalıştırıyoruz.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
