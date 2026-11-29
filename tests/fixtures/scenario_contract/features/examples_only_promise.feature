Feature: A promise or defect on an Examples block alone

  Scenario Outline: The outline itself carries no promise
    Given the value "<value>"

    @promise:PR-EVENTS-FIXTURE-001 @defect:302
    Examples:
      | value |
      | one   |
      | two   |
