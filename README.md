# Math Test Generator

A full-stack application that generates age and grade-appropriate math problems. Students can take timed tests, submit answers, view detailed results, and retake tests to track their progress over time.

## Features

- **Age & Grade-Based Problems** — Generates math problems (addition, subtraction, multiplication, division, algebra, word problems) appropriate for grades 1–12
- **Algebra Support** — Solve-for-x problems that scale by grade: one-step equations for grades 5–6, two-step equations for grades 7–8, and multi-step/distributive equations for grades 9–12
- **Word Problems** — Story-based math problems that wrap arithmetic in real-world contexts; powered by OpenAI for creative variety or built-in templates as a fallback
- **Take Tests** — Interactive test-taking UI with question navigation and progress tracking
- **Submit & Score** — Submit answers and instantly see results with correct/incorrect feedback
- **Test History** — Browse all past tests with scores, dates, and detailed answer review
- **Retake Tests** — Retake any previous test with freshly generated problems at the same difficulty
- **Search** — Filter test history by student name
- **Allowance Tracking** — Students earn allowance based on test scores (100% = $1.00, 90% = $0.90, etc.)
- **Admin Dashboard** — Password-protected admin area to view allowance earnings per student
- **Lightweight Storage** — SQLite database requires zero setup

## Tech Stack

| Layer    | Technology                       |
| -------- | -------------------------------- |
| Frontend | React 18, TypeScript, Vite, Tailwind CSS |
| Backend  | Python 3.12, FastAPI             |
| Database | SQLite                           |
| Icons    | Lucide React                     |

## Prerequisites

Make sure you have the following installed:

- **Python 3.12+** — [Download](https://www.python.org/downloads/)
- **Poetry** (Python package manager) — [Install](https://python-poetry.org/docs/#installation)
  ```bash
  curl -sSL https://install.python-poetry.org | python3 -
  ```
- **Node.js 18+** and **npm** — [Download](https://nodejs.org/)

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

## Usage

### Creating a Test

1. Click **"Start a New Test"** on the home page (or **"New Test"** in the header)
2. Enter the student's name, age, grade level, and number of questions
3. Click **"Generate Test"**

### Taking a Test

1. Answer each question by typing your answer in the input field
2. Use the **Previous/Next** buttons or click the numbered dots to navigate between questions
3. Press **Enter** to move to the next question automatically
4. Once all questions are answered, click **"Submit Test"**

### Viewing Results

After submitting, you'll see:
- Overall score and percentage
- Each question marked as correct or incorrect
- The correct answer for any wrong answers

### Retaking a Test

- From the **results page**, click **"Retake Test"** to generate a new test with the same settings
- From **Test History**, expand any test and click **"Retake"**

### Browsing History

1. Click **"History"** in the header
2. Use the search bar to filter by student name
3. Click any test to expand and see question-by-question details

## API Endpoints

| Method | Endpoint                       | Description                        |
| ------ | ------------------------------ | ---------------------------------- |
| GET    | `/healthz`                     | Health check                       |
| POST   | `/api/tests`                   | Create a new test                  |
| GET    | `/api/tests`                   | List all tests (optional `?student_name=` filter) |
| GET    | `/api/tests/{id}`              | Get a specific test with questions |
| POST   | `/api/tests/{id}/submit`       | Submit answers for a test          |
| POST   | `/api/tests/{id}/retake`       | Create a new test with same params |
| DELETE | `/api/tests/{id}`              | Delete a test                      |
| GET    | `/api/admin/status`            | Check if admin account exists      |
| POST   | `/api/admin/setup`             | Create admin account (first time)  |
| POST   | `/api/admin/login`             | Admin login (returns JWT)          |
| GET    | `/api/admin/verify`            | Verify admin JWT token             |
| GET    | `/api/admin/allowance`         | Get allowance summary (admin-only, optional `?student_name=` filter) |

## Project Structure

```
math-test-generator/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py            # FastAPI app & API routes
│   │   ├── database.py        # SQLite database setup
│   │   ├── models.py          # Pydantic request/response models
│   │   ├── math_generator.py  # Math problem generation logic
│   │   ├── openai_client.py   # OpenAI integration for word problems
│   │   └── auth.py            # Admin authentication (bcrypt + JWT)
│   ├── .env.example           # Environment variable template
│   ├── pyproject.toml
│   └── poetry.lock
├── frontend/
│   ├── src/
│   │   ├── App.tsx             # Main app with routing
│   │   ├── api.ts              # API client
│   │   └── components/
│   │       ├── CreateTest.tsx          # Test creation form
│   │       ├── TakeTest.tsx            # Test-taking interface
│   │       ├── TestResults.tsx         # Score & answer review
│   │       ├── TestHistory.tsx         # Historical test browser
│   │       ├── AdminLogin.tsx          # Admin login / setup form
│   │       └── AllowanceDashboard.tsx  # Allowance earnings dashboard
│   ├── package.json
│   └── .env                    # API URL configuration
└── README.md
```

## Configuration

### Frontend API URL

The frontend connects to the backend via the `VITE_API_URL` environment variable. By default it's set to `http://localhost:8000` in `frontend/.env`:

```env
VITE_API_URL=http://localhost:8000
```

### OpenAI Word Problems (Optional)

Word problems can be generated by OpenAI for more creative, varied content. To enable this:

1. Copy the example env file:
   ```bash
   cp backend/.env.example backend/.env
   ```
2. Edit `backend/.env` and add your OpenAI API key:
   ```env
   OPENAI_API_KEY=sk-your-key-here
   ```
3. Restart the backend.

If the key is not set or the API is unreachable, the app automatically falls back to built-in word problem templates — no configuration required for basic usage.

> **Security:** The `.env` file is gitignored and the API key is only used server-side. It is never exposed to the frontend.

### Admin & Allowance

The app includes an admin area for tracking student allowance earnings:

1. Click **"Admin"** in the header
2. On first use, create an admin account (username + password, min 6 characters)
3. On subsequent visits, log in with your credentials
4. The dashboard shows each student's total allowance earned and per-test breakdown

**Allowance formula:** `allowance = (score / total_questions) * $1.00`
- 100% correct = $1.00
- 90% correct = $0.90
- 50% correct = $0.50

Admin passwords are hashed with bcrypt. Sessions use JWT tokens (24-hour expiry) stored in the browser's localStorage.

You can optionally set a custom JWT secret in `backend/.env`:
```env
JWT_SECRET_KEY=your-custom-secret-here
```

### Database Location

By default, the SQLite database is created at `backend/math_tests.db`. You can change this by setting the `DATABASE_PATH` environment variable:

```bash
DATABASE_PATH=/path/to/your/database.db poetry run fastapi dev app/main.py
```

## Grade Level Guide

| Grade | Operations                              | Algebra Types                        | Word Problems | Difficulty |
| ----- | --------------------------------------- | ------------------------------------ | ------------- | ---------- |
| 1–2   | Addition, Subtraction                   | —                                    | Add, Subtract | Easy       |
| 3–4   | Addition, Subtraction, Multiplication   | —                                    | Add, Sub, Mult | Easy–Medium |
| 5–6   | All four operations + Algebra           | x + a = b, ax = b                    | All four ops  | Medium     |
| 7–8   | All four operations + Algebra           | One-step + two-step (ax + b = c)     | All four ops  | Medium–Hard |
| 9–12  | All four operations + Algebra           | Two-step, variables both sides, distributive | All four ops  | Hard       |
