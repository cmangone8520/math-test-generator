"""Pydantic request/response models for all API endpoints.

Each model defines the JSON shape that the frontend sends (request models)
or receives (response models).  Pydantic validates incoming data
automatically via FastAPI's dependency injection.
"""

from pydantic import BaseModel, Field
from typing import Optional, Literal


# ---------------------------------------------------------------------------
# Math test models
# ---------------------------------------------------------------------------

class TestCreate(BaseModel):
    """Request body for creating a new math test."""
    student_name: str = Field(..., min_length=1, max_length=100)
    age: int = Field(..., ge=4, le=18)
    grade_level: int = Field(..., ge=1, le=12)
    num_questions: int = Field(default=10, ge=5, le=50)


class AnswerSubmit(BaseModel):
    """A single answer within a test submission."""
    question_id: int
    student_answer: float
    student_equation: Optional[str] = None  # Only for word problems


class TestSubmit(BaseModel):
    """Request body for submitting all answers to a math test."""
    answers: list[AnswerSubmit]


class QuestionResponse(BaseModel):
    """Detailed question data returned in test responses."""
    id: int
    question_text: str
    correct_answer: float
    student_answer: Optional[float] = None
    is_correct: Optional[bool] = None
    operation: str
    difficulty: str
    correct_equation: Optional[str] = None
    student_equation: Optional[str] = None
    equation_correct: Optional[bool] = None


class TestResponse(BaseModel):
    """Full test data including all questions — returned after create/submit/get."""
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
    """Lightweight test summary for list views (no questions included)."""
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


# ---------------------------------------------------------------------------
# Admin / Auth models
# ---------------------------------------------------------------------------

class AdminSetup(BaseModel):
    """Request body for first-time admin account creation."""
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=6, max_length=128)
    setup_code: str = Field("", max_length=128)


class AdminLogin(BaseModel):
    """Request body for admin login."""
    username: str
    password: str


class TokenResponse(BaseModel):
    """JWT token response returned after successful login or setup."""
    access_token: str
    token_type: str = "bearer"
    username: str


# ---------------------------------------------------------------------------
# Allowance models
# ---------------------------------------------------------------------------

class AllowanceTestDetail(BaseModel):
    """Per-test allowance breakdown within a student summary."""
    test_id: int
    test_type: str = "math"  # "math" or "spelling"
    score: int
    total_questions: int
    percentage: float
    allowance: float
    grade_level: int
    created_at: str
    completed_at: Optional[str] = None


class StudentAllowance(BaseModel):
    """Allowance summary for a single student across all test types."""
    student_name: str
    total_tests: int
    total_allowance: float
    average_percentage: float
    tests: list[AllowanceTestDetail] = []


class AllowanceSummary(BaseModel):
    """Aggregate allowance data for all students (admin view)."""
    total_allowance: float
    total_tests: int
    students: list[StudentAllowance] = []


# ---------------------------------------------------------------------------
# Spelling models
# ---------------------------------------------------------------------------

class SpellingTestCreate(BaseModel):
    """Request body for creating a new spelling test."""
    student_name: str = Field(..., min_length=1, max_length=100)
    age: int = Field(..., ge=4, le=18)
    grade_level: int = Field(..., ge=1, le=12)
    num_words: int = Field(default=10, ge=5, le=30)


class SpellingAnswerSubmit(BaseModel):
    """A single spelling answer within a test submission."""
    word_id: int
    student_answer: str


class SpellingTestSubmit(BaseModel):
    """Request body for submitting all answers to a spelling test."""
    answers: list[SpellingAnswerSubmit]


class SpellingWordResponse(BaseModel):
    """Detailed word data returned in spelling test responses."""
    id: int
    word: str
    hint: Optional[str] = None
    difficulty: str
    student_answer: Optional[str] = None
    is_correct: Optional[bool] = None


class SpellingTestResponse(BaseModel):
    """Full spelling test data including all words."""
    id: int
    student_name: str
    age: int
    grade_level: int
    num_words: int
    score: int
    total_words: int
    completed: bool
    created_at: str
    completed_at: Optional[str] = None
    words: list[SpellingWordResponse] = []


class SpellingTestSummary(BaseModel):
    """Lightweight spelling test summary for list views."""
    id: int
    student_name: str
    age: int
    grade_level: int
    num_words: int
    score: int
    total_words: int
    completed: bool
    created_at: str
    completed_at: Optional[str] = None
    percentage: float = 0.0


# ---------------------------------------------------------------------------
# Allowance billing models
# ---------------------------------------------------------------------------

class AllowanceTransaction(BaseModel):
    """An audit-trail entry for a payment, undo, or adjustment action."""
    id: int
    student_name: str
    bill_id: Optional[int] = None
    transaction_type: str  # "payment", "add", "subtract"
    amount: float
    note: Optional[str] = None
    created_at: str


class AllowanceBill(BaseModel):
    """Weekly allowance bill for a single student."""
    id: int
    student_name: str
    period_start: str
    period_end: str
    earned_amount: float
    adjustment: float
    total_due: float
    paid: bool
    paid_at: Optional[str] = None
    created_at: str
    transactions: list[AllowanceTransaction] = []


class AllowanceBillSummary(BaseModel):
    """Container for a list of bills with aggregate totals."""
    bills: list[AllowanceBill] = []
    total_unpaid: float = 0.0
    total_paid: float = 0.0


class AllowanceAdjustRequest(BaseModel):
    """Request body for adding or subtracting from a bill amount."""
    amount: float = Field(..., description="Amount to add (positive) or subtract (negative)")
    note: Optional[str] = None
