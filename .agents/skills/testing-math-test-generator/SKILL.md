# Testing Math Test Generator

## Prerequisites
- Python 3.10+ with Poetry
- Node.js 18+ with npm
- Firefox ESR (Chrome may have GPU/sandbox issues on headless VMs — use `firefox-esr` from the `mozillateam/ppa` PPA on Ubuntu)

## Starting the App

### Backend
```bash
cd backend
poetry install
poetry run fastapi dev app/main.py --port 8000
```
Backend runs on http://localhost:8000. Verify with `curl http://localhost:8000/healthz`.

### Frontend
```bash
cd frontend
npm install
npm run dev
```
Frontend runs on http://localhost:3004 (configured in `vite.config.ts`).

## Key Test Flows

1. **Create a test**: Home → "Start a New Test" → fill Student Name, Age, Grade Level, Number of Questions → "Generate Test"
2. **Take a test**: Answer questions using number input, press Enter or click Next. Progress counter and navigation dots update in real time.
3. **Submit**: "Submit Test" button appears on the last question once all questions are answered.
4. **View results**: Score percentage with color coding, correct/incorrect answers shown per question.
5. **History**: Click "History" in header. Shows all tests with scores, expandable details, search by student name.
6. **Retake**: From results page or history, click "Retake Test" — generates fresh questions with same student/grade.
7. **Delete**: From history expanded view, click "Delete" with confirmation dialog.

## Testing Tips
- To verify scoring, intentionally answer one question wrong and confirm the score percentage matches (e.g., 4/5 = 80%).
- Grade 5+ should show addition, subtraction, and multiplication operations. Grades 1-2 show only addition/subtraction.
- The SQLite database is stored at `backend/math_tests.db` by default.
- Frontend `.env` file has `VITE_API_URL=http://localhost:8000`.

## Browser Notes
- Firefox ESR is the recommended browser for testing on headless Linux VMs.
- Install via: `sudo add-apt-repository -y ppa:mozillateam/ppa && sudo apt-get update && sudo apt-get install -y firefox-esr`
- Launch with: `DISPLAY=:0 firefox-esr http://localhost:3004`
- Maximize with: `DISPLAY=:0 wmctrl -r :ACTIVE: -b add,maximized_vert,maximized_horz` (install wmctrl if needed)

## Devin Secrets Needed
None — this app runs entirely locally with no external service dependencies.
