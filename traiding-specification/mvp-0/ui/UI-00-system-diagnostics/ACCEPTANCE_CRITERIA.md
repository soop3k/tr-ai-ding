# Odbiór UI-00
- [ ] Wszystkie SYS-A01–A14 działają wg ACTIONS; brak martwych przycisków.
- [ ] SUCCESS, FAILURE_ONCE, FAILURE_ALWAYS i manual retry korzystają z realnego API; statusy zgodne z DB.
- [ ] Polling adaptacyjny, stop po terminalnym statusie, retry po błędzie sieci z tym samym idempotency key.
- [ ] Historia wszystkich prób, stary trace nie udaje dostępnego, 404 po retencji obsłużone.
- [ ] Loading/empty/error/stale/disabled, keyboard/Escape/focus, czytelność 1280×720.
- [ ] Żaden frontend request nie omija REST; external links bezpieczne.
