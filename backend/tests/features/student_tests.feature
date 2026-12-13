Feature: Student math and spelling tests

  Scenario: Math attempt lifecycle
    Given a fixed problem set and a valid math test request
    When the student completes, finds, retakes and deletes the math test
    Then history reflects the score and only the deleted attempt is unavailable

  Scenario Outline: Equation feedback is separate from the numeric grade
    Given a math word problem with equation 3*4
    When the student submits the right number with "<equation>"
    Then equation feedback is "<feedback>" and the numeric score stays correct

    Examples:
      | equation | feedback  |
      | 4 × 3    | correct   |
      | 12/0     | incorrect |

  Scenario Outline: Invalid submissions cannot change an attempt
    Given two incomplete <subject> tests
    When the student sends duplicate, foreign, and excessive answers
    Then invalid submissions leave the attempt unchanged and completion prevents resubmission

    Examples:
      | subject  |
      | math     |
      | spelling |

  Scenario: Spelling answers are trimmed and compared case-insensitively
    Given a fixed spelling list and a valid spelling test request
    When the student submits mixed-case, padded, and misspelled answers and retakes the test
    Then persisted spelling results show the correct score and a distinct incomplete retake

  Scenario Outline: Test creation validates request limits
    Given an empty application database
    When a <subject> create request uses an out-of-range question count
    Then the API returns a validation error without creating a test

    Examples:
      | subject  |
      | math     |
      | spelling |
