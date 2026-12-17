# tr[A]d[I]ng — MVP-3: automatyzacja i skaner
**Wersja 1.0, 17.12.2026 · zatwierdzony zakres produktowy, projekt szczegółowy do akceptacji.**
74/75 decyzji zaakceptowanych. 3.68 (progi wydajności) pozostaje otwarta. Makiety wymagają akceptacji przed implementacją. Dokument nie upoważnia do implementacji. OpenSpec powstanie później; ten pakiet jest specyfikacją wejściową, nie zmianą OpenSpec.

## Cel
Automatyczne utrzymywanie danych, selekcja aktywnych instrumentów z katalogu, deterministyczna technika i detekcja formacji, skaner, rotująca watchlista. Bez generowania rekomendacji czy transakcji.
- [DECISIONS.md](DECISIONS.md) — pełny rejestr 75 decyzji.
- [BACKEND.md](BACKEND.md) — model danych, harmonogramy, kontrakty, odporność.
- [UNIVERSE_SELECTOR.md](UNIVERSE_SELECTOR.md) — selekcja, ranking, watchlista.
- [PATTERN_DETECTION.md](PATTERN_DETECTION.md) — definicje detektorów i parametry.
- [UI_DESIGN.md](UI_DESIGN.md) — zachowanie i projekt siedmiu obszarów.
- [DELIVERY_PLAN.md](DELIVERY_PLAN.md) — przyrosty, kryteria odbioru, otwarte pomiary.
- mockups/ — siedem statycznych ekranów, dane demonstracyjne i projekt do akceptacji.

## Zakres i granice
Zachować działające MVP-0–2, istniejące API, feed routing, job registry, outbox, Kafka, PostgreSQL, Dark Navy, menu i ręczne akcje terminala. Ręczna watchlista bez limitu, automatyczna domyślnie 20. Nie ma automatycznych wywołań LLM, rekomendacji BUY/SELL/SHORT, strategii, backtestingu, autozleceń, nowego systemu portfela, newsów ani streamingu jako warunku odbioru. Bez masowego importu całego rynku. Nie tworzyć nowych usług bez uzasadnienia.
## Status
Decyzje warsztatu wiążą zakres; konkretne definicje techniczne, kontrakty, techniczne wartości startowe i makiety w tym pakiecie są propozycją projektu wynikającą z tych decyzji. Ostateczne nazwy tabel, API i modułów dopasować do istniejącego kodu w OpenSpec, bez zbędnych zmian. Progi wydajności są niezatwierdzone. Nie zatwierdzać implementacji, dopóki użytkownik nie zaakceptuje makiet i nie rozstrzygnie 3.68.
