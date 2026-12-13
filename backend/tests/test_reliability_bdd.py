import json
import operator
import random
import re
from types import SimpleNamespace
from unittest.mock import Mock

from fastapi.testclient import TestClient
from openai import OpenAIError
from pytest_bdd import given, parsers, scenarios, then, when

from app import database, main, math_generator, openai_client, spelling_generator
from tests.test_student_tests_bdd import MATH, SPELLING, create_attempt, math_answers

scenarios("features/reliability.feature")
OPERATORS = {"+": operator.add, "-": operator.sub, "*": operator.mul, "×": operator.mul, "/": operator.truediv, "÷": operator.truediv}


def arithmetic(expression):
    left, symbol, right = re.fullmatch(r"(\d+)\s*([+*×/÷-])\s*(\d+)", expression.strip()).groups()
    return OPERATORS[symbol](int(left), int(right))


def linear_value(expression, x):
    if match := re.fullmatch(r"(\d+)\(x \+ (\d+)\)", expression):
        coefficient, offset = map(int, match.groups())
        return coefficient * (x + offset)
    if match := re.fullmatch(r"(\d*)x(?: ([+-]) (\d+))?", expression):
        coefficient, symbol, offset = match.groups()
        term = int(coefficient or 1) * x
        return OPERATORS[symbol](term, int(offset)) if symbol else term
    return int(expression)


@given("a legacy database with a math question and no equation columns")
def legacy_database():
    database.init_db()
    with database.get_db() as conn:
        conn.execute("INSERT INTO tests (id, student_name, age, grade_level, num_questions) VALUES (1, 'Ada', 10, 5, 5)")
        conn.execute(
            """INSERT INTO questions (test_id, question_text, correct_answer, operation, difficulty)
               VALUES (1, '2 + 2 = ?', 4, 'addition', 'easy')"""
        )
        for column in ("correct_equation", "student_equation", "equation_correct"):
            conn.execute(f"ALTER TABLE questions DROP COLUMN {column}")


@when("the application starts twice")
def restart_application(state):
    with TestClient(main.app, base_url="http://localhost:8000") as first:
        assert first.get("/healthz").status_code == 200
    with TestClient(main.app, base_url="http://localhost:8000") as second:
        state["response"] = second.get(f"{MATH}/1")


@then("equation columns exist and the original question is still available")
def migrated_database(state):
    with database.get_db() as conn:
        columns = {row["name"] for row in conn.execute("PRAGMA table_info(questions)")}
    assert {"correct_equation", "student_equation", "equation_correct"} <= columns
    assert state["response"].status_code == 200
    question, = state["response"].json()["questions"]
    assert (question["question_text"], question["correct_answer"], question["correct_equation"]) == ("2 + 2 = ?", 4, None)


@given("an incomplete math test and a database failure on its second answer write", target_fixture="attempt")
def fail_second_write(client, monkeypatch):
    monkeypatch.setattr(math_generator, "random", random.Random(1))
    attempt = create_attempt(client, MATH, num_questions=5)
    with database.get_db() as conn:
        conn.executescript(
            """CREATE TRIGGER reject_second_answer BEFORE UPDATE OF student_answer ON questions
               WHEN (SELECT COUNT(*) FROM questions
                     WHERE test_id = NEW.test_id AND student_answer IS NOT NULL) = 1
               BEGIN SELECT RAISE(ABORT, 'test induced write failure'); END;"""
        )
    return attempt


@when("the student submits a valid math test")
def submit_valid(client, attempt, state):
    state["response"] = client.post(f"{MATH}/{attempt['id']}/submit", json={"answers": math_answers(attempt)})


@then("the request fails and neither answers nor completion persist")
def verify_rollback(client, attempt, state):
    assert state["response"].status_code == 500
    response = client.get(f"{MATH}/{attempt['id']}")
    assert response.status_code == 200
    persisted = response.json()
    assert not persisted["completed"] and persisted["completed_at"] is None
    assert persisted["score"] == 0
    assert persisted["questions"] == attempt["questions"]


@given(parsers.parse("controlled randomness for grade {grade:d}"), target_fixture="grade")
def seeded_math(grade, monkeypatch):
    monkeypatch.setattr(math_generator, "random", random.Random(22))
    return grade


@when("the student creates a real math test")
def create_generated_math(client, grade, state):
    state["attempt"] = create_attempt(client, MATH, grade_level=grade, num_questions=50)


@then("the requested number of questions uses grade-appropriate operations with correct answers")
def verify_generated_math(grade, state):
    questions = state["attempt"]["questions"]
    allowed = {"addition", "subtraction", "word_problem"}
    if grade >= 3:
        allowed.add("multiplication")
    if grade >= 5:
        allowed.update({"division", "algebra"})
    assert len(questions) == 50
    assert {q["operation"] for q in questions} == allowed
    for question in questions:
        prompt, answer = question["question_text"], question["correct_answer"]
        if question["operation"] == "algebra":
            left, right = prompt.split(" = ")
            assert linear_value(left, answer) == linear_value(right, answer), prompt
        elif question["operation"] == "word_problem":
            assert arithmetic(question["correct_equation"]) == answer
        else:
            assert arithmetic(prompt.removesuffix(" = ?")) == answer


@given(parsers.parse("the provider returns {outcome} content"))
def provider_content(outcome, monkeypatch):
    monkeypatch.setattr(math_generator, "random", random.Random(11))
    monkeypatch.setattr(math_generator, "_get_operations_for_grade", lambda _: ["word_problem"])
    monkeypatch.setattr(spelling_generator, "random", random.Random(11))
    if outcome == "unavailable":
        return

    def respond(**kwargs):
        if outcome == "malformed":
            content = "{invalid json"
        elif kwargs["max_tokens"] == 200:
            content = json.dumps({"question": "Six apples plus five?", "answer": 11, "equation": "6+5"}) if outcome == "valid" else "{}"
        else:
            count = 5 if outcome == "valid" else 1
            content = json.dumps({"words": [{"word": f"provider-{index}", "hint": "provider hint"} for index in range(count)]})
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])

    mock_client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=respond)))
    monkeypatch.setattr(openai_client, "_get_client", lambda: mock_client)


@when("a student creates math word problems and a spelling test")
def create_with_provider(client, state):
    state["math"] = create_attempt(client, MATH, num_questions=5)
    state["spelling"] = create_attempt(client, SPELLING, num_words=5)


@then("templates supply the full requested set of usable problems and words")
def fallback_content(state):
    questions, words = state["math"]["questions"], state["spelling"]["words"]
    assert len(questions) == len(words) == 5
    for question in questions:
        assert question["question_text"] and question["operation"] == "word_problem"
        assert arithmetic(question["correct_equation"]) == question["correct_answer"]
    assert all(word["word"] and word["hint"] and not word["word"].startswith("provider-") for word in words)


@then("provider-generated questions and words are persisted")
def generated_content(client, state):
    math, spelling = state["math"], state["spelling"]
    questions = client.get(f"{MATH}/{math['id']}").json()["questions"]
    assert len(questions) == 5
    assert all((q["question_text"], q["correct_answer"], q["correct_equation"]) == ("Six apples plus five?", 11, "6+5") for q in questions)
    words = client.get(f"{SPELLING}/{spelling['id']}").json()["words"]
    assert [word["word"] for word in words] == [f"provider-{index}" for index in range(5)]


@given("a provider that can pronounce one spelling word but not another")
def tts_provider(monkeypatch, state):
    def pronounce(*, input, **kwargs):
        if input != "apple":
            raise OpenAIError("simulated TTS failure")
        return SimpleNamespace(content=b"ID3\x00fake-mp3")

    speech = Mock(side_effect=pronounce)
    fake_client = SimpleNamespace(audio=SimpleNamespace(speech=SimpleNamespace(create=speech)))
    monkeypatch.setattr(openai_client, "_get_client", lambda: fake_client)
    state["speech"] = speech


@when("the student requests pronunciations")
def request_tts(client, state):
    with database.get_db() as conn:
        test_id = conn.execute(
            "INSERT INTO spelling_tests (student_name, age, grade_level, num_words) VALUES ('Ada', 10, 5, 2)"
        ).lastrowid
        apple, pear = (
            conn.execute(
                "INSERT INTO spelling_words (test_id, word, difficulty) VALUES (?, ?, 'easy')", (test_id, word)
            ).lastrowid
            for word in ("apple", "pear")
        )
    state["available"] = client.get(f"/api/spelling/words/{apple}/tts")
    state["unavailable"] = client.get(f"/api/spelling/words/{pear}/tts")


@then("available audio is served as cacheable MP3 and unavailable audio returns 404")
def verify_audio(state):
    assert state["available"].status_code == 200
    assert state["available"].content == b"ID3\x00fake-mp3"
    assert state["available"].headers["content-type"] == "audio/mpeg"
    assert state["available"].headers["cache-control"] == "private, max-age=86400"
    assert state["unavailable"].status_code == 404
    assert [call.kwargs["input"] for call in state["speech"].call_args_list] == ["apple", "pear"]
