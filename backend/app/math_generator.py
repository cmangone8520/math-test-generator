import random
from dataclasses import dataclass
from enum import Enum


class AlgebraType(Enum):
    ONE_STEP_ADD = "one_step_add"        # x + a = b
    ONE_STEP_MULT = "one_step_mult"      # ax = b
    TWO_STEP = "two_step"                # ax + b = c
    VARIABLE_BOTH_SIDES = "var_both"     # ax + b = cx + d
    DISTRIBUTIVE = "distributive"        # a(x + b) = c


@dataclass
class MathProblem:
    question_text: str
    correct_answer: float
    operation: str
    difficulty: str


def generate_problems(age: int, grade_level: int, num_questions: int) -> list[MathProblem]:
    """Generate math problems appropriate for the given age and grade level."""
    operations = _get_operations_for_grade(grade_level)
    difficulties = _get_difficulty_for_grade(grade_level)
    problems: list[MathProblem] = []

    for _ in range(num_questions):
        operation = random.choice(operations)
        difficulty = random.choice(difficulties)
        problem = _create_problem(operation, grade_level, difficulty)
        problems.append(problem)

    return problems


def _get_operations_for_grade(grade_level: int) -> list[str]:
    """Determine which operations are appropriate for the grade level."""
    if grade_level <= 2:
        return ["addition", "subtraction"]
    elif grade_level <= 4:
        return ["addition", "subtraction", "multiplication"]
    elif grade_level <= 6:
        return ["addition", "subtraction", "multiplication", "division", "algebra"]
    else:
        return ["addition", "subtraction", "multiplication", "division", "algebra"]


def _get_difficulty_for_grade(grade_level: int) -> list[str]:
    """Determine difficulty levels for the grade."""
    if grade_level <= 2:
        return ["easy"]
    elif grade_level <= 4:
        return ["easy", "medium"]
    elif grade_level <= 6:
        return ["medium"]
    elif grade_level <= 8:
        return ["medium", "hard"]
    else:
        return ["hard"]


def _get_number_range(grade_level: int, difficulty: str) -> tuple[int, int]:
    """Get the range of numbers based on grade and difficulty."""
    ranges = {
        (1, "easy"): (1, 10),
        (2, "easy"): (1, 20),
        (3, "easy"): (1, 20),
        (3, "medium"): (10, 50),
        (4, "easy"): (1, 25),
        (4, "medium"): (10, 100),
        (5, "medium"): (10, 100),
        (6, "medium"): (10, 200),
        (7, "medium"): (10, 200),
        (7, "hard"): (50, 500),
        (8, "medium"): (10, 300),
        (8, "hard"): (50, 500),
        (9, "hard"): (50, 1000),
        (10, "hard"): (100, 1000),
        (11, "hard"): (100, 1000),
        (12, "hard"): (100, 2000),
    }

    key = (grade_level, difficulty)
    if key in ranges:
        return ranges[key]

    if difficulty == "easy":
        return (1, max(10, grade_level * 5))
    elif difficulty == "medium":
        return (10, max(50, grade_level * 20))
    else:
        return (50, max(200, grade_level * 100))


def _create_problem(operation: str, grade_level: int, difficulty: str) -> MathProblem:
    """Create a single math problem."""
    min_val, max_val = _get_number_range(grade_level, difficulty)

    if operation == "addition":
        a = random.randint(min_val, max_val)
        b = random.randint(min_val, max_val)
        answer = a + b
        question = f"{a} + {b} = ?"

    elif operation == "subtraction":
        a = random.randint(min_val, max_val)
        b = random.randint(min_val, a)  # Ensure non-negative result
        answer = a - b
        question = f"{a} - {b} = ?"

    elif operation == "multiplication":
        if difficulty == "easy":
            a = random.randint(1, 10)
            b = random.randint(1, 10)
        elif difficulty == "medium":
            a = random.randint(2, 12)
            b = random.randint(2, min(max_val // 10, 20))
        else:
            a = random.randint(2, 25)
            b = random.randint(2, 25)
        answer = a * b
        question = f"{a} × {b} = ?"

    elif operation == "division":
        if difficulty == "easy" or difficulty == "medium":
            b = random.randint(2, 10)
            answer = random.randint(1, max(max_val // b, 10))
        else:
            b = random.randint(2, 15)
            answer = random.randint(2, 25)
        a = b * answer  # Ensure clean division
        question = f"{a} ÷ {b} = ?"

    elif operation == "algebra":
        problem = _create_algebra_problem(grade_level, difficulty)
        return problem

    else:
        raise ValueError(f"Unknown operation: {operation}")

    return MathProblem(
        question_text=question,
        correct_answer=float(answer),
        operation=operation,
        difficulty=difficulty,
    )


def _get_algebra_types_for_grade(grade_level: int) -> list[AlgebraType]:
    """Determine which algebra problem types are appropriate for the grade level."""
    if grade_level <= 6:
        return [AlgebraType.ONE_STEP_ADD, AlgebraType.ONE_STEP_MULT]
    elif grade_level <= 8:
        return [
            AlgebraType.ONE_STEP_ADD,
            AlgebraType.ONE_STEP_MULT,
            AlgebraType.TWO_STEP,
        ]
    else:
        return [
            AlgebraType.TWO_STEP,
            AlgebraType.VARIABLE_BOTH_SIDES,
            AlgebraType.DISTRIBUTIVE,
        ]


def _create_algebra_problem(grade_level: int, difficulty: str) -> MathProblem:
    """Create an algebra problem appropriate for the grade level."""
    algebra_types = _get_algebra_types_for_grade(grade_level)
    algebra_type = random.choice(algebra_types)

    if algebra_type == AlgebraType.ONE_STEP_ADD:
        # x + a = b  or  x - a = b
        x = random.randint(1, 20 if difficulty != "hard" else 50)
        a = random.randint(1, 15 if difficulty != "hard" else 30)
        if random.choice([True, False]):
            b = x + a
            question = f"x + {a} = {b}"
        else:
            b = x - a
            if b < 0:
                # Ensure non-negative right side for easier grades
                b = x + a
                question = f"x + {a} = {b}"
            else:
                question = f"x - {a} = {b}"
        answer = x

    elif algebra_type == AlgebraType.ONE_STEP_MULT:
        # ax = b
        x = random.randint(1, 12 if difficulty != "hard" else 25)
        a = random.randint(2, 10 if difficulty != "hard" else 15)
        b = a * x
        question = f"{a}x = {b}"
        answer = x

    elif algebra_type == AlgebraType.TWO_STEP:
        # ax + b = c  or  ax - b = c
        x = random.randint(1, 15 if difficulty != "hard" else 30)
        a = random.randint(2, 8 if difficulty != "hard" else 12)
        b = random.randint(1, 10 if difficulty != "hard" else 20)
        if random.choice([True, False]):
            c = a * x + b
            question = f"{a}x + {b} = {c}"
        else:
            c = a * x - b
            if c < 0:
                c = a * x + b
                question = f"{a}x + {b} = {c}"
            else:
                question = f"{a}x - {b} = {c}"
        answer = x

    elif algebra_type == AlgebraType.VARIABLE_BOTH_SIDES:
        # ax + b = cx + d  where a != c
        x = random.randint(1, 15)
        a = random.randint(2, 8)
        c = random.randint(1, a - 1)  # Ensure a > c so coefficient is positive
        b = random.randint(1, 20)
        d = (a - c) * x + b  # Solve: ax + b = cx + d => (a-c)x = d - b => d = (a-c)x + b
        question = f"{a}x + {b} = {c}x + {d}"
        answer = x

    elif algebra_type == AlgebraType.DISTRIBUTIVE:
        # a(x + b) = c
        x = random.randint(1, 12)
        a = random.randint(2, 6)
        b = random.randint(1, 10)
        c = a * (x + b)
        question = f"{a}(x + {b}) = {c}"
        answer = x

    else:
        # Fallback to simple one-step
        x = random.randint(1, 20)
        a = random.randint(1, 15)
        b = x + a
        question = f"x + {a} = {b}"
        answer = x

    return MathProblem(
        question_text=question,
        correct_answer=float(answer),
        operation="algebra",
        difficulty=difficulty,
    )
