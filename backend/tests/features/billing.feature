Feature: Admin access and allowance billing

  Scenario: First setup and subsequent login
    Given an empty application database
    When the first admin sets up the account and logs in
    Then the token verifies and repeated setup and bad credentials are rejected

  Scenario Outline: Protected routes reject unauthorized requests
    Given an unpaid bill and a <token> admin token
    When administrative reads and bill mutations are attempted
    Then all requests return unauthorized without changing the ledger

    Examples:
      | token         |
      | missing       |
      | malformed     |
      | expired       |
      | deleted-admin |

  Scenario: Weekly billing includes only completed in-period work
    Given mixed math and spelling attempts across a week boundary
    When the current bill is generated twice
    Then only eligible earnings are billed once and summaries agree

  Scenario: Payment and reversal are recorded once
    Given an existing unpaid bill
    When an admin pays twice and reverses twice
    Then the ledger records one payment and one matching reversal

  Scenario: Adjustments cannot make a bill negative
    Given an existing unpaid bill
    When an admin increases and decreases the bill and tries to make it negative
    Then the accepted adjustments are recorded and the rejected adjustment changes nothing
