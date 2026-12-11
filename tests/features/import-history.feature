Feature: Reopen a retained market import

  Scenario: Find and reopen a completed import in a new session
    Given a completed import and a pending import for the same instrument
    When a new client filters the job history for completed imports of that instrument
    Then only the completed import is listed and its links reopen the job and its candle result
