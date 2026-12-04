# Codex Multi-Agent Toolkit v1.0 — tr[A]d[I]ng

## Instalacja (Linux VPS)
Pakiet zawiera instrukcje, trzy nowe definicje agentów, skrypty i pełną specyfikację produktu z wcześniejszego ZIP-a pod `specification/`. Oryginalne definicje 36 agentów nie są dołączone jako kopie: instalator pobiera je bez modyfikacji z przypiętego commitu `ab1fbbbf45a578b736b83bcd45dbb82bf6b06aaf`. Wymaga dostępu do GitHub. Nie jest to pakiet offline. Nie nadpisuje lokalnych zmodyfikowanych agentów; zgłasza kolizję. Nie ma submodule ani globalnej instalacji agentów.

1. W istniejącym repozytorium sprawdź `git status`; zachowaj własne zmiany. Wypakuj najpierw do katalogu tymczasowego, porównaj istniejące AGENTS.md, PROJECT.md, .codex/config.toml i workflows. Zachowaj zatwierdzone reguły projektu (w tym edycje AGENTS.md); scalenie ręczne, nie nadpisuj bez kontroli. Jeśli świeże repo, `git init -b main`.
2. Skopiuj katalogi i pliki pakietu do głównego katalogu repozytorium. Przykład dla nowego repo: `unzip -n ~/codex-multi-agent-traiding-v1.zip -d ~/traiding`. Dla istniejącego repo użyj staging i porównania; `unzip -n` nie zastępuje koniecznego scalenia instrukcji.
3. Narzędzia deweloperskie na VPS: sprawdź `codex --version` i `openspec --version`. Jeśli brak, zainstaluj zgodnie z oficjalną instrukcją; typowa instalacja npm to `npm install -g @openai/codex @fission-ai/openspec` (wymaga kompatybilnego Node/npm). To narzędzia developerskie, nie runtime aplikacji. Nie aktualizuj istniejących CLI automatycznie. Codex wymaga zalogowania. Zaufaj repo tylko po przejrzeniu konfiguracji i pobranych agentów.
4. `cd ~/traiding && bash scripts/setup.sh` — pobierze przypięte definicje, zainicjuje OpenSpec tylko gdy brak katalogu, wykona preflight. Jeśli OpenSpec już istnieje, zachowuje go; sprawdź konfigurację i wybierz Codex w `openspec init` tylko po przeglądzie zmian. Nie trzeba nadpisywać generowanych skills; nie są naszym workflow.
5. `bash scripts/smoke-openspec.sh` — rzeczywisty test lifecycle w katalogu tymczasowym. Następnie `codex` i wykonaj test interaktywny poniżej. Zapisz sprawdzone wersje CLI w repo; nie zakładaj zgodności innej wersji.
6. Uruchom Codex z głównego katalogu projektu. W pierwszej sesji zatwierdź wyłącznie wymagane bezpieczne uprawnienia; nie wyłączaj sandboxu. P0 powinien zachować ten pakiet i specyfikację.

## Start i wznowienie
Prompt: `Implement MVP-0 using workflows/implement-mvp.md. Read AGENTS.md and PROJECT.md. Start with parallel specification and code analysis. Do not implement before separate OpenSpec and detailed-plan approvals.`
Kolejne przykłady: `Implement feature: Job Registry.` / `Fix defect: Duplicate Kafka message processing.` / `Resume active workflow.`
Akceptacje: `Approve OpenSpec for <ids and artifact revisions> only.` Następnie `Approve implementation plans for <ids and revisions>.` Merge: `Approve merge of <feature SHA> into main at <base SHA>.` Nie używaj przykładowych placeholderów jako literalnej zgody.

## Interaktywny smoke Codex (na VPS)
Zacznij nową sesję: `Read AGENTS.md and PROJECT.md. Spawn spec_analyst and code_analyst in parallel with read-only tasks: summarize MVP-0 requirements and inspect repository files. Wait for both, return their names and evidence, do not edit any files or spawn grandchildren.` Sprawdź w natywnej historii (np. `/agent` jeśli dostępne) czy rzeczywiście utworzono dwóch agentów, czy role są rozpoznane i nie zmieniono plików. Sprawdź również dostępność modeli upstream. Jeżeli model niedostępny, nie podmieniaj go bez jawnego uzgodnienia. Nie twierdzimy, że smoke został uruchomiony tutaj.

## Struktura
AGENTS.md: generyczne reguły parent. PROJECT.md: jedyny dokument konfiguracyjny projektu. .codex/agents: oryginały po instalacji + trzy nowe role. workflows: trzy entrypoints, podprocesy i szablony. execution: trwały postęp. specification: zatwierdzone wymagania. openspec: generowany przez CLI. Limity 6 wątków, depth 1; nowe role dziedziczą model parent z high effort. Native history, brak dodatkowego loggera. Pięć iteracji poprawek. Szczegóły w workflows.

## Zgodność i ograniczenia
Patrz VALIDATION.md. Dokumentacja obecnie opisuje max_threads jako alias legacy; zachowujemy oryginalny format biblioteki. Jeśli lokalna wersja odrzuca max_depth lub max_threads, sprawdź lokalny config reference, nie ustawiaj obu aliasów naraz; parent zakazuje zagnieżdżania niezależnie od konfiguracji. Pliki Markdown są instrukcjami dla modelu, nie deterministycznym silnikiem ani niezależnym mechanizmem egzekucji uprawnień. Eskalacja modeli zależy od dostępnych opcji spawn/model; izolację worktree zapewnia organizacja pracy, nie sam plik TOML. `scripts/validate.sh` to preflight, nie test wieloagentowości. Żadne wdrożenie, push ani zmiana GitHub nie zostały wykonane.

## Źródła
- https://github.com/proflead/codex-agents-library/commit/ab1fbbbf45a578b736b83bcd45dbb82bf6b06aaf
- https://developers.openai.com/codex/multi-agent
- https://developers.openai.com/codex/guides/agents-md
- https://github.com/Fission-AI/OpenSpec/blob/main/docs/cli.md
