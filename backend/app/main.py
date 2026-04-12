import asyncio
import re as _re

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from datetime import datetime

from app.database import get_db, init_db
from app.models import (
    AdminLogin,
    AdminSetup,
    AllowanceSummary,
    AllowanceTestDetail,
    QuestionResponse,
    StudentAllowance,
    TestCreate,
    TestResponse,
    TestSubmit,
    TestSummary,
    TokenResponse,
)
from app.math_generator import generate_problems
from app.auth import (
    create_access_token,
    hash_password,
    require_admin,
    verify_password,
)

app = FastAPI(title="Math Test Generator API")

# Disable CORS. Do not remove this for full-stack development.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows all origins
    allow_credentials=True,
    allow_methods=["*"],  # Allows all methods
    allow_headers=["*"],  # Allows all headers
)


@app.on_event("startup")
def on_startup():
    init_db()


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

        score = 0
        for answer in submission.answers:
            question = conn.execute(
                "SELECT * FROM questions WHERE id = ? AND test_id = ?",
                (answer.question_id, test_id),
            ).fetchone()

            if not question:
                raise HTTPException(
                    status_code=404,
                    detail=f"Question {answer.question_id} not found in this test",
                )

            is_correct = abs(answer.student_answer - question["correct_answer"]) < 0.01
            if is_correct:
                score += 1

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

        completed_at = datetime.now().isoformat()
        conn.execute(
            "UPDATE tests SET score = ?, completed = 1, completed_at = ? WHERE id = ?",
            (score, completed_at, test_id),
        )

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
        if student_name:
            rows = conn.execute(
                "SELECT * FROM tests WHERE student_name LIKE ? ORDER BY created_at DESC",
                (f"%{student_name}%",),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM tests ORDER BY created_at DESC"
            ).fetchall()

        return [
            TestSummary(
                id=row["id"],
                student_name=row["student_name"],
                age=row["age"],
                grade_level=row["grade_level"],
                num_questions=row["num_questions"],
                score=row["score"],
                total_questions=row["total_questions"],
                completed=bool(row["completed"]),
                created_at=row["created_at"],
                completed_at=row["completed_at"],
                percentage=round((row["score"] / row["total_questions"] * 100), 1) if row["total_questions"] > 0 else 0.0,
            )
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
# Admin auth endpoints
# ---------------------------------------------------------------------------

@app.get("/api/admin/status")
async def admin_status():
    """Check whether an admin account has been set up."""
    with get_db() as conn:
        row = conn.execute("SELECT COUNT(*) as cnt FROM admins").fetchone()
        return {"admin_exists": row["cnt"] > 0}


@app.post("/api/admin/setup", response_model=TokenResponse)
async def admin_setup(data: AdminSetup):
    """Create the first admin account. Fails if one already exists."""
    with get_db() as conn:
        row = conn.execute("SELECT COUNT(*) as cnt FROM admins").fetchone()
        if row["cnt"] > 0:
            raise HTTPException(
                status_code=400,
                detail="Admin account already exists. Use login instead.",
            )
        pw_hash = hash_password(data.password)
        conn.execute(
            "INSERT INTO admins (username, password_hash) VALUES (?, ?)",
            (data.username, pw_hash),
        )
    token = create_access_token(data.username)
    return TokenResponse(access_token=token, username=data.username)


@app.post("/api/admin/login", response_model=TokenResponse)
async def admin_login(data: AdminLogin):
    """Authenticate an admin and return a JWT."""
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM admins WHERE username = ?", (data.username,)
        ).fetchone()
    if row is None or not verify_password(data.password, row["password_hash"]):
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
    """Calculate allowance: percentage / 100 = dollar amount.

    100% -> $1.00, 90% -> $0.90, etc.
    """
    if total_questions == 0:
        return 0.0
    percentage = score / total_questions * 100
    return round(percentage / 100, 2)


@app.get("/api/admin/allowance", response_model=AllowanceSummary)
async def get_allowance(
    student_name: str | None = None,
    _admin: str = Depends(require_admin),
):
    """Get allowance summary for all students (or a specific student)."""
    with get_db() as conn:
        if student_name:
            rows = conn.execute(
                """SELECT * FROM tests
                   WHERE completed = 1 AND student_name LIKE ?
                   ORDER BY student_name, created_at DESC""",
                (f"%{student_name}%",),
            ).fetchall()
        else:
            rows = conn.execute(
                """SELECT * FROM tests
                   WHERE completed = 1
                   ORDER BY student_name, created_at DESC"""
            ).fetchall()

    # Group by student
    students_map: dict[str, list] = {}
    for row in rows:
        name = row["student_name"]
        students_map.setdefault(name, []).append(row)

    students: list[StudentAllowance] = []
    grand_total_allowance = 0.0
    grand_total_tests = 0

    for name, test_rows in sorted(students_map.items()):
        test_details: list[AllowanceTestDetail] = []
        student_total = 0.0
        total_pct = 0.0

        for t in test_rows:
            pct = round(t["score"] / t["total_questions"] * 100, 1) if t["total_questions"] > 0 else 0.0
            allowance = _calculate_allowance(t["score"], t["total_questions"])
            student_total += allowance
            total_pct += pct
            test_details.append(
                AllowanceTestDetail(
                    test_id=t["id"],
                    score=t["score"],
                    total_questions=t["total_questions"],
                    percentage=pct,
                    allowance=allowance,
                    grade_level=t["grade_level"],
                    created_at=t["created_at"],
                    completed_at=t["completed_at"],
                )
            )

        avg_pct = round(total_pct / len(test_rows), 1) if test_rows else 0.0
        students.append(
            StudentAllowance(
                student_name=name,
                total_tests=len(test_rows),
                total_allowance=round(student_total, 2),
                average_percentage=avg_pct,
                tests=test_details,
            )
        )
        grand_total_allowance += student_total
        grand_total_tests += len(test_rows)

    return AllowanceSummary(
        total_allowance=round(grand_total_allowance, 2),
        total_tests=grand_total_tests,
        students=students,
    )


# ---------------------------------------------------------------------------
# Student-facing allowance endpoint (public, no auth required)
# ---------------------------------------------------------------------------

@app.get("/api/student/allowance/{student_name}", response_model=StudentAllowance)
async def get_student_allowance(student_name: str):
    """Get allowance summary for a specific student. Public endpoint."""
    with get_db() as conn:
        rows = conn.execute(
            """SELECT * FROM tests
               WHERE completed = 1 AND student_name = ?
               ORDER BY created_at DESC""",
            (student_name,),
        ).fetchall()

    if not rows:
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

    for t in rows:
        pct = round(t["score"] / t["total_questions"] * 100, 1) if t["total_questions"] > 0 else 0.0
        allowance = _calculate_allowance(t["score"], t["total_questions"])
        student_total += allowance
        total_pct += pct
        test_details.append(
            AllowanceTestDetail(
                test_id=t["id"],
                score=t["score"],
                total_questions=t["total_questions"],
                percentage=pct,
                allowance=allowance,
                grade_level=t["grade_level"],
                created_at=t["created_at"],
                completed_at=t["completed_at"],
            )
        )

    avg_pct = round(total_pct / len(rows), 1) if rows else 0.0
    return StudentAllowance(
        student_name=student_name,
        total_tests=len(rows),
        total_allowance=round(student_total, 2),
        average_percentage=avg_pct,
        tests=test_details,
    )
