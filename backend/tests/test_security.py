import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient
from jose import jwt

from app import auth, database
from app.main import app

FRONTEND = "http://localhost:3004"
EVIL = "https://evil.example"
STRONG_KEY = "k" * 48


class SecurityTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = TemporaryDirectory()
        tmp = Path(self._tmp.name)
        self._patches = [
            patch.object(database, "DB_PATH", str(tmp / "test.db")),
            patch.dict(os.environ, {"JWT_SECRET_KEY": STRONG_KEY}),
            patch.object(auth, "_setup_code", "test-setup-code"),
        ]
        for p in self._patches:
            p.start()
        auth.get_secret_key.cache_clear()
        database.init_db()
        self.client = TestClient(app, base_url="http://localhost:8000")

    def tearDown(self):
        for p in reversed(self._patches):
            p.stop()
        auth.get_secret_key.cache_clear()
        self._tmp.cleanup()

    def _setup_admin(self, **headers):
        return self.client.post(
            "/api/admin/setup",
            json={"username": "parent", "password": "hunter22", "setup_code": "test-setup-code"},
            headers=headers,
        )


class CorsAndOriginTest(SecurityTestCase):
    """sfind-a5ea026a78eb455fb87b034439bc6131: wildcard CORS / no Host or Origin check."""

    def test_foreign_origin_gets_no_cors_header(self):
        res = self.client.get("/api/tests", headers={"Origin": EVIL})
        self.assertEqual(res.status_code, 200)
        self.assertNotIn("access-control-allow-origin", res.headers)

    def test_frontend_origin_allowed_without_credentials(self):
        res = self.client.get("/api/tests", headers={"Origin": FRONTEND})
        self.assertEqual(res.headers["access-control-allow-origin"], FRONTEND)
        self.assertNotIn("access-control-allow-credentials", res.headers)

    def test_foreign_preflight_rejected(self):
        res = self.client.options(
            "/api/admin/setup",
            headers={"Origin": EVIL, "Access-Control-Request-Method": "POST"},
        )
        self.assertNotIn("access-control-allow-origin", res.headers)

    def test_foreign_host_rejected(self):
        res = self.client.get("/api/tests", headers={"Host": "evil.example"})
        self.assertEqual(res.status_code, 400)

    def test_foreign_origin_write_rejected(self):
        with database.get_db() as conn:
            test_id = conn.execute(
                """INSERT INTO tests (student_name, age, grade_level, num_questions, total_questions)
                   VALUES ('Kid', 8, 3, 5, 5)"""
            ).lastrowid
        res = self.client.delete(f"/api/tests/{test_id}", headers={"Origin": EVIL})
        self.assertEqual(res.status_code, 403)
        res = self.client.delete(f"/api/tests/{test_id}", headers={"Origin": "null"})
        self.assertEqual(res.status_code, 403)
        with database.get_db() as conn:
            self.assertIsNotNone(
                conn.execute("SELECT id FROM tests WHERE id = ?", (test_id,)).fetchone()
            )
        res = self.client.delete(f"/api/tests/{test_id}", headers={"Origin": FRONTEND})
        self.assertEqual(res.status_code, 200)

    def test_same_origin_docs_write_allowed(self):
        res = self._setup_admin(Origin="http://localhost:8000")
        self.assertEqual(res.status_code, 200)

    def test_foreign_origin_cannot_claim_admin(self):
        self.assertEqual(self._setup_admin(Origin=EVIL).status_code, 403)


class AdminSetupCodeTest(SecurityTestCase):
    """sfind-4adfbf9c4fa345f0835eaa477708d8b1: unauthenticated first-run admin setup."""

    def test_setup_without_or_with_wrong_code_rejected(self):
        for body in (
            {"username": "mallory", "password": "hunter22"},
            {"username": "mallory", "password": "hunter22", "setup_code": "wrong"},
        ):
            self.assertEqual(self.client.post("/api/admin/setup", json=body).status_code, 403)
        self.assertFalse(self.client.get("/api/admin/status").json()["admin_exists"])

    def test_setup_with_code_succeeds_once(self):
        res = self._setup_admin()
        self.assertEqual(res.status_code, 200)
        self.assertIsNone(auth.get_setup_code())
        with database.get_db() as conn:
            conn.execute("DELETE FROM admins")
        self.assertEqual(self._setup_admin().status_code, 403)


class JwtSecretTest(SecurityTestCase):
    """sfind-5a42bea6deec4cb2a690fbde88f0e205: hardcoded JWT fallback secret."""

    def _forged(self, key):
        return jwt.encode({"sub": "parent"}, key, algorithm="HS256")

    def test_token_signed_with_old_default_rejected(self):
        self.assertEqual(self._setup_admin().status_code, 200)
        for key in ("math-test-generator-secret-key-change-me", "your-secret-key-here"):
            res = self.client.get(
                "/api/admin/verify",
                headers={"Authorization": f"Bearer {self._forged(key)}"},
            )
            self.assertEqual(res.status_code, 401)

    def test_placeholder_or_short_env_key_refused(self):
        for bad in ("math-test-generator-secret-key-change-me", "your-secret-key-here", "short"):
            auth.get_secret_key.cache_clear()
            with patch.dict(os.environ, {"JWT_SECRET_KEY": bad}):
                with self.assertRaises(RuntimeError):
                    auth.get_secret_key()

    def test_missing_env_key_generates_and_persists_random_key(self):
        secret_file = Path(self._tmp.name) / ".jwt_secret"
        env = {"JWT_SECRET_KEY": "", "JWT_SECRET_FILE": str(secret_file)}
        with patch.dict(os.environ, env):
            auth.get_secret_key.cache_clear()
            key = auth.get_secret_key()
            self.assertGreaterEqual(len(key), auth.MIN_SECRET_KEY_LENGTH)
            self.assertNotIn(key, auth.PLACEHOLDER_SECRET_KEYS)
            self.assertEqual(secret_file.read_text(), key)
            self.assertEqual(secret_file.stat().st_mode & 0o777, 0o600)
            auth.get_secret_key.cache_clear()
            self.assertEqual(auth.get_secret_key(), key)

    def test_login_unknown_user_runs_dummy_bcrypt(self):
        with patch.object(auth.bcrypt, "checkpw", wraps=auth.bcrypt.checkpw) as checkpw:
            res = self.client.post(
                "/api/admin/login", json={"username": "nobody", "password": "x"}
            )
        self.assertEqual(res.status_code, 401)
        self.assertEqual(checkpw.call_count, 1)


if __name__ == "__main__":
    unittest.main()
