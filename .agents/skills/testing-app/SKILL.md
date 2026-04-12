# Testing the Math Test Generator

## Starting the App

```bash
# Terminal 1 - Backend
cd backend && poetry run fastapi dev app/main.py --port 8000

# Terminal 2 - Frontend
cd frontend && npm run dev
```

Frontend: http://localhost:3004
Backend: http://localhost:8000

## Fresh Database

Delete `backend/math_tests.db` before testing for a clean state.

## Question Types by Grade

- **Grades 1-4**: addition, subtraction, multiplication, division, word_problem
- **Grades 5+**: adds algebra (one-step, two-step, variables both sides, distributive)
- **Word problems**: have equation input field ("Write the equation:") + numeric answer
- **Algebra**: shows "Solve for x:" label and "x =" prefix
- Questions are randomly selected — use 10+ questions to get good coverage of types

## Word Problem Equation Field

- Equation input only appears for `word_problem` operation type with `correct_equation` set
- Equation validation normalizes operators: `×`, `x`, `*` all treated as multiplication; `÷`, `/` both treated as division
- Equation correctness is feedback only — does not affect the test score
- Results page: correct equation = green text, wrong equation = red text with arrow to correct equation

## Admin Dashboard

- Click "Admin" in header nav
- First visit: create admin account (username + password)
- Dashboard shows allowance per student (score% = $amount, e.g. 80% = $0.80)

## API Endpoints (useful for test data inspection)

```bash
# Get test details with all questions and answers
curl http://localhost:8000/api/tests/{test_id}

# Get student allowance
curl http://localhost:8000/api/student/allowance/{student_name}
```

## OpenAI Integration

- Set `OPENAI_API_KEY` in `backend/.env` for AI-generated word problems
- Without API key, falls back to built-in templates (16 templates across 4 operations)
- Template-based word problems always generate an equation; OpenAI may omit it gracefully
# Testing the Math Test Generator App

## Starting the App

```bash
# Terminal 1 - Backend (FastAPI + SQLite)
cd backend && poetry run fastapi dev app/main.py
# Runs on http://localhost:8000

# Terminal 2 - Frontend (Vite + React)
cd frontend && npm run dev
# Runs on http://localhost:3004
```

## Database

- SQLite database at `backend/math_tests.db`
- Auto-created on first backend startup
- To clear test data: `python3 -c "import sqlite3; conn = sqlite3.connect('backend/math_tests.db'); conn.execute('DELETE FROM tests'); conn.commit()"`

## Test Flows

### Creating and Taking a Test
1. Click "Start a New Test" on the home page
2. Fill in: Student Name, Age, Grade Level, Number of Questions
3. Click "Generate Test"
4. Answer each question and click "Next" (last question shows "Submit Test")
5. Results page shows score percentage, correct/incorrect answers

### Allowance Widget (Student-Facing)
- Shows on the test results page after submitting a test
- Also accessible from home page via "My Allowance" section (type student name, click "Check")
- Calculation: percentage / 100 = dollar amount (e.g., 80% = $0.80)
- Widget is expandable — click to see per-test breakdown with color-coded badges
- Returns nothing (graceful empty state) if no tests found for the student name
- Student name matching is exact/case-sensitive

### Admin Dashboard
- Click "Admin" in the header nav
- First visit: creates admin account (username + password)
- Subsequent visits: login with existing credentials
- Dashboard shows total allowance, per-student summaries, expandable per-test breakdowns
- JWT tokens stored in localStorage (24-hour expiry)
- API endpoint `GET /api/admin/allowance` requires auth header

## Key URLs
- Frontend: http://localhost:3004
- Backend API docs: http://localhost:8000/docs
- Student allowance API (public): `GET /api/student/allowance/{student_name}`
- Admin allowance API (auth required): `GET /api/admin/allowance`

## Lint & Build
```bash
# Frontend lint
cd frontend && npx eslint src/

# Frontend build (includes TypeScript check)
cd frontend && npm run build
```
