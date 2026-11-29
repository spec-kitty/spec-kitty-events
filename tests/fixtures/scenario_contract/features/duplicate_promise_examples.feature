Feature: An outline counts once for promise uniqueness, whatever its Examples blocks

  @promise:PR-EVENTS-FIXTURE-001
  Scenario Outline: Rows share the outline's promise
    Given the value "<value>"

    Examples:
      | value |
      | one   |

    Examples:
      | value |
      | two   |

  @promise:PR-EVENTS-FIXTURE-001
  Scenario: Reuses the outline's promise
    Given a thing
