"""Main FastAPI application — all API route handlers and business logic.

This module defines every HTTP endpoint for the Math Test Generator:

- **Math tests**: create, submit, list, get, retake, delete
- **Spelling tests**: create, submit, list, get, retake, delete, TTS audio
- **Admin auth**: setup, login, verify
- **Allowance**: admin summary, student-facing widget
- **Billing**: weekly bill generation, pay/unpay, adjustments, history

All database access goes through :func:`app.database.get_db` (context manager).
OpenAI calls are dispatched via :func:`asyncio.to_thread` to avoid blocking
the FastAPI event loop.
"""

import asyncio
import os
import re as _re
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse, Response
from datetime import datetime, timedelta

from app.database import get_db, init_db
from app.models import (
    AdminLogin,
    AdminSetup,
    AllowanceAdjustRequest,
    AllowanceBill,
    AllowanceBillSummary,
    AllowanceSummary,
    AllowanceTestDetail,
    AllowanceTransaction,
    QuestionResponse,
    SpellingAnswerSubmit,
    SpellingTestCreate,
    SpellingTestResponse,
    SpellingTestSubmit,
    SpellingTestSummary,
    SpellingWordResponse,
    StudentAllowance,
    TestCreate,
    TestResponse,
    TestSubmit,
    TestSummary,
    TokenResponse,
)
from app.math_generator import generate_problems
from app.spelling_generator import generate_spelling_list
from app.openai_client import (
    MAX_TTS_WORD_LENGTH,
    OpenAIRateLimitExceeded,
    generate_tts_audio,
)
from app.auth import (
    check_setup_code,
    consume_setup_code,
    create_access_token,
    get_secret_key,
    get_setup_code,
    hash_password,
    require_admin,
    verify_password,
    verify_password_dummy,
)


def _env_list(name: str, default: list[str]) -> list[str]:
    value = os.environ.get(name, "")
    items = [item.strip() for item in value.split(",") if item.strip()]
    return items or default


# Only the local frontend may call the API from a browser; Host is checked
# to block DNS rebinding. Override with comma-separated env vars if needed.
ALLOWED_ORIGINS = [
    o for o in _env_list(
        "ALLOWED_ORIGINS", ["http://localhost:3004", "http://127.0.0.1:3004"]
    ) if o != "*"
]
ALLOWED_HOSTS = [
    h for h in _env_list("ALLOWED_HOSTS", ["localhost", "127.0.0.1"]) if h != "*"
]
_UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}

def initialize_application():
    """Initialize the database schema on application startup."""
    get_secret_key()
    init_db()
    with get_db() as conn:
        admin_exists = conn.execute("SELECT COUNT(*) AS cnt FROM admins").fetchone()["cnt"] > 0
    if not admin_exists and get_setup_code():
        print(
            "\n*** No admin account exists. One-time admin setup code: "
            f"{get_setup_code()} ***\n",
            flush=True,
        )


@asynccontextmanager
async def lifespan(_app: FastAPI):
    await asyncio.to_thread(initialize_application)
    yield


app = FastAPI(title="Math Test Generator API", lifespan=lifespan)


@app.middleware("http")
async def reject_foreign_origin(request: Request, call_next):
    """Reject state-changing requests sent from a foreign browser origin."""
    origin = request.headers.get("origin")
    # Host is already restricted by TrustedHostMiddleware, so a same-origin
    # request (e.g. the /docs page) is safe to allow.
    same_origin = f"{request.url.scheme}://{request.headers.get('host', '')}"
    if (
        request.method in _UNSAFE_METHODS
        and origin is not None
        and origin not in ALLOWED_ORIGINS
        and origin != same_origin
    ):
        return JSONResponse(status_code=403, content={"detail": "Origin not allowed"})
    return await call_next(request)


app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=ALLOWED_HOSTS)


@app.get("/healthz")
async def healthz():
    return {"status": "ok"}


@app.post("/api/tests", response_model=TestResponse)
async def create_test(test_data: TestCreate):
    """Create a new math test with generated problems."""
    # Run in a thread to avoid blocking the event loop when OpenAI
    # calls are made for word problem generation.
    problems = await asyncio.to_thread(
        generate_problems,
        age=test_data.age,
        grade_level=test_data.grade_level,
        num_questions=test_data.num_questions,
    )

    with get_db() as conn:
        cursor = conn.execute(
            """INSERT INTO tests (student_name, age, grade_level, num_questions, total_questions)
               VALUES (?, ?, ?, ?, ?)""",
            (test_data.student_name, test_data.age, test_data.grade_level,
             test_data.num_questions, test_data.num_questions),
        )
        test_id = cursor.lastrowid

        questions = []
        for problem in problems:
            q_cursor = conn.execute(
                """INSERT INTO questions (test_id, question_text, correct_answer, operation, difficulty, correct_equation)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (test_id, problem.question_text, problem.correct_answer,
                 problem.operation, problem.difficulty, problem.correct_equation),
            )
            questions.append(QuestionResponse(
                id=q_cursor.lastrowid,
                question_text=problem.question_text,
                correct_answer=problem.correct_answer,
                operation=problem.operation,
                difficulty=problem.difficulty,
                correct_equation=problem.correct_equation,
            ))

        return TestResponse(
            id=test_id,
            student_name=test_data.student_name,
            age=test_data.age,
            grade_level=test_data.grade_level,
            num_questions=test_data.num_questions,
            score=0,
            total_questions=test_data.num_questions,
            completed=False,
            created_at=datetime.now().isoformat(),
            questions=questions,
        )


def _normalize_equation(eq: str) -> str:
    """Normalize an equation string for comparison.

    Strips whitespace, lowercases, and normalizes operator symbols so that
    e.g. '3 * 4', '3 × 4', '3 x 4' all become '3*4'.
    """
    s = eq.strip().lower()
    # Normalize multiplication symbols
    s = s.replace("×", "*").replace("x", "*")
    # Normalize division symbols
    s = s.replace("÷", "/")
    # Remove all whitespace
    s = _re.sub(r"\s+", "", s)
    return s


def _evaluate_equation(eq: str) -> float | None:
    """Safely evaluate a simple arithmetic equation string.

    Only supports +, -, *, / with two operands.
    Returns the numeric result or None if parsing fails.
    """
    normalized = _normalize_equation(eq)
    # Match patterns like "3+5", "12*4", "10-3", "20/5"
    m = _re.match(r"^(-?\d+(?:\.\d+)?)\s*([+\-*/])\s*(-?\d+(?:\.\d+)?)$", normalized)
    if not m:
        return None
    a, op, b = float(m.group(1)), m.group(2), float(m.group(3))
    if op == "+":
        return a + b
    elif op == "-":
        return a - b
    elif op == "*":
        return a * b
    elif op == "/" and b != 0:
        return a / b
    return None


def _check_equation(student_equation: str, correct_equation: str) -> bool:
    """Check if the student's equation is mathematically equivalent to the correct one.

    Compares the evaluated result of both equations rather than string matching,
    so '5 + 3' and '3 + 5' are both accepted for an addition problem.
    """
    student_val = _evaluate_equation(student_equation)
    correct_val = _evaluate_equation(correct_equation)
    if student_val is None or correct_val is None:
        return False
    return abs(student_val - correct_val) < 0.01


@app.post("/api/tests/{test_id}/submit", response_model=TestResponse)
async def submit_test(test_id: int, submission: TestSubmit):
    """Submit answers for a test and get results."""
    with get_db() as conn:
        test_row = conn.execute("SELECT * FROM tests WHERE id = ?", (test_id,)).fetchone()
        if not test_row:
            raise HTTPException(status_code=404, detail="Test not found")

        if test_row["completed"]:
            raise HTTPException(status_code=400, detail="Test already completed")

        if len(submission.answers) > test_row["total_questions"]:
            raise HTTPException(status_code=400, detail="Too many answers for this test")

        question_ids = {answer.question_id for answer in submission.answers}
        if len(question_ids) != len(submission.answers):
            raise HTTPException(status_code=400, detail="Duplicate question IDs")

        questions_by_id = {
            row["id"]: row for row in conn.execute(
                "SELECT * FROM questions WHERE test_id = ?", (test_id,)
            )
        }
        if not question_ids.issubset(questions_by_id):
            raise HTTPException(status_code=400, detail="Question ID not found in this test")

        for answer in submission.answers:
            question = questions_by_id[answer.question_id]
            is_correct = abs(answer.student_answer - question["correct_answer"]) < 0.01

            # Check equation correctness for word problems
            equation_correct = None
            if answer.student_equation is not None and question["correct_equation"]:
                equation_correct = _check_equation(
                    answer.student_equation, question["correct_equation"]
                )

            conn.execute(
                """UPDATE questions
                   SET student_answer = ?, is_correct = ?,
                       student_equation = ?, equation_correct = ?
                   WHERE id = ?""",
                (
                    answer.student_answer,
                    1 if is_correct else 0,
                    answer.student_equation,
                    1 if equation_correct else (0 if equation_correct is not None else None),
                    answer.question_id,
                ),
            )

        score = conn.execute(
            "SELECT COUNT(*) FROM questions WHERE test_id = ? AND is_correct = 1",
            (test_id,),
        ).fetchone()[0]
        completed_at = datetime.now().isoformat()
        result = conn.execute(
            "UPDATE tests SET score = ?, completed = 1, completed_at = ? WHERE id = ? AND completed = 0",
            (score, completed_at, test_id),
        )
        if result.rowcount != 1:
            raise HTTPException(status_code=400, detail="Test is no longer available for submission")

        questions = conn.execute(
            "SELECT * FROM questions WHERE test_id = ? ORDER BY id", (test_id,)
        ).fetchall()

        return TestResponse(
            id=test_id,
            student_name=test_row["student_name"],
            age=test_row["age"],
            grade_level=test_row["grade_level"],
            num_questions=test_row["num_questions"],
            score=score,
            total_questions=test_row["total_questions"],
            completed=True,
            created_at=test_row["created_at"],
            completed_at=completed_at,
            questions=[
                QuestionResponse(
                    id=q["id"],
                    question_text=q["question_text"],
                    correct_answer=q["correct_answer"],
                    student_answer=q["student_answer"],
                    is_correct=bool(q["is_correct"]) if q["is_correct"] is not None else None,
                    operation=q["operation"],
                    difficulty=q["difficulty"],
                    correct_equation=q["correct_equation"],
                    student_equation=q["student_equation"],
                    equation_correct=bool(q["equation_correct"]) if q["equation_correct"] is not None else None,
                )
                for q in questions
            ],
        )


@app.get("/api/tests", response_model=list[TestSummary])
async def list_tests(student_name: str | None = None):
    """List all tests, optionally filtered by student name."""
    with get_db() as conn:
        conn.row_factory = None
        if student_name:
            rows = conn.execute(
                """SELECT id, student_name, age, grade_level, num_questions,
                          score, total_questions, completed, created_at, completed_at
                   FROM tests
                   WHERE student_name LIKE ?
                   ORDER BY created_at DESC""",
                (f"%{student_name}%",),
            ).fetchall()
        else:
            rows = conn.execute(
                """SELECT id, student_name, age, grade_level, num_questions,
                          score, total_questions, completed, created_at, completed_at
                   FROM tests
                   ORDER BY created_at DESC"""
            ).fetchall()

    return [
        {
            "id": row[0],
            "student_name": row[1],
            "age": row[2],
            "grade_level": row[3],
            "num_questions": row[4],
            "score": row[5],
            "total_questions": row[6],
            "completed": bool(row[7]),
            "created_at": row[8],
            "completed_at": row[9],
            "percentage": round((row[5] / row[6] * 100), 1) if row[6] > 0 else 0.0,
        }
        for row in rows
    ]


@app.get("/api/tests/{test_id}", response_model=TestResponse)
async def get_test(test_id: int):
    """Get a specific test with all questions and answers."""
    with get_db() as conn:
        test_row = conn.execute("SELECT * FROM tests WHERE id = ?", (test_id,)).fetchone()
        if not test_row:
            raise HTTPException(status_code=404, detail="Test not found")

        questions = conn.execute(
            "SELECT * FROM questions WHERE test_id = ? ORDER BY id", (test_id,)
        ).fetchall()

        return TestResponse(
            id=test_row["id"],
            student_name=test_row["student_name"],
            age=test_row["age"],
            grade_level=test_row["grade_level"],
            num_questions=test_row["num_questions"],
            score=test_row["score"],
            total_questions=test_row["total_questions"],
            completed=bool(test_row["completed"]),
            created_at=test_row["created_at"],
            completed_at=test_row["completed_at"],
            questions=[
                QuestionResponse(
                    id=q["id"],
                    question_text=q["question_text"],
                    correct_answer=q["correct_answer"],
                    student_answer=q["student_answer"],
                    is_correct=bool(q["is_correct"]) if q["is_correct"] is not None else None,
                    operation=q["operation"],
                    difficulty=q["difficulty"],
                    correct_equation=q["correct_equation"],
                    student_equation=q["student_equation"],
                    equation_correct=bool(q["equation_correct"]) if q["equation_correct"] is not None else None,
                )
                for q in questions
            ],
        )


@app.post("/api/tests/{test_id}/retake", response_model=TestResponse)
async def retake_test(test_id: int):
    """Create a new test with the same parameters as a previous test."""
    with get_db() as conn:
        test_row = conn.execute("SELECT * FROM tests WHERE id = ?", (test_id,)).fetchone()
        if not test_row:
            raise HTTPException(status_code=404, detail="Test not found")

    new_test = TestCreate(
        student_name=test_row["student_name"],
        age=test_row["age"],
        grade_level=test_row["grade_level"],
        num_questions=test_row["num_questions"],
    )
    return await create_test(new_test)


@app.delete("/api/tests/{test_id}")
async def delete_test(test_id: int):
    """Delete a test and all its questions."""
    with get_db() as conn:
        test_row = conn.execute("SELECT * FROM tests WHERE id = ?", (test_id,)).fetchone()
        if not test_row:
            raise HTTPException(status_code=404, detail="Test not found")

        conn.execute("DELETE FROM questions WHERE test_id = ?", (test_id,))
        conn.execute("DELETE FROM tests WHERE id = ?", (test_id,))

        return {"message": "Test deleted successfully"}


# ---------------------------------------------------------------------------
# Admin authentication endpoints
# ---------------------------------------------------------------------------

@app.get("/api/admin/status")
async def admin_status():
    """Check whether an admin account has been set up."""
    with get_db() as conn:
        row = conn.execute("SELECT COUNT(*) as cnt FROM admins").fetchone()
        return {"admin_exists": row["cnt"] > 0}


@app.post("/api/admin/setup", response_model=TokenResponse)
async def admin_setup(data: AdminSetup):
    """Create the first admin account. Fails if one already exists.

    Requires the one-time setup code printed to the server console.
    """
    with get_db() as conn:
        row = conn.execute("SELECT COUNT(*) as cnt FROM admins").fetchone()
        if row["cnt"] > 0:
            raise HTTPException(
                status_code=400,
                detail="Admin account already exists. Use login instead.",
            )
        if not check_setup_code(data.setup_code):
            raise HTTPException(
                status_code=403,
                detail="Invalid setup code. Use the code printed in the backend console.",
            )
        pw_hash = hash_password(data.password)
        conn.execute(
            "INSERT INTO admins (username, password_hash) VALUES (?, ?)",
            (data.username, pw_hash),
        )
    consume_setup_code()
    token = create_access_token(data.username)
    return TokenResponse(access_token=token, username=data.username)


@app.post("/api/admin/login", response_model=TokenResponse)
async def admin_login(data: AdminLogin):
    """Authenticate an admin and return a JWT."""
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM admins WHERE username = ?", (data.username,)
        ).fetchone()
    if row is None:
        await asyncio.to_thread(verify_password_dummy, data.password)
    if row is None or not await asyncio.to_thread(
        verify_password, data.password, row["password_hash"]
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid username or password",
        )
    token = create_access_token(data.username)
    return TokenResponse(access_token=token, username=data.username)


@app.get("/api/admin/verify")
async def admin_verify(username: str = Depends(require_admin)):
    """Verify the current JWT is still valid. Protected endpoint."""
    return {"authenticated": True, "username": username}


# ---------------------------------------------------------------------------
# Allowance endpoints (admin-only)
# ---------------------------------------------------------------------------

def _calculate_allowance(score: int, total_questions: int) -> float:
    """Calculate allowance from the test percentage, capped at $1.00."""
    if total_questions <= 0:
        return 0.0
    percentage = min(score, total_questions) / total_questions * 100
    return round(percentage / 100, 2)


@app.get("/api/admin/allowance", response_model=AllowanceSummary)
async def get_allowance(
    student_name: str | None = None,
    _admin: str = Depends(require_admin),
):
    """Get allowance summary for all students (or a specific student)."""
    with get_db() as conn:
        # Fetch math tests
        if student_name:
            math_rows = conn.execute(
                """SELECT * FROM tests
                   WHERE completed = 1 AND student_name LIKE ?
                   ORDER BY student_name, created_at DESC""",
                (f"%{student_name}%",),
            ).fetchall()
            spelling_rows = conn.execute(
                """SELECT * FROM spelling_tests
                   WHERE completed = 1 AND student_name LIKE ?
                   ORDER BY student_name, created_at DESC""",
                (f"%{student_name}%",),
            ).fetchall()
        else:
            math_rows = conn.execute(
                """SELECT * FROM tests
                   WHERE completed = 1
                   ORDER BY student_name, created_at DESC"""
            ).fetchall()
            spelling_rows = conn.execute(
                """SELECT * FROM spelling_tests
                   WHERE completed = 1
                   ORDER BY student_name, created_at DESC"""
            ).fetchall()

    # Build unified list of (row, test_type, total_field)
    all_tests: list[tuple] = []
    for row in math_rows:
        all_tests.append((row, "math", "total_questions"))
    for row in spelling_rows:
        all_tests.append((row, "spelling", "total_words"))

    # Group by student
    students_map: dict[str, list[tuple]] = {}
    for item in all_tests:
        name = item[0]["student_name"]
        students_map.setdefault(name, []).append(item)

    students = []
    grand_total_allowance = 0.0
    grand_total_tests = 0

    for name, test_items in sorted(students_map.items()):
        test_details = []
        student_total = 0.0
        total_pct = 0.0

        for t, test_type, total_field in test_items:
            total_q = t[total_field]
            pct = round(t["score"] / total_q * 100, 1) if total_q > 0 else 0.0
            allowance = _calculate_allowance(t["score"], total_q)
            student_total += allowance
            total_pct += pct
            test_details.append(
                {
                    "test_id": t["id"],
                    "test_type": test_type,
                    "score": t["score"],
                    "total_questions": total_q,
                    "percentage": pct,
                    "allowance": allowance,
                    "grade_level": t["grade_level"],
                    "created_at": t["created_at"],
                    "completed_at": t["completed_at"],
                }
            )

        # Sort test details by created_at descending
        test_details.sort(key=lambda d: d["created_at"], reverse=True)

        avg_pct = round(total_pct / len(test_items), 1) if test_items else 0.0
        students.append(
            {
                "student_name": name,
                "total_tests": len(test_items),
                "total_allowance": round(student_total, 2),
                "average_percentage": avg_pct,
                "tests": test_details,
            }
        )
        grand_total_allowance += student_total
        grand_total_tests += len(test_items)

    return {
        "total_allowance": round(grand_total_allowance, 2),
        "total_tests": grand_total_tests,
        "students": students,
    }


# ---------------------------------------------------------------------------
# Student-facing allowance endpoint (public, no auth required)
# ---------------------------------------------------------------------------

@app.get("/api/student/allowance/{student_name}", response_model=StudentAllowance)
async def get_student_allowance(student_name: str):
    """Get allowance summary for a specific student.

    This is a public endpoint (no admin JWT required) so that the
    student-facing AllowanceWidget can fetch data without authentication.
    Combines math and spelling test scores into a single total.
    """
    with get_db() as conn:
        math_rows = conn.execute(
            """SELECT * FROM tests
               WHERE completed = 1 AND student_name = ?
               ORDER BY created_at DESC""",
            (student_name,),
        ).fetchall()
        spelling_rows = conn.execute(
            """SELECT * FROM spelling_tests
               WHERE completed = 1 AND student_name = ?
               ORDER BY created_at DESC""",
            (student_name,),
        ).fetchall()

    # Build unified list
    all_tests: list[tuple] = []
    for row in math_rows:
        all_tests.append((row, "math", "total_questions"))
    for row in spelling_rows:
        all_tests.append((row, "spelling", "total_words"))

    if not all_tests:
        return StudentAllowance(
            student_name=student_name,
            total_tests=0,
            total_allowance=0.0,
            average_percentage=0.0,
            tests=[],
        )

    test_details: list[AllowanceTestDetail] = []
    student_total = 0.0
    total_pct = 0.0

    for t, test_type, total_field in all_tests:
        total_q = t[total_field]
        pct = round(t["score"] / total_q * 100, 1) if total_q > 0 else 0.0
        allowance = _calculate_allowance(t["score"], total_q)
        student_total += allowance
        total_pct += pct
        test_details.append(
            AllowanceTestDetail(
                test_id=t["id"],
                test_type=test_type,
                score=t["score"],
                total_questions=total_q,
                percentage=pct,
                allowance=allowance,
                grade_level=t["grade_level"],
                created_at=t["created_at"],
                completed_at=t["completed_at"],
            )
        )

    # Sort by created_at descending
    test_details.sort(key=lambda d: d.created_at, reverse=True)

    avg_pct = round(total_pct / len(all_tests), 1) if all_tests else 0.0
    return StudentAllowance(
        student_name=student_name,
        total_tests=len(all_tests),
        total_allowance=round(student_total, 2),
        average_percentage=avg_pct,
        tests=test_details,
    )


# ---------------------------------------------------------------------------
# Allowance billing endpoints (admin-only)
# ---------------------------------------------------------------------------

def _get_current_bill_period() -> tuple[str, str]:
    """Get the current 7-day billing period (Monday to Sunday)."""
    today = datetime.now().date()
    # Find the most recent Monday (start of the week)
    start = today - timedelta(days=today.weekday())
    end = start + timedelta(days=6)
    return start.isoformat(), end.isoformat()


_SQLITE_IN_CHUNK_SIZE = 500


def _transactions_by_bill_id(
    conn, bill_ids: list[int] | None = None
) -> dict[int, list[AllowanceTransaction]]:
    """Fetch allowance transactions grouped by bill_id in descending created_at order."""
    if bill_ids is None:
        tx_rows = conn.execute(
            """SELECT * FROM allowance_transactions
               WHERE bill_id IS NOT NULL
               ORDER BY created_at DESC"""
        ).fetchall()
    else:
        if not bill_ids:
            return {}
        tx_rows = []
        for i in range(0, len(bill_ids), _SQLITE_IN_CHUNK_SIZE):
            chunk = bill_ids[i : i + _SQLITE_IN_CHUNK_SIZE]
            placeholders = ",".join("?" for _ in chunk)
            tx_rows.extend(
                conn.execute(
                    f"""SELECT * FROM allowance_transactions
                        WHERE bill_id IN ({placeholders})
                        ORDER BY created_at DESC""",
                    chunk,
                ).fetchall()
            )

    grouped: dict[int, list[AllowanceTransaction]] = {}
    for tx in tx_rows:
        grouped.setdefault(tx["bill_id"], []).append(
            AllowanceTransaction(
                id=tx["id"],
                student_name=tx["student_name"],
                bill_id=tx["bill_id"],
                transaction_type=tx["transaction_type"],
                amount=tx["amount"],
                note=tx["note"],
                created_at=tx["created_at"],
            )
        )
    return grouped


def _generate_bills_for_period(
    conn,
    period_start: str,
    period_end: str,
    include_transactions: bool = True,
) -> list[AllowanceBill]:
    """Generate or fetch bills for a given 7-day period.

    Calculates earned amounts from completed tests within the period and
    creates bill records if they don't already exist.
    """
    # Find all completed math tests in this period
    math_rows = conn.execute(
        """SELECT student_name, score, total_questions FROM tests
           WHERE completed = 1
             AND date(completed_at) >= date(?)
             AND date(completed_at) <= date(?)""",
        (period_start, period_end),
    ).fetchall()

    # Find all completed spelling tests in this period
    spelling_rows = conn.execute(
        """SELECT student_name, score, total_words FROM spelling_tests
           WHERE completed = 1
             AND date(completed_at) >= date(?)
             AND date(completed_at) <= date(?)""",
        (period_start, period_end),
    ).fetchall()

    # Calculate earned per student
    earned_map: dict[str, float] = {}
    for row in math_rows:
        name = row["student_name"]
        earned_map[name] = earned_map.get(name, 0.0) + _calculate_allowance(
            row["score"], row["total_questions"]
        )
    for row in spelling_rows:
        name = row["student_name"]
        earned_map[name] = earned_map.get(name, 0.0) + _calculate_allowance(
            row["score"], row["total_words"]
        )

    if not earned_map:
        return []

    existing_by_student: dict[str, object] = {}
    for row in conn.execute(
        """SELECT * FROM allowance_bills
           WHERE period_start = ? AND period_end = ?""",
        (period_start, period_end),
    ).fetchall():
        existing_by_student.setdefault(row["student_name"], row)

    bill_records: list[tuple[int, str, float, float, float, bool, str | None, str]] = []
    for student_name, earned in sorted(earned_map.items()):
        existing = existing_by_student.get(student_name)

        if existing:
            bill_id = existing["id"]
            paid = bool(existing["paid"])
            paid_at = existing["paid_at"]
            adjustment = existing["adjustment"]
            created_at = existing["created_at"]
            if paid:
                earned_amount = existing["earned_amount"]
                total_due = existing["total_due"]
            else:
                # Update earned amount only when new tests changed the totals
                earned_amount = round(earned, 2)
                total_due = round(earned + adjustment, 2)
                if (
                    earned_amount != existing["earned_amount"]
                    or total_due != existing["total_due"]
                ):
                    conn.execute(
                        """UPDATE allowance_bills
                           SET earned_amount = ?, total_due = ?
                           WHERE id = ?""",
                        (earned_amount, total_due, bill_id),
                    )
        else:
            earned_amount = total_due = round(earned, 2)
            cursor = conn.execute(
                """INSERT INTO allowance_bills
                   (student_name, period_start, period_end, earned_amount, adjustment, total_due)
                   VALUES (?, ?, ?, ?, 0.0, ?)""",
                (student_name, period_start, period_end, earned_amount, total_due),
            )
            bill_id = cursor.lastrowid
            paid = False
            paid_at = None
            adjustment = 0.0
            created_at = datetime.now().isoformat()

        if include_transactions:
            bill_records.append(
                (bill_id, student_name, earned_amount, adjustment, total_due, paid, paid_at, created_at)
            )

    if not include_transactions:
        return []

    tx_by_bill = _transactions_by_bill_id(conn, [rec[0] for rec in bill_records])
    return [
        AllowanceBill(
            id=bill_id,
            student_name=student_name,
            period_start=period_start,
            period_end=period_end,
            earned_amount=earned_amount,
            adjustment=adjustment,
            total_due=total_due,
            paid=paid,
            paid_at=paid_at,
            created_at=created_at,
            transactions=tx_by_bill.get(bill_id, []),
        )
        for (
            bill_id,
            student_name,
            earned_amount,
            adjustment,
            total_due,
            paid,
            paid_at,
            created_at,
        ) in bill_records
    ]


@app.head("/api/admin/bills", include_in_schema=False, status_code=405)
@app.head("/api/admin/bills/history", include_in_schema=False, status_code=405)
async def reject_billing_summary_head():
    return Response(status_code=405, headers={"Allow": "GET"})


@app.get("/api/admin/bills", response_model=AllowanceBillSummary)
async def get_bills(
    student_name: str | None = None,
    period_start: str | None = None,
    period_end: str | None = None,
    _admin: str = Depends(require_admin),
):
    """Get allowance bills. Auto-generates bills for the current period."""
    if not period_start or not period_end:
        period_start, period_end = _get_current_bill_period()

    with get_db() as conn:
        bills = _generate_bills_for_period(conn, period_start, period_end)

    if student_name:
        bills = [b for b in bills if student_name.lower() in b.student_name.lower()]

    total_unpaid = round(sum(b.total_due for b in bills if not b.paid), 2)
    total_paid = round(sum(b.total_due for b in bills if b.paid), 2)

    return AllowanceBillSummary(
        bills=bills,
        total_unpaid=total_unpaid,
        total_paid=total_paid,
    )


@app.get("/api/admin/bills/history", response_model=AllowanceBillSummary)
async def get_bills_history(
    _admin: str = Depends(require_admin),
):
    """Get all historical bills across all periods."""
    with get_db() as conn:
        # First sync current period bills without loading throwaway transactions
        period_start, period_end = _get_current_bill_period()
        _generate_bills_for_period(
            conn, period_start, period_end, include_transactions=False
        )

        rows = conn.execute(
            "SELECT * FROM allowance_bills ORDER BY period_start DESC, student_name"
        ).fetchall()
        tx_by_bill = _transactions_by_bill_id(conn) if rows else {}

        bills = [
            AllowanceBill(
                id=row["id"],
                student_name=row["student_name"],
                period_start=row["period_start"],
                period_end=row["period_end"],
                earned_amount=row["earned_amount"],
                adjustment=row["adjustment"],
                total_due=row["total_due"],
                paid=bool(row["paid"]),
                paid_at=row["paid_at"],
                created_at=row["created_at"],
                transactions=tx_by_bill.get(row["id"], []),
            )
            for row in rows
        ]

    total_unpaid = round(sum(b.total_due for b in bills if not b.paid), 2)
    total_paid = round(sum(b.total_due for b in bills if b.paid), 2)

    return AllowanceBillSummary(
        bills=bills,
        total_unpaid=total_unpaid,
        total_paid=total_paid,
    )


@app.post("/api/admin/bills/{bill_id}/pay", response_model=AllowanceBill)
async def mark_bill_paid(
    bill_id: int,
    _admin: str = Depends(require_admin),
):
    """Mark a bill as paid."""
    with get_db() as conn:
        bill = conn.execute(
            "SELECT * FROM allowance_bills WHERE id = ?", (bill_id,)
        ).fetchone()
        if not bill:
            raise HTTPException(status_code=404, detail="Bill not found")

        if bill["paid"]:
            raise HTTPException(status_code=400, detail="Bill already paid")

        paid_at = datetime.now().isoformat()
        conn.execute(
            "UPDATE allowance_bills SET paid = 1, paid_at = ? WHERE id = ?",
            (paid_at, bill_id),
        )

        # Record payment transaction
        conn.execute(
            """INSERT INTO allowance_transactions
               (student_name, bill_id, transaction_type, amount, note)
               VALUES (?, ?, 'payment', ?, 'Marked as paid')""",
            (bill["student_name"], bill_id, bill["total_due"]),
        )

        # Re-fetch bill with transactions
        tx_rows = conn.execute(
            "SELECT * FROM allowance_transactions WHERE bill_id = ? ORDER BY created_at DESC",
            (bill_id,),
        ).fetchall()

        return AllowanceBill(
            id=bill_id,
            student_name=bill["student_name"],
            period_start=bill["period_start"],
            period_end=bill["period_end"],
            earned_amount=bill["earned_amount"],
            adjustment=bill["adjustment"],
            total_due=bill["total_due"],
            paid=True,
            paid_at=paid_at,
            created_at=bill["created_at"],
            transactions=[
                AllowanceTransaction(
                    id=tx["id"],
                    student_name=tx["student_name"],
                    bill_id=tx["bill_id"],
                    transaction_type=tx["transaction_type"],
                    amount=tx["amount"],
                    note=tx["note"],
                    created_at=tx["created_at"],
                )
                for tx in tx_rows
            ],
        )


@app.post("/api/admin/bills/{bill_id}/unpay", response_model=AllowanceBill)
async def mark_bill_unpaid(
    bill_id: int,
    _admin: str = Depends(require_admin),
):
    """Undo paid status on a bill."""
    with get_db() as conn:
        bill = conn.execute(
            "SELECT * FROM allowance_bills WHERE id = ?", (bill_id,)
        ).fetchone()
        if not bill:
            raise HTTPException(status_code=404, detail="Bill not found")

        if not bill["paid"]:
            raise HTTPException(status_code=400, detail="Bill is not paid")

        conn.execute(
            "UPDATE allowance_bills SET paid = 0, paid_at = NULL WHERE id = ?",
            (bill_id,),
        )

        # Record undo transaction
        conn.execute(
            """INSERT INTO allowance_transactions
               (student_name, bill_id, transaction_type, amount, note)
               VALUES (?, ?, 'undo_payment', ?, 'Payment reversed')""",
            (bill["student_name"], bill_id, -bill["total_due"]),
        )

        tx_rows = conn.execute(
            "SELECT * FROM allowance_transactions WHERE bill_id = ? ORDER BY created_at DESC",
            (bill_id,),
        ).fetchall()

        return AllowanceBill(
            id=bill_id,
            student_name=bill["student_name"],
            period_start=bill["period_start"],
            period_end=bill["period_end"],
            earned_amount=bill["earned_amount"],
            adjustment=bill["adjustment"],
            total_due=bill["total_due"],
            paid=False,
            paid_at=None,
            created_at=bill["created_at"],
            transactions=[
                AllowanceTransaction(
                    id=tx["id"],
                    student_name=tx["student_name"],
                    bill_id=tx["bill_id"],
                    transaction_type=tx["transaction_type"],
                    amount=tx["amount"],
                    note=tx["note"],
                    created_at=tx["created_at"],
                )
                for tx in tx_rows
            ],
        )


@app.post("/api/admin/bills/{bill_id}/adjust", response_model=AllowanceBill)
async def adjust_bill(
    bill_id: int,
    data: AllowanceAdjustRequest,
    _admin: str = Depends(require_admin),
):
    """Add or subtract an amount from a bill."""
    with get_db() as conn:
        bill = conn.execute(
            "SELECT * FROM allowance_bills WHERE id = ?", (bill_id,)
        ).fetchone()
        if not bill:
            raise HTTPException(status_code=404, detail="Bill not found")

        new_adjustment = round(bill["adjustment"] + data.amount, 2)
        new_total = round(bill["earned_amount"] + new_adjustment, 2)

        if new_total < 0:
            raise HTTPException(
                status_code=400,
                detail="Adjustment would make total negative",
            )

        conn.execute(
            "UPDATE allowance_bills SET adjustment = ?, total_due = ? WHERE id = ?",
            (new_adjustment, new_total, bill_id),
        )

        tx_type = "add" if data.amount >= 0 else "subtract"
        note = data.note or (
            f"Added ${abs(data.amount):.2f}" if data.amount >= 0 else f"Subtracted ${abs(data.amount):.2f}"
        )
        conn.execute(
            """INSERT INTO allowance_transactions
               (student_name, bill_id, transaction_type, amount, note)
               VALUES (?, ?, ?, ?, ?)""",
            (bill["student_name"], bill_id, tx_type, data.amount, note),
        )

        tx_rows = conn.execute(
            "SELECT * FROM allowance_transactions WHERE bill_id = ? ORDER BY created_at DESC",
            (bill_id,),
        ).fetchall()

        return AllowanceBill(
            id=bill_id,
            student_name=bill["student_name"],
            period_start=bill["period_start"],
            period_end=bill["period_end"],
            earned_amount=bill["earned_amount"],
            adjustment=new_adjustment,
            total_due=new_total,
            paid=bool(bill["paid"]),
            paid_at=bill["paid_at"],
            created_at=bill["created_at"],
            transactions=[
                AllowanceTransaction(
                    id=tx["id"],
                    student_name=tx["student_name"],
                    bill_id=tx["bill_id"],
                    transaction_type=tx["transaction_type"],
                    amount=tx["amount"],
                    note=tx["note"],
                    created_at=tx["created_at"],
                )
                for tx in tx_rows
            ],
        )


# ---------------------------------------------------------------------------
# Spelling endpoints
# ---------------------------------------------------------------------------

@app.post("/api/spelling/tests", response_model=SpellingTestResponse)
async def create_spelling_test(data: SpellingTestCreate):
    """Create a new spelling test with generated words."""
    words = await asyncio.to_thread(
        generate_spelling_list,
        grade_level=data.grade_level,
        num_words=data.num_words,
    )

    with get_db() as conn:
        cursor = conn.execute(
            """INSERT INTO spelling_tests (student_name, age, grade_level, num_words, total_words)
               VALUES (?, ?, ?, ?, ?)""",
            (data.student_name, data.age, data.grade_level, data.num_words, data.num_words),
        )
        test_id = cursor.lastrowid

        word_responses: list[SpellingWordResponse] = []
        for w in words:
            w_cursor = conn.execute(
                """INSERT INTO spelling_words (test_id, word, hint, difficulty)
                   VALUES (?, ?, ?, ?)""",
                (test_id, w.word, w.hint, w.difficulty),
            )
            word_responses.append(SpellingWordResponse(
                id=w_cursor.lastrowid,
                word=w.word,
                hint=w.hint,
                difficulty=w.difficulty,
            ))

        return SpellingTestResponse(
            id=test_id,
            student_name=data.student_name,
            age=data.age,
            grade_level=data.grade_level,
            num_words=data.num_words,
            score=0,
            total_words=data.num_words,
            completed=False,
            created_at=datetime.now().isoformat(),
            words=word_responses,
        )


@app.post("/api/spelling/tests/{test_id}/submit", response_model=SpellingTestResponse)
async def submit_spelling_test(test_id: int, submission: SpellingTestSubmit):
    """Submit answers for a spelling test and get results."""
    with get_db() as conn:
        test_row = conn.execute(
            "SELECT * FROM spelling_tests WHERE id = ?", (test_id,)
        ).fetchone()
        if not test_row:
            raise HTTPException(status_code=404, detail="Spelling test not found")

        if test_row["completed"]:
            raise HTTPException(status_code=400, detail="Test already completed")

        if len(submission.answers) > test_row["total_words"]:
            raise HTTPException(status_code=400, detail="Too many answers for this test")

        word_ids = {answer.word_id for answer in submission.answers}
        if len(word_ids) != len(submission.answers):
            raise HTTPException(status_code=400, detail="Duplicate word IDs")

        words_by_id = {
            row["id"]: row for row in conn.execute(
                "SELECT * FROM spelling_words WHERE test_id = ?", (test_id,)
            )
        }
        if not word_ids.issubset(words_by_id):
            raise HTTPException(status_code=400, detail="Word ID not found in this test")

        for answer in submission.answers:
            word_row = words_by_id[answer.word_id]
            is_correct = answer.student_answer.strip().lower() == word_row["word"].strip().lower()

            conn.execute(
                """UPDATE spelling_words
                   SET student_answer = ?, is_correct = ?
                   WHERE id = ?""",
                (answer.student_answer.strip(), 1 if is_correct else 0, answer.word_id),
            )

        score = conn.execute(
            "SELECT COUNT(*) FROM spelling_words WHERE test_id = ? AND is_correct = 1",
            (test_id,),
        ).fetchone()[0]
        completed_at = datetime.now().isoformat()
        result = conn.execute(
            "UPDATE spelling_tests SET score = ?, completed = 1, completed_at = ? WHERE id = ? AND completed = 0",
            (score, completed_at, test_id),
        )
        if result.rowcount != 1:
            raise HTTPException(status_code=400, detail="Test is no longer available for submission")

        words = conn.execute(
            "SELECT * FROM spelling_words WHERE test_id = ? ORDER BY id", (test_id,)
        ).fetchall()

        return SpellingTestResponse(
            id=test_id,
            student_name=test_row["student_name"],
            age=test_row["age"],
            grade_level=test_row["grade_level"],
            num_words=test_row["num_words"],
            score=score,
            total_words=test_row["total_words"],
            completed=True,
            created_at=test_row["created_at"],
            completed_at=completed_at,
            words=[
                SpellingWordResponse(
                    id=w["id"],
                    word=w["word"],
                    hint=w["hint"],
                    difficulty=w["difficulty"],
                    student_answer=w["student_answer"],
                    is_correct=bool(w["is_correct"]) if w["is_correct"] is not None else None,
                )
                for w in words
            ],
        )


@app.get("/api/spelling/tests", response_model=list[SpellingTestSummary])
async def list_spelling_tests(student_name: str | None = None):
    """List all spelling tests, optionally filtered by student name."""
    with get_db() as conn:
        conn.row_factory = None
        if student_name:
            rows = conn.execute(
                """SELECT id, student_name, age, grade_level, num_words,
                          score, total_words, completed, created_at, completed_at
                   FROM spelling_tests
                   WHERE student_name LIKE ?
                   ORDER BY created_at DESC""",
                (f"%{student_name}%",),
            ).fetchall()
        else:
            rows = conn.execute(
                """SELECT id, student_name, age, grade_level, num_words,
                          score, total_words, completed, created_at, completed_at
                   FROM spelling_tests
                   ORDER BY created_at DESC"""
            ).fetchall()

    return [
        {
            "id": row[0],
            "student_name": row[1],
            "age": row[2],
            "grade_level": row[3],
            "num_words": row[4],
            "score": row[5],
            "total_words": row[6],
            "completed": bool(row[7]),
            "created_at": row[8],
            "completed_at": row[9],
            "percentage": round((row[5] / row[6] * 100), 1) if row[6] > 0 else 0.0,
        }
        for row in rows
    ]


@app.get("/api/spelling/tests/{test_id}", response_model=SpellingTestResponse)
async def get_spelling_test(test_id: int):
    """Get a specific spelling test with all words and answers."""
    with get_db() as conn:
        test_row = conn.execute(
            "SELECT * FROM spelling_tests WHERE id = ?", (test_id,)
        ).fetchone()
        if not test_row:
            raise HTTPException(status_code=404, detail="Spelling test not found")

        words = conn.execute(
            "SELECT * FROM spelling_words WHERE test_id = ? ORDER BY id", (test_id,)
        ).fetchall()

        return SpellingTestResponse(
            id=test_row["id"],
            student_name=test_row["student_name"],
            age=test_row["age"],
            grade_level=test_row["grade_level"],
            num_words=test_row["num_words"],
            score=test_row["score"],
            total_words=test_row["total_words"],
            completed=bool(test_row["completed"]),
            created_at=test_row["created_at"],
            completed_at=test_row["completed_at"],
            words=[
                SpellingWordResponse(
                    id=w["id"],
                    word=w["word"],
                    hint=w["hint"],
                    difficulty=w["difficulty"],
                    student_answer=w["student_answer"],
                    is_correct=bool(w["is_correct"]) if w["is_correct"] is not None else None,
                )
                for w in words
            ],
        )


@app.post("/api/spelling/tests/{test_id}/retake", response_model=SpellingTestResponse)
async def retake_spelling_test(test_id: int):
    """Create a new spelling test with the same parameters as a previous test."""
    with get_db() as conn:
        test_row = conn.execute(
            "SELECT * FROM spelling_tests WHERE id = ?", (test_id,)
        ).fetchone()
        if not test_row:
            raise HTTPException(status_code=404, detail="Spelling test not found")

    new_test = SpellingTestCreate(
        student_name=test_row["student_name"],
        age=test_row["age"],
        grade_level=test_row["grade_level"],
        num_words=test_row["num_words"],
    )
    return await create_spelling_test(new_test)


@app.delete("/api/spelling/tests/{test_id}")
async def delete_spelling_test(test_id: int):
    """Delete a spelling test and all its words."""
    with get_db() as conn:
        test_row = conn.execute(
            "SELECT * FROM spelling_tests WHERE id = ?", (test_id,)
        ).fetchone()
        if not test_row:
            raise HTTPException(status_code=404, detail="Spelling test not found")

        conn.execute("DELETE FROM spelling_words WHERE test_id = ?", (test_id,))
        conn.execute("DELETE FROM spelling_tests WHERE id = ?", (test_id,))

        return {"message": "Spelling test deleted successfully"}


@app.exception_handler(OpenAIRateLimitExceeded)
async def openai_rate_limit_handler(_request, exc: OpenAIRateLimitExceeded):
    return JSONResponse(status_code=429, content={"detail": str(exc)})


@app.get("/api/spelling/words/{word_id}/tts")
async def get_tts_audio(word_id: int):
    """Return MP3 pronunciation audio for a stored spelling word.

    Only words saved in the database can be spoken. Audio is cached on disk,
    so repeat requests do not call OpenAI.
    """
    with get_db() as conn:
        row = conn.execute(
            "SELECT word FROM spelling_words WHERE id = ?", (word_id,)
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Spelling word not found")
    word = row["word"].strip()
    if not word or len(word) > MAX_TTS_WORD_LENGTH:
        raise HTTPException(status_code=400, detail="Word too long for TTS")

    audio_bytes = await asyncio.to_thread(generate_tts_audio, word)
    if audio_bytes is None:
        raise HTTPException(
            status_code=404,
            detail="TTS audio not available. Ensure OPENAI_API_KEY is set.",
        )
    return Response(
        content=audio_bytes,
        media_type="audio/mpeg",
        headers={"Cache-Control": "private, max-age=86400"},
    )
