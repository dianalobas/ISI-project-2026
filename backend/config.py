"""Ścieżki i ustawienia wspólne dla całego backendu."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# Zbiory dokumentów dostarczane z projektem
DATA_DIR = BASE_DIR / "data"
# Zbiory wgrane przez użytkownika z poziomu aplikacji (poza repozytorium)
UPLOAD_DIR = DATA_DIR / "uploads"
# Statyczne pliki interfejsu (HTML, CSS, JS)
FRONTEND_DIR = BASE_DIR / "frontend"

ALLOWED_EXTENSIONS = {".csv", ".json"}
MAX_UPLOAD_BYTES = 20 * 1024 * 1024  # 20 MB

# Zbiór wybierany domyślnie w interfejsie
DEFAULT_DATASET = "20newsgroups_subset.csv"
