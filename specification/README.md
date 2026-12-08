# tr[A]d[I]ng — specyfikacja przyrostowa

[Architektura docelowa — przegląd systemu](ARCHITECTURE.md). Zatwierdzone decyzje szczegółowe zachowują pierwszeństwo. Kierunek zatwierdzony 2026-12-04: CrewAI Flows dla wszystkich zadań aplikacyjnych, także jednoetapowych, technicznych i Python-only; wspólny monitoring Python/AI. Wcześniejszy wyjątek dla zadań jednoetapowych został zniesiony. Flow Python-only wprowadzamy już w MVP-0A po odpowiedniej części POC04.

MVP-0 + sześć etapów funkcjonalnych. Status: MVP-0 — warsztat zamknięty, specyfikacja v1.0 do implementacji z bramkami PoC. MVP-1–6 — szkice do dalszych warsztatów. Dokumenty reference/ zachowują poprzednie wersje; nowe decyzje (Django/DRF, REST-only, Kafka, Docker) mają pierwszeństwo.

- [MVP-0 — Fundament uruchomieniowy](mvp-0/README.md): health check REST, migracja bazy, testowy komunikat Kafka producer→consumer, korelacja trace, dostęp z innego urządzenia przez zabezpieczony adres. Podział: [0A — Vertical Slice](mvp-0/stage-a/README.md), [Agent Framework Review](mvp-0/stage-a/AGENT_FRAMEWORK_REVIEW.md), [0B — Complete Foundation](mvp-0/stage-b/README.md).
- [MVP-1 — Integracje](mvp-1/README.md): Pobranie rzeczywistych danych instrumentu, zapis w DB, zadanie CrewAI z wynikiem i kosztem, retry i widoczne błędy.
- [MVP-2 — Dane i podstawowy UI](mvp-2/README.md): Wyświetlanie danych z PostgreSQL przez REST; ręczne dodanie instrumentu, uruchomienie analizy i odczyt wyniku; brak fikcyjnych rekomendacji.
- [MVP-3 — Automatyzacja i skaner](mvp-3/README.md): Automatyczne cykle bez przeglądarki, brak dublowania zadań, kandydat zatwierdzony do watchlisty z limitem 20.
- [MVP-4 — Rekomendacje](mvp-4/README.md): Sygnał→Kafka→analiza→zwalidowana rekomendacja z wejściem/SL/TP lub WAIT/AVOID; REST pokazuje wersję, dowody i wynik walidacji.
- [MVP-5 — Portfel i wpływ](mvp-5/README.md): Paper wejście i wyjście na świecach; Real ręczny zapis, częściowe wyjście, historia, alerty oraz aktualizacja oceny wpływu.
- [MVP-6 — Pamięć i ewaluacja](mvp-6/README.md): Zakończony scenariusz→wynik Python→raport AI→indeks; następna analiza pobiera podobne przypadki bez wycieku przyszłości; ranking oddzielny dla Paper/Real/Shadow.

Każdy ekran posiada jeden katalog właścicielski; późniejsze przyrosty wskazano w SPEC.md. UI_COMMON.md zawiera wspólne zasady. BACKEND.md jest szkicem do warsztatów, DECISIONS.md rejestrem decyzji. Nie rozpoczynać implementacji niezatwierdzonego etapu.

MVP-0: [pełny katalog](mvp-0/README.md), [zatwierdzone decyzje](mvp-0/DECISIONS.md). Dokumenty MVP-0 mają pierwszeństwo przed historycznymi dokumentami w reference/ w zakresie fundamentu. UI-00 diagnostyka jest dodatkowym ekranem technicznym.

## Zasada Git dla każdego MVP
Każdy nowy MVP rozpoczyna się na osobnym branchu z aktualnego main zawierającego zaakceptowany i scalony poprzedni MVP. Przyrosty i wznowienia pozostają na tym samym branchu. Końcowa akceptacja MVP autoryzuje commit i push zaakceptowanego zakresu na jego branch bez dodatkowej zgody; merge do main i deployment wymagają oddzielnej akceptacji. Szczegóły: [delegation.md](../.agents/workflows/delegation.md).
