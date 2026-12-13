import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from app import main
from app.math_generator import MathProblem
from app.spelling_generator import SpellingWord

MATH = "/api/tests"
SPELLING = "/api/spelling/tests"
STUDENT = {"student_name": "Ada & Sam", "age": 10, "grade_level": 5}
scenarios("features/student_tests.feature")


@pytest.fixture
def fixed_generators(monkeypatch):
    monkeypatch.setattr(
        main, "generate_problems",
        lambda **_: [MathProblem("Three groups of four?", 12, "word_problem", "medium", "3*4")]
        + [MathProblem("1 + 1 = ?", 2, "addition", "easy") for _ in range(4)],
    )
    monkeypatch.setattr(
        main, "generate_spelling_list",
        lambda **_: [SpellingWord(word, "A hint", "easy") for word in ("apple", "pear", "plum", "peach", "melon")],
    )


def create_attempt(client, path, **overrides):
    response = client.post(path, json={**STUDENT, **overrides})
    assert response.status_code == 200, response.text
    return response.json()


def math_answers(attempt):
    return [
        {"question_id": question["id"], "student_answer": question["correct_answer"]}
        for question in attempt["questions"]
    ]


@given("a fixed problem set and a valid math test request", target_fixture="attempt")
@given("a math word problem with equation 3*4", target_fixture="attempt")
def math_attempt(client, fixed_generators):
    attempt = create_attempt(client, MATH, num_questions=5)
    assert len(attempt["questions"]) == 5
    assert not attempt["completed"]
    return attempt


@when("the student completes, finds, retakes and deletes the math test")
def math_lifecycle(client, attempt, state):
    path = f"{MATH}/{attempt['id']}"
    answers = math_answers(attempt)
    answers[-1]["student_answer"] = -1
    state["submitted"] = client.post(f"{path}/submit", json={"answers": answers})
    state["history"] = client.get(MATH, params={"student_name": "Ada &"})
    state["retake"] = client.post(f"{path}/retake")
    state["deletion"] = client.delete(path)


@then("history reflects the score and only the deleted attempt is unavailable")
def math_history(client, attempt, state):
    for response in state.values():
        assert response.status_code == 200, response.text
    result = state["submitted"].json()
    assert result["score"] == 4 and result["completed"]
    assert result["completed_at"]
    entry, = state["history"].json()
    assert (entry["id"], entry["percentage"]) == (attempt["id"], 80)
    retake = state["retake"].json()
    assert retake["id"] != attempt["id"]
    assert retake["student_name"] == attempt["student_name"]
    assert not retake["completed"]
    assert client.get(f"{MATH}/{attempt['id']}").status_code == 404
    assert client.get(f"{MATH}/{retake['id']}").status_code == 200


@when(parsers.parse('the student submits the right number with "{equation}"'))
def submit_equation(client, attempt, equation, state):
    answers = math_answers(attempt)
    answers[0]["student_equation"] = equation
    state["response"] = client.post(f"{MATH}/{attempt['id']}/submit", json={"answers": answers})


@then(parsers.parse('equation feedback is "{feedback}" and the numeric score stays correct'))
def equation_feedback(feedback, state):
    result = state["response"]
    assert result.status_code == 200, result.text
    assert result.json()["score"] == 5
    assert result.json()["questions"][0]["equation_correct"] is (feedback == "correct")


@given(parsers.parse("two incomplete {subject} tests"))
def two_tests(client, fixed_generators, subject, state):
    if subject == "math":
        path, count, items, id_key, answer = MATH, "num_questions", "questions", "question_id", 12
    else:
        path, count, items, id_key, answer = SPELLING, "num_words", "words", "word_id", "apple"
    first = create_attempt(client, path, **{count: 5})
    second = create_attempt(client, path, **{count: 5})
    state["path"] = f"{path}/{first['id']}"
    state["items"] = items
    state["valid"] = [{id_key: item["id"], "student_answer": answer} for item in first[items]]
    state["foreign"] = {id_key: second[items][0]["id"], "student_answer": answer}


@when("the student sends duplicate, foreign, and excessive answers")
def invalid_submissions(client, state):
    answers = state["valid"]
    responses = []
    for invalid in ([answers[0]] * 2, [answers[0], state["foreign"]], [*answers, state["foreign"]]):
        rejected = client.post(f"{state['path']}/submit", json={"answers": invalid})
        snapshot = client.get(state["path"])
        responses.append((rejected, snapshot))
    state["responses"] = responses


@then("invalid submissions leave the attempt unchanged and completion prevents resubmission")
def unchanged_attempt(client, state):
    for rejected, snapshot in state["responses"]:
        assert rejected.status_code == 400, rejected.text
        assert snapshot.status_code == 200, snapshot.text
        attempt = snapshot.json()
        assert not attempt["completed"]
        assert all(item["student_answer"] is None for item in attempt[state["items"]])
    path = f"{state['path']}/submit"
    assert client.post(path, json={"answers": state["valid"]}).status_code == 200
    assert client.post(path, json={"answers": state["valid"]}).status_code == 400


@given("a fixed spelling list and a valid spelling test request", target_fixture="spelling_attempt")
def create_spelling_attempt(client, fixed_generators):
    return create_attempt(client, SPELLING, num_words=5)


@when("the student submits mixed-case, padded, and misspelled answers and retakes the test")
def spelling_lifecycle(client, spelling_attempt, state):
    path = f"{SPELLING}/{spelling_attempt['id']}"
    answers = [
        {"word_id": word["id"], "student_answer": answer}
        for word, answer in zip(spelling_attempt["words"], (" aPpLe ", "PEAR", "plumm", "Peach", "melon"), strict=True)
    ]
    state["submission"] = client.post(f"{path}/submit", json={"answers": answers})
    state["retake"] = client.post(f"{path}/retake")


@then("persisted spelling results show the correct score and a distinct incomplete retake")
def spelling_history(client, spelling_attempt, state):
    assert state["submission"].status_code == state["retake"].status_code == 200
    original_id = spelling_attempt["id"]
    rating = client.get(f"{SPELLING}/{original_id}").json()
    assert rating["completed"] and rating["score"] == 4
    assert rating["words"][0]["student_answer"] == "aPpLe"
    assert [word["is_correct"] for word in rating["words"]] == [True, True, False, True, True]
    retake = state["retake"].json()
    assert retake["id"] != original_id and not retake["completed"]
    history = client.get(SPELLING, params={"student_name": "Ada &"}).json()
    assert {item["id"]: item["percentage"] for item in history} == {original_id: 80, retake["id"]: 0}
    assert client.delete(f"{SPELLING}/{original_id}").status_code == 200
    assert client.get(f"{SPELLING}/{original_id}").status_code == 404


@when(parsers.parse("a {subject} create request uses an out-of-range question count"))
def invalid_count(client, subject, state):
    path, field, too_many = (MATH, "num_questions", 51) if subject == "math" else (SPELLING, "num_words", 31)
    state["path"] = path
    state["responses"] = [client.post(path, json={**STUDENT, field: count}) for count in (4, too_many)]


@then("the API returns a validation error without creating a test")
def invalid_create(client, state):
    assert [response.status_code for response in state["responses"]] == [422, 422]
    assert client.get(state["path"]).json() == []
