# Architecture & Data Flow

This document describes the architecture, data flow, and component relationships of the Math Test Generator application.

## System Architecture

```
+------------------------------------------------------------------+
|                        CLIENT (Browser)                           |
|                                                                   |
|  +------------------+  +------------------+  +----------------+  |
|  |   Math Module    |  | Spelling Module  |  | Admin Module   |  |
|  |                  |  |                  |  |                |  |
|  | - CreateTest     |  | - CreateSpelling |  | - AdminLogin   |  |
|  | - TakeTest       |  | - TakeSpelling   |  | - Allowance    |  |
|  | - TestResults    |  | - SpellingResults|  |   Dashboard    |  |
|  | - TestHistory    |  | - SpellingHistory|  | - Allowance    |  |
|  |                  |  |                  |  |   Billing      |  |
|  +--------+---------+  +--------+---------+  +-------+--------+  |
|           |                      |                    |           |
|           +----------------------+--------------------+           |
|                                  |                                |
|                          api.ts (HTTP Client)                     |
|                    Centralized fetch() wrapper                    |
+----------------------------------+-------------------------------+
                                   |
                          HTTP/JSON (REST API)
                                   |
+----------------------------------+-------------------------------+
|                     SERVER (FastAPI - Python)                     |
|                      http://localhost:8000                        |
|                                                                   |
|  +------------------------------------------------------------+ |
|  |                    main.py (API Router)                      | |
|  |                                                              | |
|  |  Math Endpoints         Spelling Endpoints    Admin Endpoints| |
|  |  POST /api/tests        POST /api/spelling/   GET  /api/    | |
|  |  GET  /api/tests          tests                 admin/status | |
|  |  GET  /api/tests/{id}   GET  /api/spelling/   POST /api/    | |
|  |  POST /api/tests/         tests                 admin/setup | |
|  |    {id}/submit          GET  /api/spelling/   POST /api/    | |
|  |  POST /api/tests/         tests/{id}            admin/login | |
|  |    {id}/retake          POST /api/spelling/   GET  /api/    | |
|  |  DELETE /api/tests/       tests/{id}/submit     admin/verify| |
|  |    {id}                 POST /api/spelling/                 | |
|  |                           tests/{id}/retake  Allowance      | |
|  |                         DELETE /api/spelling/ Endpoints     | |
|  |                           tests/{id}         GET  /api/     | |
|  |                         GET  /api/spelling/    admin/       | |
|  |                           tts/{word}           allowance    | |
|  |                                               GET  /api/    | |
|  |                                                 student/    | |
|  |                                                 allowance/  | |
|  |                                                 {name}      | |
|  |                                                              | |
|  |  Billing Endpoints                                           | |
|  |  GET  /api/admin/bills                                       | |
|  |  GET  /api/admin/bills/history                                | |
|  |  POST /api/admin/bills/{id}/pay                               | |
|  |  POST /api/admin/bills/{id}/unpay                             | |
|  |  POST /api/admin/bills/{id}/adjust                            | |
|  +------+------------------+-------------------+----------------+ |
|         |                  |                   |                  |
|  +------+------+   +------+--------+   +------+------+          |
|  | math_       |   | spelling_     |   |  auth.py    |          |
|  | generator   |   | generator     |   |             |          |
|  | .py         |   | .py           |   | - bcrypt    |          |
|  |             |   |               |   |   hashing   |          |
|  | - Arithmetic|   | - Grade-level |   | - JWT token |          |
|  | - Algebra   |   |   word lists  |   |   create/   |          |
|  | - Word      |   | - Difficulty  |   |   verify    |          |
|  |   problems  |   |   levels      |   | - require_  |          |
|  |             |   |               |   |   admin()   |          |
|  +------+------+   +------+--------+   |   dependency|          |
|         |                  |            +-------------+          |
|         +--------+---------+                                     |
|                  |                                                |
|  +---------------+--------------+   +-------------------------+  |
|  |    openai_client.py          |   |     database.py         |  |
|  |                              |   |                         |  |
|  | - generate_word_problem()    |   | - get_connection()      |  |
|  |   (gpt-4o-mini)             |   | - get_db() context mgr  |  |
|  | - generate_spelling_words()  |   | - init_db() schema      |  |
|  |   (gpt-4o-mini)             |   |   creation              |  |
|  | - generate_tts_audio()       |   | - SQLite WAL mode       |  |
|  |   (tts-1 / alloy voice)     |   | - Foreign keys enabled  |  |
|  | - Template fallback          |   |                         |  |
|  +---------------+--------------+   +------------+------------+  |
+------------------+-------------------------------+----------------+
                   |                               |
           +-------+-------+              +--------+--------+
           |  OpenAI API   |              |   SQLite DB     |
           |  (optional)   |              |  math_tests.db  |
           |               |              |                 |
           | - Chat        |              | Tables:         |
           |   completions |              | - tests         |
           | - Text-to-    |              | - questions     |
           |   speech      |              | - spelling_tests|
           +---------------+              | - spelling_words|
                                          | - admins        |
                                          | - allowance_    |
                                          |   bills         |
                                          | - allowance_    |
                                          |   transactions  |
                                          +-----------------+
```

## Data Flow Diagrams

### 1. Creating and Taking a Math Test

```
Student                    Frontend                   Backend                  Database
  |                          |                          |                        |
  |  Fill form (name,        |                          |                        |
  |  age, grade, count)      |                          |                        |
  | -----------------------> |                          |                        |
  |                          |  POST /api/tests         |                        |
  |                          | -----------------------> |                        |
  |                          |                          |  generate_problems()   |
  |                          |                          | ----+                  |
  |                          |                          |     | (may call        |
  |                          |                          |     |  OpenAI for      |
  |                          |                          |     |  word problems)  |
  |                          |                          | <---+                  |
  |                          |                          |                        |
  |                          |                          |  INSERT test           |
  |                          |                          | ---------------------> |
  |                          |                          |  INSERT questions      |
  |                          |                          | ---------------------> |
  |                          |                          |                        |
  |                          |  TestResponse (JSON)     |                        |
  |                          | <----------------------- |                        |
  |  Show test UI            |                          |                        |
  | <----------------------- |                          |                        |
  |                          |                          |                        |
  |  Answer questions        |                          |                        |
  | -----------------------> |                          |                        |
  |                          |  POST /api/tests/{id}/   |                        |
  |                          |  submit                  |                        |
  |                          | -----------------------> |                        |
  |                          |                          |  SELECT questions      |
  |                          |                          | ---------------------> |
  |                          |                          |  Compare answers       |
  |                          |                          | ----+                  |
  |                          |                          |     | Score each       |
  |                          |                          |     | question         |
  |                          |                          | <---+                  |
  |                          |                          |  UPDATE questions      |
  |                          |                          | ---------------------> |
  |                          |                          |  UPDATE test score     |
  |                          |                          | ---------------------> |
  |                          |                          |                        |
  |                          |  TestResponse + scores   |                        |
  |                          | <----------------------- |                        |
  |  Show results            |                          |                        |
  | <----------------------- |                          |                        |
```

### 2. Spelling Test with Audio

```
Student                    Frontend                   Backend              OpenAI API
  |                          |                          |                      |
  |  Create spelling test    |                          |                      |
  | -----------------------> |                          |                      |
  |                          |  POST /api/spelling/     |                      |
  |                          |  tests                   |                      |
  |                          | -----------------------> |                      |
  |                          |                          |  generate_spelling_  |
  |                          |                          |  words()             |
  |                          |                          | -------------------> |
  |                          |                          |  Word list + hints   |
  |                          |                          | <------------------- |
  |                          |                          |                      |
  |                          |  SpellingTestResponse    |                      |
  |                          | <----------------------- |                      |
  |  Show spelling test UI   |                          |                      |
  | <----------------------- |                          |                      |
  |                          |                          |                      |
  |  Click "Play Word"       |                          |                      |
  | -----------------------> |                          |                      |
  |                          |  GET /api/spelling/      |                      |
  |                          |  tts/{word}              |                      |
  |                          | -----------------------> |                      |
  |                          |                          |  generate_tts_audio()|
  |                          |                          | -------------------> |
  |                          |                          |  MP3 audio bytes     |
  |                          |                          | <------------------- |
  |                          |  audio/mpeg response     |                      |
  |                          | <----------------------- |                      |
  |  Play audio in browser   |                          |                      |
  | <----------------------- |                          |                      |
```

### 3. Allowance & Billing Flow

```
Admin                      Frontend                   Backend                  Database
  |                          |                          |                        |
  |  Login with credentials  |                          |                        |
  | -----------------------> |                          |                        |
  |                          |  POST /api/admin/login   |                        |
  |                          | -----------------------> |                        |
  |                          |                          |  Verify bcrypt hash    |
  |                          |                          | ---------------------> |
  |                          |                          |  Generate JWT          |
  |                          |  { token: "eyJ..." }     |                        |
  |                          | <----------------------- |                        |
  |                          |  Store in localStorage   |                        |
  |                          |                          |                        |
  |  View Weekly Bills       |                          |                        |
  | -----------------------> |                          |                        |
  |                          |  GET /api/admin/bills    |                        |
  |                          |  ?period_start=...       |                        |
  |                          |  Authorization: Bearer.. |                        |
  |                          | -----------------------> |                        |
  |                          |                          |  Verify JWT            |
  |                          |                          | ----+                  |
  |                          |                          | <---+                  |
  |                          |                          |                        |
  |                          |                          |  Query math tests      |
  |                          |                          | ---------------------> |
  |                          |                          |  Query spelling tests  |
  |                          |                          | ---------------------> |
  |                          |                          |                        |
  |                          |                          |  Check if bill exists  |
  |                          |                          | ---------------------> |
  |                          |                          |  If not: INSERT bill   |
  |                          |                          | ---------------------> |
  |                          |                          |                        |
  |                          |  AllowanceBillSummary[]  |                        |
  |                          | <----------------------- |                        |
  |  Show bills dashboard    |                          |                        |
  | <----------------------- |                          |                        |
  |                          |                          |                        |
  |  Click "Pay" on a bill   |                          |                        |
  | -----------------------> |                          |                        |
  |                          |  POST /api/admin/bills/  |                        |
  |                          |  {id}/pay                |                        |
  |                          | -----------------------> |                        |
  |                          |                          |  UPDATE bill is_paid   |
  |                          |                          | ---------------------> |
  |                          |                          |  INSERT transaction    |
  |                          |                          | ---------------------> |
  |                          |  Updated bill            |                        |
  |                          | <----------------------- |                        |
  |  Update UI               |                          |                        |
  | <----------------------- |                          |                        |
```

## Database Schema (Entity Relationship)

```
+------------------+       +-------------------+
|     tests        |       |    questions       |
+------------------+       +-------------------+
| id (PK)          |<------| id (PK)           |
| student_name     |  1:N  | test_id (FK)      |
| age              |       | question_text     |
| grade_level      |       | correct_answer    |
| num_questions    |       | student_answer    |
| score            |       | is_correct        |
| created_at       |       | operation         |
| completed_at     |       | equation          |
+------------------+       | student_equation  |
                            | equation_correct  |
                            +-------------------+

+------------------+       +-------------------+
|  spelling_tests  |       |  spelling_words   |
+------------------+       +-------------------+
| id (PK)          |<------| id (PK)           |
| student_name     |  1:N  | test_id (FK)      |
| age              |       | word              |
| grade_level      |       | hint              |
| num_words        |       | difficulty        |
| score            |       | student_answer    |
| created_at       |       | is_correct        |
| completed_at     |       +-------------------+
+------------------+

+------------------+
|     admins       |
+------------------+
| id (PK)          |
| username         |
| password_hash    |
| created_at       |
+------------------+

+------------------+       +------------------------+
| allowance_bills  |       | allowance_transactions |
+------------------+       +------------------------+
| id (PK)          |<------| id (PK)                |
| student_name     |  1:N  | bill_id (FK)           |
| period_start     |       | type                   |
| period_end       |       |   (payment/adjustment) |
| earned_amount    |       | amount                 |
| adjustment       |       | note                   |
| is_paid          |       | created_at             |
| paid_at          |       +------------------------+
| created_at       |
+------------------+
```

## Component Hierarchy (Frontend)

```
App.tsx (Root)
├── Navigation Header
│   ├── Home button
│   ├── Math button
│   ├── Math History button
│   ├── Spelling button
│   ├── Spelling History button
│   └── Admin button
│
├── Home View
│   ├── Math Test card -> CreateTest
│   ├── Spelling Test card -> CreateSpellingTest
│   └── My Allowance lookup -> AllowanceWidget
│
├── Math Flow
│   ├── CreateTest (form: name, age, grade, count)
│   ├── TakeTest (question display, answer input, equation input for word problems)
│   ├── TestResults (score, answer review, AllowanceWidget)
│   └── TestHistory (search, expand, retake, delete)
│
├── Spelling Flow
│   ├── CreateSpellingTest (form: name, age, grade, word count)
│   ├── TakeSpellingTest (audio playback, hint toggle, spelling input)
│   ├── SpellingResults (score, word review, AllowanceWidget)
│   └── SpellingHistory (search, expand, retake, delete)
│
└── Admin Flow
    ├── AdminLogin (setup / login form)
    ├── AllowanceDashboard (student overview, per-test breakdown)
    └── AllowanceBilling (weekly bills, pay/undo, adjust, transaction history)
```

## Key Algorithms

### Score Calculation
```
score = (correct_answers / total_questions) * 100
allowance = score_percentage / 100  (i.e., 100% = $1.00)
```

### Equation Validation (Word Problems)
1. Normalize the student's equation: replace `x`, `X`, `*` with `*`; replace `/` with `/`
2. Evaluate the normalized equation using Python's `eval()` with safety checks
3. Compare the result of the student's equation to the result of the correct equation
4. Both `3 + 5` and `5 + 3` are accepted if they evaluate to the same value

### Weekly Billing Period
1. Given a date, find the Monday of that week (period_start)
2. Period ends on Sunday (period_start + 6 days)
3. Query all math and spelling tests completed within the period for each student
4. Sum the allowance amounts (score/100 for each test)
5. If no bill exists for this student+period, create one (lazy generation)

### OpenAI Fallback Strategy
1. Try to initialize the OpenAI client using the API key from `.env`
2. If the client is available, use it for word problems / spelling words / TTS
3. If the API call fails or client is unavailable, fall back to built-in templates
4. Template fallback provides deterministic, pre-written content
