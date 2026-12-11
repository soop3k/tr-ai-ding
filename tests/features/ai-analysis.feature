Feature: Evidence and spending controls for AI analysis

  Scenario: The spending cap blocks AI without blocking technical analysis
    Given a registered instrument with usable closing prices
    And a model route whose spending cap cannot cover one call
    When I submit and process a full analysis request for the following roles: technical
    Then the job fails with "LLM_BUDGET_EXCEEDED" without publishing a report
    And no model call is made or charged
    And a manual technical analysis still completes for that instrument

  Scenario: An explicitly selected role is reported as a subset
    Given a registered instrument with usable closing prices
    And a model route that returns a valid technical observation
    When I submit and process a full analysis request for the following roles: technical
    Then the completed report identifies the technical-only scope

  Scenario: A pivot with no usable values does not trigger a model call
    Given a registered instrument with usable closing prices
    And a model route that returns a valid technical observation
    When I submit and process an analysis with only an unusable pivot
    Then the job completes with insufficient data and no model usage
