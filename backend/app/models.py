from pydantic import BaseModel, Field
from typing import Optional, Literal


class TestCreate(BaseModel):
    student_name: str = Field(..., min_length=1, max_length=100)
    age: int = Field(..., ge=4, le=18)
    grade_level: int = Field(..., ge=1, le=12)
    num_questions: int = Field(default=10, ge=5, le=50)


class AnswerSubmit(BaseModel):
    question_id: int
    student_answer: float
    student_equation: Optional[str] = None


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
    correct_equation: Optional[str] = None
    student_equation: Optional[str] = None
    equation_correct: Optional[bool] = None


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


# ---------------------------------------------------------------------------
# Admin / Auth models
# ---------------------------------------------------------------------------

class AdminSetup(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=6, max_length=128)


class AdminLogin(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    username: str


# ---------------------------------------------------------------------------
# Allowance models
# ---------------------------------------------------------------------------

class AllowanceTestDetail(BaseModel):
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
    student_name: str
    total_tests: int
    total_allowance: float
    average_percentage: float
    tests: list[AllowanceTestDetail] = []


class AllowanceSummary(BaseModel):
    total_allowance: float
    total_tests: int
    students: list[StudentAllowance] = []


# ---------------------------------------------------------------------------
# Spelling models
# ---------------------------------------------------------------------------

class SpellingTestCreate(BaseModel):
    student_name: str = Field(..., min_length=1, max_length=100)
    age: int = Field(..., ge=4, le=18)
    grade_level: int = Field(..., ge=1, le=12)
    num_words: int = Field(default=10, ge=5, le=30)


class SpellingAnswerSubmit(BaseModel):
    word_id: int
    student_answer: str


class SpellingTestSubmit(BaseModel):
    answers: list[SpellingAnswerSubmit]


class SpellingWordResponse(BaseModel):
    id: int
    word: str
    hint: Optional[str] = None
    difficulty: str
    student_answer: Optional[str] = None
    is_correct: Optional[bool] = None


class SpellingTestResponse(BaseModel):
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
    id: int
    student_name: str
    bill_id: Optional[int] = None
    transaction_type: str  # "payment", "add", "subtract"
    amount: float
    note: Optional[str] = None
    created_at: str


class AllowanceBill(BaseModel):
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
    bills: list[AllowanceBill] = []
    total_unpaid: float = 0.0
    total_paid: float = 0.0


class AllowanceAdjustRequest(BaseModel):
    amount: float = Field(..., description="Amount to add (positive) or subtract (negative)")
    note: Optional[str] = None
