# Katalog akcji UI-00
| ID | Kontrolka | Warunek / request | Sukces | Błąd / powtórzenie |
|---|---|---|---|---|
| SYS-A01 | Odśwież status | zawsze; GET health + jobs | update bez utraty wyboru | zachowaj stale, pokaż retry |
| SYS-A02 | Uruchom test komunikacji | API dostępne; POST diagnostics mode SUCCESS + CSRF/key | 202, select job, poll | inline Problem Details; klucz ten sam przy network retry |
| SYS-A03 | Symuluj błąd przejściowy | jak A02, mode FAILURE_ONCE | historia retry, sukces | jak A02 |
| SYS-A04 | Symuluj trwały błąd | potwierdzenie „tylko zadanie testowe”; POST mode FAILURE_ALWAYS | FAILED po próbach | jak A02; cancel dialog brak requestu |
| SYS-A05 | Ponów zadanie | selected FAILED/INTERRUPTED, confirm; POST jobs/{id}/retry {} + key | 202, nowa generacja, zachowaj drawer | 409 refetch, brak podwójnego job; network retry z key |
| SYS-A06 | Szczegóły wiersza | klik/Enter; GET job + executions | drawer, poll jeśli aktywny | 404 po retencji -> toast i refetch list |
| SYS-A07 | Zamknij szczegóły | X/Escape | zamknij, focus wraca do wiersza, abort query | brak mutacji |
| SYS-A08 | Pokaż trace | execution trace_id poprawny, allowlisted Jaeger URL | nowa karta trace | jeśli nie ma ID/URL disabled; jeśli po retencji Jaeger może nie mieć trace |
| SYS-A09 | Otwórz Grafana | links dostępne | nowa karta | brak URL disabled i opis |
| SYS-A10 | Otwórz Jaeger | jak A09 | nowa karta | jak A09 |
| SYS-A11 | Otwórz Kafbat | jak A09 | nowa karta | jak A09 |
| SYS-A12 | Otwórz Swagger | link same-origin | nowa karta | fallback komunikat |
| SYS-A13 | Kopiuj Job ID / Trace ID | dostępny ID | clipboard, feedback | fallback select text |
| SYS-A14 | Ponów pobranie danych | query error | refetch query | backoff, nie tworzy job |

A02–05 disabled podczas wysyłania requestu, nie na cały czas wykonania innych jobów. Deduplikacja intencji w UI i DB. Dialog potwierdzenia ma „Anuluj” i „Potwierdź”; Escape anuluj. Filter status/page zmienia GET jobs, zachowuje aktualny drawer, page reset przy zmianie filtra; executions page niezależne. Linki external zawsze noopener noreferrer. Mutacje używają tego samego generated client + CSRF middleware. Żaden przycisk nie może udawać sukcesu przed odpowiedzią backendu.
