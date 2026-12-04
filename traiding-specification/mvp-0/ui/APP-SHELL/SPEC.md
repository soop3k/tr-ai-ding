# AppShell MVP-0
Docelowy Dark Navy zgodnie z ../../../UI_COMMON.md (w katalogu root: UI_COMMON.md); logo tr[A]d[I]ng, Inter, compact, PL. Header 48px, sidebar 208/56px, status 24px, desktop 1280×720. Brak ticker, profili, draggable layout. Menu pełne zgodne z UI_UX_SPECIFICATION; ekran diagnostyki `/system` aktywny jako dodatkowy element SYSTEM, `/` kieruje do `/system`. Backtesting `/backtesting` aktywny placeholder. Pozostałe menu pokazane disabled z etykietą etapu, bez route do pustego ekranu. Bez fikcyjnych danych inwestycyjnych. Global search, Nowa analiza, Paper/Real i alerty nieaktywne do etapu implementacji. Nie wywołują API. Direct URL przyszłego widoku: ekran „Dostępne od MVP-N” z powrotem do diagnostyki; nieznany URL 404 UI. Focus/keyboard, aria-label, status nie tylko kolorem; lokalne przewijanie tabel.

| ID | Akcja | Zachowanie |
|---|---|---|
| SH-A01 | Logo | navigate /system, bez mutacji |
| SH-A02 | Zwiń/rozwiń menu | toggle 208/56; preferencja localStorage (bez sekretów) |
| SH-A03 | Stan systemu | navigate /system |
| SH-A04 | Backtesting | navigate /backtesting |
| SH-A05 | Niedostępny widok | disabled + tooltip etap, brak requestu |
| SH-A06 | Link narzędzia | HTTPS allowlisted URL z system/links, new tab noopener noreferrer |
| SH-A07 | Powrót z future/404 | navigate /system |

Status bar: version, last health check, stan API/DB/Kafka; UNKNOWN i stale widoczne. Global health query współdzielone z diagnostyką. Brak statusów opartych na mockach. Basic Auth w przeglądarce, brak logout button (Basic Auth nie zapewnia przenośnego mechanizmu wylogowania).
