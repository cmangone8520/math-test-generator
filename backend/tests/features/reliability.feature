Feature: Test creation survives migrations and provider failures

  Scenario: Legacy SQLite data survives repeated initialization
    Given a legacy database with a math question and no equation columns
    When the application starts twice
    Then equation columns exist and the original question is still available

  Scenario: A failed write rolls back a submission
    Given an incomplete math test and a database failure on its second answer write
    When the student submits a valid math test
    Then the request fails and neither answers nor completion persist

  Scenario Outline: Generated math is grade-appropriate and solvable
    Given controlled randomness for grade <grade>
    When the student creates a real math test
    Then the requested number of questions uses grade-appropriate operations with correct answers

    Examples:
      | grade |
      | 2     |
      | 3     |
      | 4     |
      | 5     |
      | 7     |
      | 9     |

  Scenario Outline: Test creation falls back when the provider cannot supply content
    Given the provider returns <outcome> content
    When a student creates math word problems and a spelling test
    Then templates supply the full requested set of usable problems and words

    Examples:
      | outcome      |
      | unavailable  |
      | malformed    |
      | insufficient |

  Scenario: Provider-generated content is saved when usable
    Given the provider returns valid content
    When a student creates math word problems and a spelling test
    Then provider-generated questions and words are persisted

  Scenario: TTS returns MP3 or a controlled unavailable response
    Given a provider that can pronounce one spelling word but not another
    When the student requests pronunciations
    Then available audio is served as cacheable MP3 and unavailable audio returns 404
