# Math Test Generator

A full-stack educational application that generates age and grade-appropriate math and spelling tests. Students can take interactive tests, submit answers, view detailed results, and retake tests to track their progress over time. Includes an admin module for managing student allowance earnings based on test performance, with weekly billing and payment tracking.

## Table of Contents

- [Features](#features)
- [Architecture Overview](#architecture-overview)
- [Tech Stack](#tech-stack)
- [Prerequisites](#prerequisites)
- [Getting Started](#getting-started)
- [Testing](#testing)
- [Usage](#usage)
- [API Endpoints](#api-endpoints)
- [Project Structure](#project-structure)
- [Configuration](#configuration)
- [Data Flow](#data-flow)
- [Grade Level Guide](#grade-level-guide)
- [Troubleshooting](#troubleshooting)
- [Contributing](#contributing)

## Features

### Math Module
- **Age & Grade-Based Problems** — Generates math problems (addition, subtraction, multiplication, division, algebra, word problems) appropriate for grades 1-12
- **Algebra Support** — Solve-for-x problems that scale by grade: one-step equations for grades 5-6, two-step equations for grades 7-8, and multi-step/distributive equations for grades 9-12
- **Word Problems** — Story-based math problems that wrap arithmetic in real-world contexts; powered by OpenAI (gpt-4o-mini) for creative variety or built-in templates as a fallback
- **Equation Field** — Word problems require students to write the equation (e.g. `3 + 5`) in addition to the numeric answer; equations are validated mathematically (not by string matching, so `5 + 3` and `3 + 5` are both accepted)
- **Test History** — Browse all past math tests with scores, dates, and detailed answer review
- **Delete Tests** — Remove any test from history with a confirmation dialog

### Spelling Module
- **Grade-Appropriate Words** — Spelling words generated via OpenAI or built-in word lists for grades 1-6 (grades 7-12 reuse grade 6 words)
- **Audio Playback** — Each spelling word has a "Play Word" button that generates pronunciation audio via OpenAI's text-to-speech (TTS) API
- **Hints** — Optional hints for each word that students can show/hide
- **Difficulty Levels** — Words are categorized as easy, medium, or hard
- **Spelling History** — Browse past spelling tests with scores and detailed word-by-word review
- **Delete Tests** — Remove any spelling test from history

### Shared Features
- **Take Tests** — Interactive test-taking UI with question/word navigation dots, progress tracking, and keyboard shortcuts (Enter to advance)
- **Submit & Score** — Submit answers and instantly see results with correct/incorrect color-coded feedback
- **Retake Tests** — Retake any previous test with freshly generated problems/words at the same difficulty
- **Search** — Filter test history by student name
- **Lightweight Storage** — SQLite database requires zero setup; created automatically on first run

### Allowance System
- **Allowance Tracking** — Students earn allowance based on test scores (100% = $1.00, 90% = $0.90, etc.) from both math and spelling tests combined into a single total
- **Student Widget** — Students can check their total allowance on the home page or see it after submitting any test
- **Admin Dashboard** — Password-protected admin area to view allowance earnings per student with per-test breakdowns showing test type (Math/Spelling) badges
- **Weekly Billing** — Auto-generated bills every 7 days (Monday-Sunday) per student
- **Payment Management** — Mark bills as paid/unpaid with full audit trail
- **Adjustments** — Add or subtract amounts from bills with optional notes; earned amounts and adjustments are tracked separately for transparency
- **Transaction History** — Every payment action is logged with timestamps

## Architecture Overview

The application follows a standard three-tier architecture:

```
+---------------------------------------------------------+
|                    Frontend (React)                      |
|              http://localhost:3004                        |
|                                                          |
|  +----------+ +----------+ +----------+ +----------+    |
|  |   Math   | | Spelling | |  Admin   | |Allowance |    |
|  |  Module  | |  Module  | |  Login   | |Dashboard |    |
|  +----+-----+ +----+-----+ +----+-----+ +----+-----+    |
|       |             |            |             |         |
|       +-------------+------------+-------------+         |
|                         |                                |
|                    api.ts (HTTP client)                   |
+-------------------------+-------------------------------+
                          | HTTP/JSON
+-------------------------+-------------------------------+
|                   Backend (FastAPI)                       |
|              http://localhost:8000                        |
|                                                          |
|  +--------------------------------------------------+   |
|  |              main.py (API Routes)                 |   |
|  |  /api/tests  /api/spelling  /api/admin  /healthz  |   |
|  +------+------------------+--------------+----------+   |
|         |                  |              |               |
|  +------+--+     +---------+--+     +-----+-----+       |
|  |  math_  |     | spelling_  |     |  auth.py  |       |
|  |generator|     | generator  |     | (JWT/     |       |
|  |  .py    |     |   .py      |     |  bcrypt)  |       |
|  +------+--+     +--------+---+     +-----------+       |
|         |                  |                              |
|         +--------+---------+                              |
|                  |                                        |
|  +---------------+--------+     +--------------------+   |
|  |  openai_client.py      |     |   database.py      |   |
|  |  (Word problems,       |     |   (SQLite + WAL)   |   |
|  |   Spelling words,      |     |                    |   |
|  |   TTS audio)           |     |                    |   |
|  +---------------+--------+     +---------+----------+   |
+------------------+-------------------------+--------------+
                   |                         |
           +-------+-------+         +------+--------+
           |  OpenAI API   |         |  SQLite DB    |
           |  (optional)   |         | math_tests.db |
           +---------------+         +---------------+
```

### Key Design Decisions
- **No ORM** — Direct SQLite queries for simplicity and transparency
- **WAL Mode** — SQLite uses Write-Ahead Logging for better concurrent read performance
- **Lazy Bill Generation** — Allowance bills are created on first API request for a billing period, not via a background scheduler
- **Thread Pool for OpenAI** — AI calls run in `asyncio.to_thread()` to avoid blocking the FastAPI event loop
- **Graceful Fallback** — All OpenAI features work without an API key via built-in templates/word lists

## Tech Stack

| Layer      | Technology                              |
| ---------- | --------------------------------------- |
| Frontend   | React 19, TypeScript, Vite, Tailwind CSS |
| Backend    | Python 3.12, FastAPI                    |
| Database   | SQLite (WAL mode)                       |
| Icons      | Lucide React                            |
| AI (opt.)  | OpenAI gpt-4o-mini (word problems, spelling words, TTS audio) |
| Auth       | bcrypt (password hashing), PyJWT (JWT tokens) |

## Prerequisites

Make sure you have the following installed:

- **Python 3.12+** — [Download](https://www.python.org/downloads/)
- **Poetry** (Python package manager) — [Install](https://python-poetry.org/docs/#installation)
  ```bash
  curl -sSL https://install.python-poetry.org | python3 -
  ```
- **Node.js 20.19+ (20.x), 22.13+ (22.x), or 24+** and **npm** — [Download](https://nodejs.org/)

## Getting Started

### 1. Clone the Repository

```bash
git clone https://github.com/cmangone8520/math-test-generator.git
cd math-test-generator
```

### 2. Start the Backend

```bash
cd backend

# Install Python dependencies
poetry install

# Start the development server (runs on http://localhost:8000)
poetry run fastapi dev app/main.py
```

The backend API will be available at **http://localhost:8000**. You can view the interactive API docs at **http://localhost:8000/docs**.

The SQLite database (`math_tests.db`) is created automatically on first run — no database setup required.

### 3. Start the Frontend

Open a **new terminal** window/tab:

```bash
cd frontend

# Install Node.js dependencies
npm install

# Start the development server (runs on http://localhost:3004)
npm run dev
```

### 4. Open the App

Navigate to **http://localhost:3004** in your browser. You're ready to go!

### 5. (Optional) Configure OpenAI

To enable AI-generated word problems, spelling words, and audio playback:

```bash
cp backend/.env.example backend/.env
# Edit backend/.env and add your OPENAI_API_KEY
```

See the [Configuration](#configuration) section for details.

## Testing

Run the backend behavior tests and branch coverage report with Python 3.12 and Poetry:

```bash
cd backend
poetry install --with dev
poetry run pytest --cov=app --cov-branch --cov-report=term
```

The Gherkin scenarios in `backend/tests/features/` exercise FastAPI with temporary SQLite databases and mocked OpenAI responses. No API key or running server is needed.

From the repository root, run the frontend checks with Node.js 22:

```bash
cd frontend
npm ci
npm run lint
npm test
npm run build
```

GitHub Actions runs both sets of checks on pull requests and pushes to `main`.

## Usage

### Creating a Math Test

1. Click **"Math Test"** on the home page (or **"Math"** in the header)
2. Enter the student's name, age, grade level, and number of questions
3. Click **"Generate Test"**

### Creating a Spelling Test

1. Click **"Spelling Test"** on the home page (or **"Spelling"** in the header)
2. Enter the student's name, age, grade level, and number of words
3. Click **"Generate Spelling Test"**

### Taking a Math Test

1. Answer each question by typing your answer in the input field
2. For word problems, also write the equation (e.g. `3 + 5`) in the equation field
3. For algebra problems, solve for x and enter the value
4. Use the **Previous/Next** buttons or click the numbered dots to navigate between questions
5. Press **Enter** to move to the next question automatically
6. Once all questions are answered, click **"Submit Test"**

### Taking a Spelling Test

1. Click **"Play Word"** to hear the word pronounced via OpenAI TTS
2. Optionally click **"Show Hint"** for a definition/clue
3. Type your spelling in the input field
4. Press **Enter** to advance to the next word
5. Once all words are answered, click **"Submit Test"**

### Viewing Results

After submitting, you'll see:
- Overall score and percentage with color-coded grade feedback
- Each question/word marked as correct (green) or incorrect (red)
- The correct answer for any wrong answers
- For word problems: equation feedback (green if correct, red with correct equation shown)
- **Allowance widget** showing total earnings and per-test breakdown

### Retaking a Test

- From the **results page**, click **"Retake Test"** to generate a new test with the same settings
- From **Test History**, expand any test and click **"Retake"**

### Browsing History

1. Click **"Math History"** or **"Spelling History"** in the header
2. Use the search bar to filter by student name
3. Click any test to expand and see question-by-question details
4. Use **View Results**, **Retake**, or **Delete** buttons as needed

### Checking Allowance (Student)

1. On the home page, enter your name in the **"My Allowance"** section
2. Click **"Check"** to see your total allowance earned across all tests
3. The allowance widget also appears automatically after submitting any test

### Admin Dashboard

1. Click **"Admin"** in the header
2. On first use, create an admin account (username + password, min 6 characters) using the one-time setup code printed in the backend console
3. On subsequent visits, log in with your credentials
4. **Allowance Overview** tab: view total allowance, test count, and per-student breakdowns
5. **Weekly Bills** tab: manage weekly billing periods

### Managing Bills (Admin)

1. Navigate to **Admin > Weekly Bills**
2. Bills are auto-generated for each Monday-Sunday period when students complete tests
3. Use **Previous/Next** arrows to navigate between weeks
4. Click **"Pay"** to mark a bill as paid (records a payment transaction)
5. Click **"Undo"** to reverse a payment
6. Click **"Adjust"** to add or subtract amounts with optional notes
7. Click the chevron to expand transaction history for any bill
8. Toggle **"All History"** to view bills across all time periods

## API Endpoints

### Math Tests

| Method | Endpoint                       | Description                                    |
| ------ | ------------------------------ | ---------------------------------------------- |
| POST   | `/api/tests`                   | Create a new math test with generated problems |
| GET    | `/api/tests`                   | List all tests (optional `?student_name=` filter) |
| GET    | `/api/tests/{id}`              | Get a specific test with all questions          |
| POST   | `/api/tests/{id}/submit`       | Submit answers and get scored results           |
| POST   | `/api/tests/{id}/retake`       | Create a new test with same parameters          |
| DELETE | `/api/tests/{id}`              | Delete a test and all its questions             |

### Spelling Tests

| Method | Endpoint                            | Description                                     |
| ------ | ----------------------------------- | ----------------------------------------------- |
| POST   | `/api/spelling/tests`               | Create a new spelling test with generated words  |
| GET    | `/api/spelling/tests`               | List all spelling tests (optional `?student_name=` filter) |
| GET    | `/api/spelling/tests/{id}`          | Get a specific spelling test with all words      |
| POST   | `/api/spelling/tests/{id}/submit`   | Submit answers and get scored results            |
| POST   | `/api/spelling/tests/{id}/retake`   | Create a new test with same parameters           |
| DELETE | `/api/spelling/tests/{id}`          | Delete a spelling test and all its words         |
| GET    | `/api/spelling/words/{word_id}/tts` | Get MP3 audio pronunciation of a stored spelling word (via OpenAI TTS, cached on disk) |

### Admin & Authentication

| Method | Endpoint                | Description                                          |
| ------ | ----------------------- | ---------------------------------------------------- |
| GET    | `/api/admin/status`     | Check if admin account exists                        |
| POST   | `/api/admin/setup`      | Create admin account (first time only)               |
| POST   | `/api/admin/login`      | Admin login (returns JWT token)                      |
| GET    | `/api/admin/verify`     | Verify admin JWT token is still valid                |

### Allowance

| Method | Endpoint                               | Description                                          |
| ------ | -------------------------------------- | ---------------------------------------------------- |
| GET    | `/api/admin/allowance`                 | Get allowance summary for all students (admin-only, optional `?student_name=` filter) |
| GET    | `/api/student/allowance/{student_name}` | Get allowance for a specific student (public, no auth required) |

### Billing (Admin-only)

| Method | Endpoint                              | Description                                          |
| ------ | ------------------------------------- | ---------------------------------------------------- |
| GET    | `/api/admin/bills`                    | Get bills for current period (optional `?period_start=&period_end=&student_name=` filters) |
| GET    | `/api/admin/bills/history`            | Get all historical bills across all periods          |
| POST   | `/api/admin/bills/{id}/pay`           | Mark a bill as paid                                  |
| POST   | `/api/admin/bills/{id}/unpay`         | Undo payment on a bill                               |
| POST   | `/api/admin/bills/{id}/adjust`        | Add or subtract an amount from a bill                |

### System

| Method | Endpoint   | Description   |
| ------ | ---------- | ------------- |
| GET    | `/healthz` | Health check  |

## Project Structure

```
math-test-generator/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py              # FastAPI app, all API route handlers, business logic
│   │   ├── database.py          # SQLite connection management, schema initialization
│   │   ├── models.py            # Pydantic request/response models for all endpoints
│   │   ├── math_generator.py    # Math problem generation (arithmetic, algebra, word problems)
│   │   ├── spelling_generator.py # Spelling word generation with grade-level word lists
│   │   ├── openai_client.py     # OpenAI integration (word problems, spelling words, TTS audio)
│   │   └── auth.py              # Admin authentication (bcrypt password hashing, JWT tokens)
│   ├── .env.example             # Environment variable template (OPENAI_API_KEY, JWT_SECRET_KEY)
│   ├── pyproject.toml           # Python dependencies (Poetry)
│   └── poetry.lock
├── frontend/
│   ├── src/
│   │   ├── App.tsx              # Root component: routing, navigation, state management
│   │   ├── api.ts               # TypeScript API client with all endpoint functions
│   │   └── components/
│   │       ├── CreateTest.tsx          # Math test creation form
│   │       ├── TakeTest.tsx            # Math test-taking interface with equation input
│   │       ├── TestResults.tsx         # Math score display and answer review
│   │       ├── TestHistory.tsx         # Math test history browser with search/delete
│   │       ├── CreateSpellingTest.tsx  # Spelling test creation form
│   │       ├── TakeSpellingTest.tsx    # Spelling test interface with audio playback
│   │       ├── SpellingResults.tsx     # Spelling score display and word review
│   │       ├── SpellingHistory.tsx     # Spelling test history browser with search/delete
│   │       ├── AdminLogin.tsx          # Admin login and first-time setup form
│   │       ├── AllowanceDashboard.tsx  # Admin allowance overview with student breakdowns
│   │       ├── AllowanceBilling.tsx    # Weekly bill management (pay, adjust, history)
│   │       └── AllowanceWidget.tsx     # Student-facing allowance summary (expandable)
│   ├── package.json
│   ├── vite.config.ts           # Vite config (port 3004)
│   └── .env                     # Frontend env (VITE_API_URL)
├── docs/
│   └── ARCHITECTURE.md          # Data flow and architecture diagrams
└── README.md
```

## Configuration

### Frontend API URL

The frontend connects to the backend via the `VITE_API_URL` environment variable. By default it's set to `http://localhost:8000` in `frontend/.env`:

```env
VITE_API_URL=http://localhost:8000
```

### OpenAI Integration (Optional)

OpenAI powers three features: creative word problems, grade-appropriate spelling words, and text-to-speech audio. To enable:

1. Copy the example env file:
   ```bash
   cp backend/.env.example backend/.env
   ```
2. Edit `backend/.env` and add your OpenAI API key:
   ```env
   OPENAI_API_KEY=sk-your-key-here
   ```
3. Restart the backend.

All OpenAI calls share one limiter: `OPENAI_MAX_CALLS_PER_MINUTE` (default 60) and `OPENAI_MAX_CALLS_PER_DAY` (default 1000). Requests over a cap get HTTP 429. TTS audio is cached in `backend/tts_cache/`, so replaying a word costs nothing.

If the key is not set or the API is unreachable, the app automatically falls back to built-in templates and word lists — no configuration required for basic usage.

> **Security:** The `.env` file is gitignored and the API key is only used server-side. It is never exposed to the frontend.

### Admin & Allowance

The app includes an admin area for tracking student allowance earnings:

1. Click **"Admin"** in the header
2. On first use, create an admin account (username + password, min 6 characters) using the one-time setup code printed in the backend console
3. On subsequent visits, log in with your credentials
4. The dashboard shows each student's total allowance earned and per-test breakdown

**Allowance formula:** `allowance = (score / total_questions) * $1.00`
- 100% correct = $1.00
- 90% correct = $0.90
- 50% correct = $0.50

Both math and spelling tests contribute to a single combined allowance total per student.

Admin passwords are hashed with bcrypt. Sessions use JWT tokens (24-hour expiry) stored in the browser's localStorage.

If `JWT_SECRET_KEY` is not set, a random secret is generated on first run and stored in the gitignored `backend/.jwt_secret`. To set your own (at least 32 characters; placeholder values are refused), add it to `backend/.env`:
```env
JWT_SECRET_KEY=<output of: python -c "import secrets; print(secrets.token_urlsafe(48))">
```

The API only accepts browser requests from `http://localhost:3004` and `http://127.0.0.1:3004` (both `npm run dev` and `npm run preview` use port 3004) plus its own `/docs` page, and only `Host` headers of `localhost` or `127.0.0.1`. Override with comma-separated `ALLOWED_ORIGINS` / `ALLOWED_HOSTS` environment variables if you serve the frontend elsewhere.

### Database Location

By default, the SQLite database is created at `backend/math_tests.db`. You can change this by setting the `DATABASE_PATH` environment variable:

```bash
DATABASE_PATH=/path/to/your/database.db poetry run fastapi dev app/main.py
```

## Data Flow

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for detailed data flow and architecture diagrams.

### Request Lifecycle (Example: Submitting a Math Test)

```
1. Student clicks "Submit Test" in the browser
2. TakeTest component calls submitTest() in api.ts
3. api.ts sends POST /api/tests/{id}/submit with JSON body { answers: [...] }
4. FastAPI routes to submit_test() in main.py
5. main.py opens a database connection via get_db()
6. For each answer:
   a. Fetches the question from the database
   b. Compares student_answer to correct_answer (numeric, within 0.01 tolerance)
   c. If word problem with equation: evaluates student equation vs correct equation
   d. Updates the question row with student_answer, is_correct, equation feedback
7. Updates the test row with final score and completed_at timestamp
8. Returns the full TestResponse with all questions and results
9. Frontend navigates to TestResults, which renders score + review + AllowanceWidget
```

### Database Schema

The SQLite database contains the following tables:

| Table                    | Purpose                                                |
| ------------------------ | ------------------------------------------------------ |
| `tests`                  | Math test metadata (student, grade, score, timestamps) |
| `questions`              | Individual math questions with answers and feedback    |
| `spelling_tests`         | Spelling test metadata (student, grade, score)         |
| `spelling_words`         | Individual spelling words with answers and feedback    |
| `admins`                 | Admin accounts (username + bcrypt password hash)       |
| `allowance_bills`        | Weekly billing records per student                     |
| `allowance_transactions` | Audit log of all payment/adjustment actions            |

## Grade Level Guide

### Math Operations by Grade

| Grade | Operations                              | Algebra Types                                | Word Problems | Difficulty  |
| ----- | --------------------------------------- | -------------------------------------------- | ------------- | ----------- |
| 1-2   | Addition, Subtraction                   | --                                           | Add, Subtract | Easy        |
| 3-4   | Addition, Subtraction, Multiplication   | --                                           | Add, Sub, Mult | Easy-Medium |
| 5-6   | All four operations + Algebra           | x + a = b, ax = b                            | All four ops  | Medium      |
| 7-8   | All four operations + Algebra           | One-step + two-step (ax + b = c)             | All four ops  | Medium-Hard |
| 9-12  | All four operations + Algebra           | Two-step, variables both sides, distributive | All four ops  | Hard        |

### Spelling Words by Grade

| Grade | Difficulty Mix        | Example Words                                          |
| ----- | --------------------- | ------------------------------------------------------ |
| 1     | Easy-Hard             | cat, dog, sun, fish, tree, blue                        |
| 2     | Easy-Hard             | about, water, happy, night, laugh, friend              |
| 3     | Easy-Hard             | because, animal, family, island, thought, believe      |
| 4     | Easy-Hard             | calendar, remember, important, beautiful, knowledge    |
| 5     | Medium-Hard           | accomplish, community, environment, necessary, vocabulary |
| 6+    | Medium-Hard           | accommodate, conscience, exaggerate, guarantee, rhythm |

When OpenAI is configured, words are generated dynamically based on grade level for more variety.

## Troubleshooting

### "Audio not available. Check OpenAI API key."
- Verify `OPENAI_API_KEY` is set in `backend/.env`
- Check that your OpenAI account has available credits at https://platform.openai.com/usage
- Look at the backend terminal output for specific error messages
- Audio playback requires a valid OpenAI API key; there is no template fallback for TTS

### "Failed to create test" / "Failed to connect to server"
- Ensure the backend is running on port 8000: `poetry run fastapi dev app/main.py`
- Check the backend terminal for error messages
- Verify `VITE_API_URL` in `frontend/.env` points to `http://localhost:8000`

### "No module named 'openai'" (or other import errors)
- Run `poetry install` in the `backend/` directory to install all dependencies
- Make sure you're using Python 3.12+

### Word problems look templated / not creative
- OpenAI is not configured or the API key is invalid
- Set a valid key in `backend/.env` and restart the backend
- Template-based word problems are a valid fallback and still work correctly

### Database errors after updating
- The app includes automatic schema migration (ALTER TABLE) for new columns
- Your existing data is preserved across updates
- Only deleting `backend/math_tests.db` will erase history

### How to update without losing test history

```bash
# 1. Stop both servers (Ctrl+C in each terminal)
# 2. Pull the latest code
git pull origin main
# 3. Reinstall dependencies
cd backend && poetry install
cd ../frontend && npm install
# 4. Restart both servers
```

Your `math_tests.db` file is in `.gitignore` and will never be affected by `git pull`.

## Contributing

### Development Setup

1. Fork and clone the repository
2. Follow the [Getting Started](#getting-started) instructions
3. The backend runs with auto-reload enabled (`fastapi dev` mode)
4. The frontend runs with Vite's HMR (Hot Module Replacement)

### Code Style

- **Backend:** Python with type hints, Pydantic models for validation, docstrings on all public functions
- **Frontend:** TypeScript with React functional components, Tailwind CSS for styling
- **Database:** Raw SQL queries (no ORM), parameterized to prevent SQL injection

### Adding New Features

1. **Backend:** Add route handler in `main.py`, add Pydantic models in `models.py`, add any new tables in `database.py`
2. **Frontend:** Add API function in `api.ts`, create component in `components/`, wire into `App.tsx` routing
3. Update this README with any new endpoints or usage instructions

### Running Checks

```bash
# Frontend lint
cd frontend && npm run lint

# Frontend type check
cd frontend && npx tsc --noEmit

# Frontend production build
cd frontend && npm run build

# Backend (start and verify no import errors)
cd backend && poetry run fastapi dev app/main.py
```
