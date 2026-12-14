# UI-08 — Konfiguracja analizy /analysis/new
Użyć istniejących formularzy i mechanizmów MVP-1, nie duplikować logiki. Instrument jednoznaczny, dwa interwały i niezależne zakresy historii, domyślnie techniczna, AI na żądanie (główny interwał); domyślny model/limity zgodnie z istniejącą konfiguracją. Wbudowane edytowalne przed startem presety:
| Preset | Główny | Historia | Potwierdzający | Historia |
|---|---|---|---|---|
| Intraday | 5m | 30 dni | 1h | 60 dni |
| Swing | 1h | 60 dni | 1D | 1 rok |
SMA20/50, EMA20/50, RSI14, MACD12/26/9, ATR14, wolumen, RVOL20, wsparcie/opór wg istniejącego algorytmu i parametrów. Możliwość zmiany zgodnie z walidacją MVP-1. Jawne limity świec i capability; nie skracać zakresu po cichu. Ustawienia/preset nie uruchamiają analizy. Anuluj bez zapisu, Uruchom tworzy rzeczywisty job lub powiązane wyniki istniejącym mechanizmem; status i odnośnik do terminala/UI-16. Koszt tylko gdy dostępny, bez fikcyjnych estymacji, budżet AI respektowany. Brak pluginów sygnałowych, strategii, RAG i rekomendacji.
Odbiór: oba presety, walidacja, technika bez LLM, jawna AI, zachowanie starego wyniku po zmianie parametrów i powrót do właściwego instrumentu.

## Wspólne wymagania
Zob. ../../UI_DESIGN.md i ../../DECISIONS.md. Rzeczywiste REST, stany loading/empty/error/stale, brak fikcyjnych wartości, dostępność klawiaturą. Zachować nawigację, kontekst i istniejące ekrany MVP-1. Nie aktywować funkcji przyszłych etapów.
