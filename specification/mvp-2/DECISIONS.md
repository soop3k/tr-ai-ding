# Decyzje MVP-2

**50 decyzji zaakceptowanych w warsztacie 14.12.2026.** Decyzje 2.17, 2.48 i 2.49 w wersjach końcowych zastępują wcześniejsze propozycje. Zatwierdzenie decyzji nie jest zatwierdzeniem makiet ani zgodą na rozpoczęcie implementacji.

| ID | Decyzja | Status |
|---|---|---|
| 2.01 | Zachować oryginalny Dark Navy i stałe menu. | Zaakceptowana |
| 2.02 | Akceptować makiety wszystkich nowych ekranów przed implementacją. | Zaakceptowana |
| 2.03 | Dwa wykresy w terminalu, domyślnie 5m i 1h. | Zaakceptowana |
| 2.04 | Używać istniejącego silnika wskaźników MVP-1. | Zaakceptowana |
| 2.05 | Ręczna watchlista bez limitu liczby instrumentów. | Zaakceptowana |
| 2.06 | Dodanie do watchlisty nie uruchamia automatycznie analizy. | Zaakceptowana |
| 2.07 | Ręczne odświeżanie danych; scheduler dopiero MVP-3. | Zaakceptowana |
| 2.08 | Domyślnie analiza techniczna, AI na żądanie. | Zaakceptowana |
| 2.09 | Presety Intraday i Swing. | Zaakceptowana |
| 2.10 | Historia analiz dostępna z terminala. | Zaakceptowana |
| 2.11 | Przełącznik aktualne dane / historyczny snapshot. | Zaakceptowana |
| 2.12 | Trwałe ustawienia bez edycji sekretów. | Zaakceptowana |
| 2.13 | Wykresy i odczyt danych bez wywołań LLM. | Zaakceptowana |
| 2.14 | Zachować działające ekrany MVP-1 i infrastrukturę. | Zaakceptowana |
| 2.15 | Jeden Codex domyślnie, bez obowiązkowego OMX. | Zaakceptowana |
| 2.16 | Zoom, przesuwanie, crosshair, maksymalizacja, synchronizacja czasu obu wykresów. | Zaakceptowana |
| 2.17 | Elastyczne warstwy: domyślnie EMA20/50, wsparcie/opór i wolumen; pozostałe opcjonalnie. | Zaakceptowana |
| 2.18 | Terminal domyślnie czyta PostgreSQL bez automatycznych wywołań dostawców. | Zaakceptowana |
| 2.19 | Ręczne odświeżenie pobiera brakujące i zmienione świece bez ponownego importowania całej historii. | Zaakceptowana |
| 2.20 | Widoczne źródło, feed, waluta, czas notowania i aktualność. | Zaakceptowana |
| 2.21 | Wskaźniki obu interwałów liczy Python, bez obowiązkowego AI. | Zaakceptowana |
| 2.22 | AI domyślnie analizuje interwał główny; drugi służy porównaniu technicznemu. | Zaakceptowana |
| 2.23 | Snapshot zachowuje dokładne historyczne dane, parametry i wyniki. | Zaakceptowana |
| 2.24 | Presety Intraday 5m/1h, 30/60 dni; Swing 1h/1D, 60 dni/1 rok; edytowalne przed analizą. | Zaakceptowana |
| 2.25 | Watchlista pokazuje cenę, zmianę, RSI, RVOL, aktualność i ostatnią analizę z jawnym interwałem. | Zaakceptowana |
| 2.26 | Usunięcie z watchlisty nie usuwa danych i historii instrumentu. | Zaakceptowana |
| 2.27 | Dashboard pokazuje obserwowane, analizy, aktualność i koszty, bez portfela i rekomendacji. | Zaakceptowana |
| 2.28 | Trwałe domyślne parametry analizy i warstwy; istniejące limity AI bez zmian. | Zaakceptowana |
| 2.29 | Bez nowych mikroserwisów, workerów i topiców Kafka, jeśli istniejące wystarczają. | Zaakceptowana |
| 2.30 | Odczyt wykresów zakresami, paginacja tabel, brak zbędnych zapytań do dostawców. | Zaakceptowana |
| 2.31 | Niezależna konfiguracja wskaźników dla każdego wykresu. | Zaakceptowana |
| 2.32 | Panel wartości wskaźników porównujący oba interwały. | Zaakceptowana |
| 2.33 | Widoczność warstw nie wpływa na zapisane wyniki. | Zaakceptowana |
| 2.34 | Lokalny katalog instrumentów; wyszukiwanie u dostawcy na żądanie. | Zaakceptowana |
| 2.35 | Bez automatycznego importu historii całego rynku. | Zaakceptowana |
| 2.36 | Pierwsza porcja 500 świec na wykres, dalsza historia podczas przewijania. | Zaakceptowana |
| 2.37 | Oddzielne akcje: odśwież dane, analiza techniczna, analiza AI. | Zaakceptowana |
| 2.38 | Technika może być przeliczana bez zapisu nowej analizy przy podglądzie. | Zaakceptowana |
| 2.39 | Zapamiętać ostatni instrument, interwały i widoczne warstwy. | Zaakceptowana |
| 2.40 | Zmierz cele wydajności na VPS: watchlista <1 s, terminal <2 s, zmiana interwału <1 s, załadowana warstwa <100 ms; pierwsza porcja 500 świec na wykres; automatyczne LLM 0. | Zaakceptowana |
| 2.41 | Lightweight Charts preferowana; ostateczny wybór po weryfikacji licencji, paneli i React 19. | Zaakceptowana |
| 2.42 | Minimalna rozbudowa modelu danych bez duplikacji świec i snapshotów. | Zaakceptowana |
| 2.43 | Poprawne obliczenia wskaźników niezależnie od paginacji. | Zaakceptowana |
| 2.44 | AI ponownie wykorzystuje zgodne wyniki techniczne, jeżeli dostępne. | Zaakceptowana |
| 2.45 | Niezmienność zapisanych analiz po zmianie parametrów i ustawień. | Zaakceptowana |
| 2.46 | Cztery przyrosty MVP-2A–2D. | Zaakceptowana |
| 2.47 | Istniejące wymagania jakościowe bez dodatkowych bramek. | Zaakceptowana |
| 2.48 | Monitorować koszt i postęp per przyrost, bez sztywnego limitu kredytów; 2A jako punkt odniesienia. | Zaakceptowana |
| 2.49 | Bezpośrednia implementacja Codex; subagenci tylko w uzasadnionych przypadkach; brak obowiązkowego restartowania sesji. | Zaakceptowana |
| 2.50 | Jeden branch mvp-2; po końcowej akceptacji automatycznie przygotować PR do main, bez automatycznego merge. | Zaakceptowana |
