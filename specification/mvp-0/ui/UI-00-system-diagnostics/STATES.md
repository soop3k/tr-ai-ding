# Stany UI-00
| Stan | Wyświetlenie |
|---|---|
| initial loading | skeleton, bez zielonych statusów |
| health error | API niedostępne, ostatnie dane stale lub UNKNOWN |
| UP/DOWN/DEGRADED/UNKNOWN | ikona + tekst + timestamp + detail |
| empty jobs | „Brak zadań. Uruchom test komunikacji.” |
| PENDING | oczekuje na publikację/wykonanie, brak fake progress |
| RUNNING | progress/step z API, historia, poll |
| RETRYING | oczekiwanie na kolejną próbę, widoczne błędy |
| COMPLETED | checksum, 100%, stop polling |
| FAILED | error code/message, historia, retry enabled |
| INTERRUPTED | przerwane, wymaga ręcznego retry |
| mutation pending | spinner, przycisk disabled |
| network mutation unknown | „Nie potwierdzono przyjęcia”; ponów z tym samym key |
| expired trace | informacja o retencji 7 dni, historia job nadal dostępna do 30 dni |
| job purged | 404, zamknij drawer, refetch list |

Nie wyświetlać surowego stack trace ani sekretów; komunikaty po polsku na podstawie error code, fallback bezpieczny. Screen reader live region dla zmian terminalnych, nie dla każdego poll.
