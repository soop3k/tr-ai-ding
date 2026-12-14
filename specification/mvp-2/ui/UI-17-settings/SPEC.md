# UI-17 — Ustawienia /settings
Trzy zakładki Analiza / AI / Interfejs, bez profili. Analiza: domyślny preset, główny i potwierdzający interwał, oba zakresy, tryb techniczny domyślnie, parametry wskaźników. Interfejs: niezależne domyślne warstwy obu wykresów, zapamiętanie ostatniego instrumentu i interwałów; Dark Navy/PL/fixed pozostaje. AI: istniejący model/limity i zużycie do odczytu, bez zmiany limitów i kluczy; link UI-19. Odrzuć przywraca ostatni zapis; Zapisz waliduje i utrwala; ostrzeżenie o niezapisanych zmianach, błędy bez utraty formularza. Zmiana preferencji nie uruchamia jobów ani nie nadpisuje snapshotów. Nie implementować ustawień strategii, ryzyka, Paper/Real, scheduler, RAG, powiadomień i sekretów.
Odbiór: trwałość po restarcie, walidacja, zgodność nowego formularza z ustawieniami, niezmienność starych analiz.

## Wspólne wymagania
Zob. ../../UI_DESIGN.md i ../../DECISIONS.md. Rzeczywiste REST, stany loading/empty/error/stale, brak fikcyjnych wartości, dostępność klawiaturą. Zachować nawigację, kontekst i istniejące ekrany MVP-1. Nie aktywować funkcji przyszłych etapów.
