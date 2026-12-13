"""Math problem generation engine.

Generates grade-appropriate math problems across six operation types:
arithmetic (addition, subtraction, multiplication, division), algebra,
and word problems.  Algebra complexity scales from one-step equations
(grades 5-6) to distributive and variable-both-sides problems (grades 9-12).
Word problems use OpenAI for creative variety with a template fallback.
"""

import logging
import random
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from enum import Enum

from app.openai_client import generate_word_problem

logger = logging.getLogger(__name__)

_MAX_OPENAI_WORKERS = 8


class AlgebraType(Enum):
    """Supported algebra equation patterns, ordered by difficulty."""
    ONE_STEP_ADD = "one_step_add"        # x + a = b
    ONE_STEP_MULT = "one_step_mult"      # ax = b
    TWO_STEP = "two_step"                # ax + b = c
    VARIABLE_BOTH_SIDES = "var_both"     # ax + b = cx + d
    DISTRIBUTIVE = "distributive"        # a(x + b) = c


@dataclass
class MathProblem:
    """A single generated math problem with its correct answer metadata."""
    question_text: str
    correct_answer: float
    operation: str       # e.g. "addition", "algebra", "word_problem"
    difficulty: str      # "easy", "medium", or "hard"
    correct_equation: str | None = None  # Only set for word problems


def generate_problems(age: int, grade_level: int, num_questions: int) -> list[MathProblem]:
    """Generate math problems appropriate for the given age and grade level."""
    operations = _get_operations_for_grade(grade_level)
    difficulties = _get_difficulty_for_grade(grade_level)
    specs = [(random.choice(operations), random.choice(difficulties)) for _ in range(num_questions)]

    # Word problems each make a blocking OpenAI call, so run them concurrently
    # instead of one after another.
    word_indices = [i for i, (op, _) in enumerate(specs) if op == "word_problem"]
    problems: list[MathProblem | None] = [None] * num_questions
    if len(word_indices) > 1:
        with ThreadPoolExecutor(max_workers=min(len(word_indices), _MAX_OPENAI_WORKERS)) as pool:
            futures = {
                i: pool.submit(_create_problem, specs[i][0], grade_level, specs[i][1])
                for i in word_indices
            }
            for i, (operation, difficulty) in enumerate(specs):
                if i not in futures:
                    problems[i] = _create_problem(operation, grade_level, difficulty)
            for i, future in futures.items():
                problems[i] = future.result()
    else:
        for i, (operation, difficulty) in enumerate(specs):
            problems[i] = _create_problem(operation, grade_level, difficulty)

    return problems


def _get_operations_for_grade(grade_level: int) -> list[str]:
    """Determine which operations are appropriate for the grade level."""
    if grade_level <= 2:
        return ["addition", "subtraction", "word_problem"]
    elif grade_level <= 4:
        return ["addition", "subtraction", "multiplication", "word_problem"]
    elif grade_level <= 6:
        return ["addition", "subtraction", "multiplication", "division", "algebra", "word_problem"]
    else:
        return ["addition", "subtraction", "multiplication", "division", "algebra", "word_problem"]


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

    elif operation == "word_problem":
        problem = _create_word_problem(grade_level, difficulty)
        return problem

    else:
        raise ValueError(f"Unknown operation: {operation}")

    return MathProblem(
        question_text=question,
        correct_answer=float(answer),
        operation=operation,
        difficulty=difficulty,
    )


# Built-in word problem templates keyed by arithmetic operation.
# Each template has placeholder tokens ({a}, {b}, {name}, {item}, etc.)
# that are filled in at runtime with random values and names.
_WORD_PROBLEM_TEMPLATES: dict[str, list[dict[str, str]]] = {
    "addition": [
        {
            "template": "{name} has {a} {item}. {name2} gives {name} {b} more {item}. How many {item} does {name} have now?",
            "items": "apples,books,stickers,marbles,coins,candies,pencils,crayons,toys,flowers",
        },
        {
            "template": "There are {a} {animal} in a field. {b} more {animal} join them. How many {animal} are there in total?",
            "items": "sheep,cows,horses,chickens,ducks,rabbits,birds,dogs,cats,butterflies",
        },
        {
            "template": "{name} read {a} pages on Monday and {b} pages on Tuesday. How many pages did {name} read in total?",
            "items": "",
        },
        {
            "template": "A store sold {a} {item} in the morning and {b} {item} in the afternoon. How many {item} were sold in total?",
            "items": "shirts,hats,shoes,bags,jackets,scarves,toys,games,books,cups",
        },
    ],
    "subtraction": [
        {
            "template": "{name} has {a} {item}. {name} gives {b} {item} to {name2}. How many {item} does {name} have left?",
            "items": "apples,books,stickers,marbles,coins,candies,pencils,crayons,toys,flowers",
        },
        {
            "template": "There are {a} {animal} in a barn. {b} {animal} walk away. How many {animal} are left in the barn?",
            "items": "sheep,cows,horses,chickens,ducks,rabbits,cats,dogs,pigs,goats",
        },
        {
            "template": "{name} had {a} points in a game. {name} lost {b} points. How many points does {name} have now?",
            "items": "",
        },
        {
            "template": "A parking lot has {a} cars. {b} cars drive away. How many cars are still in the parking lot?",
            "items": "",
        },
    ],
    "multiplication": [
        {
            "template": "{name} has {a} bags of {item}. Each bag has {b} {item}. How many {item} does {name} have in total?",
            "items": "apples,oranges,cookies,candies,marbles,stickers,coins,beads,buttons,grapes",
        },
        {
            "template": "There are {a} rows of chairs. Each row has {b} chairs. How many chairs are there in total?",
            "items": "",
        },
        {
            "template": "{name} earns ${b} per hour. If {name} works for {a} hours, how much money does {name} earn?",
            "items": "",
        },
        {
            "template": "A box holds {b} {item}. If there are {a} boxes, how many {item} are there altogether?",
            "items": "pencils,crayons,markers,erasers,clips,balls,blocks,cards,stamps,coins",
        },
    ],
    "division": [
        {
            "template": "{name} has {a} {item} to share equally among {b} friends. How many {item} does each friend get?",
            "items": "cookies,candies,stickers,marbles,cards,toys,apples,oranges,cupcakes,prizes",
        },
        {
            "template": "There are {a} students that need to be split into {b} equal groups. How many students are in each group?",
            "items": "",
        },
        {
            "template": "{name} drove {a} miles over {b} days, driving the same distance each day. How many miles did {name} drive each day?",
            "items": "",
        },
        {
            "template": "A factory produced {a} {item} and packed them into boxes of {b}. How many boxes were needed?",
            "items": "widgets,parts,bottles,cans,packages,units,items,products,pieces,components",
        },
    ],
}

# Pool of character names used in template-based word problems.
_NAMES = ["Emma", "Liam", "Olivia", "Noah", "Ava", "James", "Sophia", "Lucas", "Mia", "Ethan"]


def _create_word_problem(grade_level: int, difficulty: str) -> MathProblem:
    """Create a word problem appropriate for the grade level.

    Tries OpenAI first for creative, varied problems. Falls back to
    built-in templates if the API key is not configured or the call fails.
    """
    # Pick an underlying operation based on grade
    if grade_level <= 2:
        underlying_ops = ["addition", "subtraction"]
    elif grade_level <= 4:
        underlying_ops = ["addition", "subtraction", "multiplication"]
    else:
        underlying_ops = ["addition", "subtraction", "multiplication", "division"]

    underlying_op = random.choice(underlying_ops)

    # --- Try OpenAI first ---
    ai_result = generate_word_problem(grade_level, difficulty, underlying_op)
    if ai_result is not None:
        logger.info("Using OpenAI-generated word problem")
        return MathProblem(
            question_text=ai_result["question"],
            correct_answer=float(ai_result["answer"]),
            operation="word_problem",
            difficulty=difficulty,
            correct_equation=ai_result.get("equation"),
        )

    # --- Fallback: template-based generation ---
    logger.info("Falling back to template-based word problem")
    min_val, max_val = _get_number_range(grade_level, difficulty)

    if underlying_op == "addition":
        a = random.randint(min_val, max_val)
        b = random.randint(min_val, max_val)
        answer = a + b

    elif underlying_op == "subtraction":
        a = random.randint(min_val, max_val)
        b = random.randint(min_val, a)
        answer = a - b

    elif underlying_op == "multiplication":
        if difficulty == "easy":
            a = random.randint(2, 8)
            b = random.randint(2, 8)
        elif difficulty == "medium":
            a = random.randint(2, 10)
            b = random.randint(2, 12)
        else:
            a = random.randint(2, 15)
            b = random.randint(2, 15)
        answer = a * b

    else:  # division
        if difficulty == "easy" or difficulty == "medium":
            b = random.randint(2, 8)
            answer = random.randint(2, max(max_val // b, 8))
        else:
            b = random.randint(2, 12)
            answer = random.randint(2, 20)
        a = b * answer

    # Build the equation string from the underlying operation
    op_symbols = {
        "addition": "+",
        "subtraction": "-",
        "multiplication": "×",
        "division": "÷",
    }
    op_symbol = op_symbols.get(underlying_op, "+")
    correct_equation = f"{a} {op_symbol} {b}"

    # Pick a template and fill it in
    templates = _WORD_PROBLEM_TEMPLATES[underlying_op]
    template_info = random.choice(templates)
    template = template_info["template"]

    name = random.choice(_NAMES)
    name2 = random.choice([n for n in _NAMES if n != name])

    item = ""
    if template_info["items"]:
        item = random.choice(template_info["items"].split(","))

    animal = ""
    if "{animal}" in template:
        animals = "sheep,cows,horses,chickens,ducks,rabbits,birds,dogs,cats,butterflies"
        animal = random.choice(animals.split(","))

    question = template.format(name=name, name2=name2, a=a, b=b, item=item, animal=animal)

    return MathProblem(
        question_text=question,
        correct_answer=float(answer),
        operation="word_problem",
        difficulty=difficulty,
        correct_equation=correct_equation,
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
