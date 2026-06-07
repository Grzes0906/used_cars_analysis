# US Used Car Market Analysis 🚗📊

Projekt akademicki realizujący kompleksową analizę amerykańskiego rynku samochodów używanych. Aplikacja łączy się z publicznym API NHTSA w celu pobrania rzeczywistych modeli pojazdów, a następnie wykorzystuje zaawansowane modele statystyczne do symulacji realistycznych danych rynkowych (ceny i przebiegi). Całość obsługiwana jest przez nowoczesny interfejs graficzny.

## 🌟 Główne funkcjonalności

* **Integracja API (Backend):** Dynamiczne pobieranie modeli pojazdów dla wybranych marek z amerykańskiej bazy NHTSA (`requests`).
* **Symulator Rynku (Statystyka):** Wektoryzowane operacje logiczne generujące syntetyczne ogłoszenia sprzedaży. Algorytm uwzględnia wykładniczą amortyzację (spadek wartości w czasie) oraz narzuca szum Gaussa na dystrybucję przebiegów i cen (`numpy`, `pandas`).
* **Interfejs Graficzny (GUI):** Zorientowana obiektowo aplikacja okienkowa z asynchronicznym zarządzaniem stanem i obsługą błędów sieciowych (`tkinter`, `ttk`).
* **Wizualizacja Danych:** Generowanie interaktywnych wykresów punktowych (scatter plots) ukazujących korelację między przebiegiem a ceną dla danego rocznika (`matplotlib`).

## 🛠️ Technologie i Biblioteki

* **Język:** Python 3.x *(Kod dostosowany również do wersji testowych, m.in. z obejściami regresji TclError dla Pythona 3.14 alpha)*
* **Przetwarzanie danych:** `pandas`, `numpy`
* **Wizualizacja:** `matplotlib`
* **Sieć:** `requests`
* **Interfejs:** `tkinter` (wbudowany)
* **Typowanie statyczne:** W pełni otypowany kod chroniony przed błędami analizatora dzięki `pandas-stubs` oraz modułowi `typing` (m.in. `Literal`).

## 🚀 Uruchomienie lokalne

1. Sklonuj repozytorium na swój dysk.
2. Upewnij się, że posiadasz zainstalowanego Pythona oraz wirtualne środowisko (`venv`).
3. Zainstaluj wymagane zależności:
   ```bash
   pip install -r requirements.txt