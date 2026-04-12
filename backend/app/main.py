import asyncio

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from datetime import datetime

from app.database import get_db, init_db
from app.models import TestCreate, TestSubmit, TestResponse, TestSummary, QuestionResponse
from app.math_generator import generate_problems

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
                """INSERT INTO questions (test_id, question_text, correct_answer, operation, difficulty)
                   VALUES (?, ?, ?, ?, ?)""",
                (test_id, problem.question_text, problem.correct_answer,
                 problem.operation, problem.difficulty),
            )
            questions.append(QuestionResponse(
                id=q_cursor.lastrowid,
                question_text=problem.question_text,
                correct_answer=problem.correct_answer,
                operation=problem.operation,
                difficulty=problem.difficulty,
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

            conn.execute(
                "UPDATE questions SET student_answer = ?, is_correct = ? WHERE id = ?",
                (answer.student_answer, 1 if is_correct else 0, answer.question_id),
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
