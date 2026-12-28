from datetime import datetime, timedelta, timezone

import jwt
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from app import auth, database

BILLS = "/api/admin/bills"
scenarios("features/billing.feature")


@when("the first admin sets up the account and logs in")
def setup_and_login(client, credentials, state):
    setup = client.post("/api/admin/setup", json=credentials)
    assert setup.status_code == 200, setup.text
    assert setup.json()["username"] == credentials["username"]
    login = client.post("/api/admin/login", json=credentials)
    assert login.status_code == 200, login.text
    state["token"] = login.json()["access_token"]


@then("the token verifies and repeated setup and bad credentials are rejected")
def verify_admin(client, credentials, state):
    response = client.get(
        "/api/admin/verify",
        headers={"Authorization": f"Bearer {state['token']}"},
    )
    assert response.status_code == 200
    assert response.json() == {"authenticated": True, "username": credentials["username"]}
    assert client.get("/api/admin/status").json() == {"admin_exists": True}
    assert client.post("/api/admin/setup", json=credentials).status_code == 400
    assert client.post("/api/admin/login", json={**credentials, "password": "wrong"}).status_code == 401


@pytest.fixture
def bill_id(client):
    with database.get_db() as conn:
        return conn.execute(
            """INSERT INTO allowance_bills
               (student_name, period_start, period_end, earned_amount, total_due)
               VALUES ('Student', '2026-04-13', '2026-04-19', 1, 1)"""
        ).lastrowid


@given("an existing unpaid bill")
def existing_bill(client, admin_headers, bill_id):
    response = client.post(f"{BILLS}/{bill_id}/unpay", headers=admin_headers)
    assert response.status_code == 400


@given(parsers.parse("an unpaid bill and a {token} admin token"))
def unauthorized_headers(token, admin_headers, credentials, bill_id, state):
    headers = {}
    if token == "malformed":
        headers = {"Authorization": "Bearer not-a-jwt"}
    elif token == "expired":
        expired = jwt.encode(
            {"sub": credentials["username"], "exp": datetime.now(timezone.utc) - timedelta(days=1)},
            auth.get_secret_key(),
            algorithm=auth.ALGORITHM,
        )
        headers = {"Authorization": f"Bearer {expired}"}
    elif token == "deleted-admin":
        headers = admin_headers
        with database.get_db() as conn:
            conn.execute("DELETE FROM admins WHERE username = ?", (credentials["username"],))
    state["headers"] = headers


@when("administrative reads and bill mutations are attempted")
def request_protected_routes(client, bill_id, state):
    headers = state["headers"]
    state["responses"] = [
        client.get("/api/admin/verify", headers=headers),
        client.get("/api/admin/allowance", headers=headers),
        client.get(BILLS, headers=headers),
        client.get(f"{BILLS}/history", headers=headers),
        client.post(f"{BILLS}/{bill_id}/pay", headers=headers),
        client.post(f"{BILLS}/{bill_id}/unpay", headers=headers),
        client.post(f"{BILLS}/{bill_id}/adjust", headers=headers, json={"amount": 0.5}),
    ]


@then("all requests return unauthorized without changing the ledger")
def unauthorized_requests(state, bill_id):
    for response in state["responses"]:
        assert response.status_code == 401, response.text
    with database.get_db() as conn:
        bill = conn.execute("SELECT paid, adjustment, total_due FROM allowance_bills WHERE id = ?", (bill_id,)).fetchone()
        assert tuple(bill) == (0, 0, 1)
        assert conn.execute("SELECT COUNT(*) FROM allowance_transactions").fetchone()[0] == 0


@given("mixed math and spelling attempts across a week boundary")
def seed_attempts(client):
    math = [
        ("2026-04-13T00:00:00", 1, 1, 3),
        ("2026-04-19T23:59:59", 1, 10, 5),
        ("2026-04-12T23:59:59", 1, 5, 5),
        ("2026-04-20T00:00:00", 1, 5, 5),
        ("2026-04-15T12:00:00", 0, 5, 5),
    ]
    with database.get_db() as conn:
        conn.executemany(
            """INSERT INTO tests (student_name, age, grade_level, num_questions,
                                  completed_at, completed, score, total_questions)
               VALUES ('Student', 10, 5, 5, ?, ?, ?, ?)""",
            math,
        )
        conn.execute(
            """INSERT INTO spelling_tests (student_name, age, grade_level, num_words,
                                           completed, completed_at, score, total_words)
               VALUES ('Student', 10, 5, 5, 1, '2026-04-19T09:00:00', 1, 3)"""
        )


@when("the current bill is generated twice")
def generate_week(client, admin_headers, state):
    state["responses"] = [
        client.get(BILLS, headers=admin_headers),
        client.get(BILLS, headers=admin_headers),
        client.get(f"{BILLS}/history", headers=admin_headers),
    ]


@pytest.mark.parametrize("path", [BILLS, f"{BILLS}/history"])
@pytest.mark.parametrize("existing_bill", [False, True])
def test_billing_summary_head_does_not_sync_ledger(client, admin_headers, path, existing_bill):
    seed_attempts(client)
    with database.get_db() as conn:
        if existing_bill:
            conn.execute(
                """INSERT INTO allowance_bills
                   (student_name, period_start, period_end, earned_amount, total_due)
                   VALUES ('Student', '2026-04-13', '2026-04-19', 1, 1)"""
            )
        before = conn.execute("SELECT * FROM allowance_bills").fetchall()

    for headers in (admin_headers, {}):
        response = client.head(path, headers=headers)
        assert response.status_code == 405
        assert response.headers["allow"] == "GET"
        assert response.content == b""

    with database.get_db() as conn:
        assert conn.execute("SELECT * FROM allowance_bills").fetchall() == before
        assert conn.execute("SELECT COUNT(*) FROM allowance_transactions").fetchone()[0] == 0


@then("only eligible earnings are billed once and summaries agree")
def check_earnings(client, admin_headers, state):
    ids = set()
    for response in state["responses"]:
        assert response.status_code == 200, response.text
        summary = response.json()
        bill, = summary["bills"]
        ids.add(bill["id"])
        assert (bill["period_start"], bill["period_end"]) == ("2026-04-13", "2026-04-19")
        assert bill["earned_amount"] == bill["total_due"] == summary["total_unpaid"] == 1.66
        assert summary["total_paid"] == 0
    assert len(ids) == 1
    with database.get_db() as conn:
        assert conn.execute("SELECT COUNT(*) FROM allowance_bills").fetchone()[0] == 1

    admin = client.get("/api/admin/allowance", params={"student_name": "Student"}, headers=admin_headers)
    student = client.get("/api/student/allowance/Student")
    assert admin.status_code == student.status_code == 200
    assert admin.json()["total_allowance"] == student.json()["total_allowance"] == 3.66
    assert client.get("/api/student/allowance/Unknown").json()["total_allowance"] == 0


def test_admin_allowance_preserves_mixed_breakdown_and_totals(client, admin_headers):
    with database.get_db() as conn:
        conn.executemany(
            """INSERT INTO tests
               (student_name, age, grade_level, num_questions, score, total_questions,
                completed, created_at)
               VALUES (?, 10, 5, 5, ?, ?, ?, ?)""",
            [
                ("Zoe", 1, 4, 1, "2026-04-15"),
                ("Ava", 9, 5, 1, "2026-04-15"),
                ("Ava", 0, 0, 1, "2026-04-14"),
                ("Ava", 5, 5, 0, "2026-04-16"),
            ],
        )
        conn.execute(
            """INSERT INTO spelling_tests
               (student_name, age, grade_level, num_words, score, total_words,
                completed, created_at, completed_at)
               VALUES ('Ava', 10, 5, 5, 1, 3, 1, '2026-04-15', '2026-04-16')"""
        )

    def get_summary(**params):
        response = client.get("/api/admin/allowance", headers=admin_headers, params=params)
        assert response.status_code == 200
        return response.json()

    summary = get_summary()
    assert (summary["total_tests"], summary["total_allowance"]) == (4, 1.58)
    ava, zoe = summary["students"]
    assert (ava["student_name"], zoe["student_name"]) == ("Ava", "Zoe")
    assert (ava["total_tests"], ava["total_allowance"], ava["average_percentage"]) == (3, 1.33, 71.1)
    assert [
        (test["test_type"], test["created_at"], test["completed_at"], test["percentage"], test["allowance"])
        for test in ava["tests"]
    ] == [
        ("math", "2026-04-15", None, 180.0, 1.0),
        ("spelling", "2026-04-15", "2026-04-16", 33.3, 0.33),
        ("math", "2026-04-14", None, 0.0, 0.0),
    ]
    assert get_summary(student_name="AV") == {
        "total_allowance": 1.33, "total_tests": 3, "students": [ava],
    }
    assert get_summary(student_name="missing") == {
        "total_allowance": 0.0, "total_tests": 0, "students": [],
    }


@when("an admin pays twice and reverses twice")
def pay_and_reverse(client, admin_headers, bill_id, state):
    state["responses"] = [
        client.post(f"{BILLS}/{bill_id}/{action}", headers=admin_headers)
        for action in ("pay", "pay", "unpay", "unpay")
    ]


@then("the ledger records one payment and one matching reversal")
def check_payment_and_reversal(state, bill_id):
    assert [r.status_code for r in state["responses"]] == [200, 400, 200, 400]
    assert state["responses"][0].json()["paid"] is True
    bill = state["responses"][2].json()
    assert bill["paid"] is False and bill["paid_at"] is None
    with database.get_db() as conn:
        ledger = conn.execute(
            "SELECT transaction_type, amount FROM allowance_transactions WHERE bill_id = ? ORDER BY id",
            (bill_id,),
        ).fetchall()
    assert [tuple(row) for row in ledger] == [("payment", 1), ("undo_payment", -1)]


@when("an admin increases and decreases the bill and tries to make it negative")
def adjust_bill(client, admin_headers, bill_id, state):
    state["responses"] = [
        client.post(f"{BILLS}/{bill_id}/adjust", headers=admin_headers, json={"amount": amount, "note": note})
        for amount, note in [(0.35, "Bonus"), (-0.15, "Correction"), (-1.21, "Rejected")]
    ]


@then("the accepted adjustments are recorded and the rejected adjustment changes nothing")
def check_adjustments(state, bill_id):
    added, subtracted, rejected = state["responses"]
    assert added.status_code == subtracted.status_code == 200
    assert added.json()["total_due"] == 1.35
    assert subtracted.json()["total_due"] == 1.20
    assert rejected.status_code == 400
    with database.get_db() as conn:
        bill = conn.execute("SELECT adjustment, total_due FROM allowance_bills WHERE id = ?", (bill_id,)).fetchone()
        ledger = conn.execute(
            "SELECT transaction_type, amount, note FROM allowance_transactions WHERE bill_id = ? ORDER BY id",
            (bill_id,),
        ).fetchall()
    assert tuple(bill) == (0.20, 1.20)
    assert [tuple(row) for row in ledger] == [("add", 0.35, "Bonus"), ("subtract", -0.15, "Correction")]
