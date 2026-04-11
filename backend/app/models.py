from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class TestCreate(BaseModel):
    student_name: str = Field(..., min_length=1, max_length=100)
    age: int = Field(..., ge=4, le=18)
    grade_level: int = Field(..., ge=1, le=12)
    num_questions: int = Field(default=10, ge=5, le=50)


class AnswerSubmit(BaseModel):
    question_id: int
    student_answer: float


class TestSubmit(BaseModel):
    answers: list[AnswerSubmit]


class QuestionResponse(BaseModel):
    id: int
    question_text: str
    correct_answer: float
    student_answer: Optional[float] = None
    is_correct: Optional[bool] = None
    operation: str
    difficulty: str


class TestResponse(BaseModel):
    id: int
    student_name: str
    age: int
    grade_level: int
    num_questions: int
    score: int
    total_questions: int
    completed: bool
    created_at: str
    completed_at: Optional[str] = None
    questions: list[QuestionResponse] = []


class TestSummary(BaseModel):
    id: int
    student_name: str
    age: int
    grade_level: int
    num_questions: int
    score: int
    total_questions: int
    completed: bool
    created_at: str
    completed_at: Optional[str] = None
    percentage: float = 0.0
