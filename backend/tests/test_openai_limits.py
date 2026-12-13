import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app import database, openai_client
from app.main import app


class OpenAICostLimitTest(unittest.TestCase):
    def setUp(self):
        self._tmp = TemporaryDirectory()
        tmp = Path(self._tmp.name)
        self.openai = MagicMock()
        self.openai.audio.speech.create.return_value.content = b"mp3-bytes"
        self.openai.chat.completions.create.return_value.choices = [
            MagicMock(message=MagicMock(content='{"words": []}'))
        ]
        self.limiter = openai_client._CallLimiter(per_minute=3, per_day=100)
        for p in (
            patch.object(database, "DB_PATH", str(tmp / "test.db")),
            patch.object(openai_client, "TTS_CACHE_DIR", str(tmp / "tts")),
            patch.object(openai_client, "_get_client", return_value=self.openai),
            patch.object(openai_client, "limiter", self.limiter),
        ):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self._tmp.cleanup)
        database.init_db()
        self.client = TestClient(app, base_url="http://localhost:8000")

    def _add_word(self, word: str) -> int:
        with database.get_db() as conn:
            test_id = conn.execute(
                """INSERT INTO spelling_tests (student_name, age, grade_level, num_words)
                   VALUES ('Kid', 8, 3, 1)"""
            ).lastrowid
            return conn.execute(
                "INSERT INTO spelling_words (test_id, word, difficulty) VALUES (?, ?, 'easy')",
                (test_id, word),
            ).lastrowid

    def test_arbitrary_text_cannot_be_spoken(self):
        res = self.client.get("/api/spelling/tts/" + "x" * 200)
        self.assertEqual(res.status_code, 404)
        res = self.client.get("/api/spelling/words/9999/tts")
        self.assertEqual(res.status_code, 404)
        self.openai.audio.speech.create.assert_not_called()

    def test_overlong_stored_word_is_rejected(self):
        word_id = self._add_word("a" * 51)
        res = self.client.get(f"/api/spelling/words/{word_id}/tts")
        self.assertEqual(res.status_code, 400)
        self.assertIsNone(openai_client.generate_tts_audio("a" * 4000))
        self.openai.audio.speech.create.assert_not_called()

    def test_stored_word_audio_is_cached(self):
        word_id = self._add_word("apple")
        for _ in range(5):
            res = self.client.get(f"/api/spelling/words/{word_id}/tts")
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res.content, b"mp3-bytes")
        self.assertEqual(self.openai.audio.speech.create.call_count, 1)

    def test_cache_write_failure_still_returns_audio(self):
        word_id = self._add_word("pear")
        with patch.object(openai_client.os, "replace", side_effect=OSError("read-only")):
            res = self.client.get(f"/api/spelling/words/{word_id}/tts")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.content, b"mp3-bytes")

    def test_burst_of_tts_requests_hits_rate_limit(self):
        statuses = [
            self.client.get(f"/api/spelling/words/{self._add_word(f'word{i}')}/tts").status_code
            for i in range(10)
        ]
        self.assertEqual(statuses[:3], [200, 200, 200])
        self.assertEqual(set(statuses[3:]), {429})
        self.assertEqual(self.openai.audio.speech.create.call_count, 3)

    def test_test_creation_hits_shared_limit(self):
        payload = {"student_name": "Kid", "age": 8, "grade_level": 3, "num_words": 5}
        statuses = [
            self.client.post("/api/spelling/tests", json=payload).status_code
            for _ in range(5)
        ]
        self.assertEqual(statuses[:3], [200, 200, 200])
        self.assertEqual(set(statuses[3:]), {429})
        self.assertEqual(self.openai.chat.completions.create.call_count, 3)

    def test_word_problem_calls_share_limit(self):
        for _ in range(3):
            openai_client.generate_word_problem(3, "easy", "addition")
        with self.assertRaises(openai_client.OpenAIRateLimitExceeded):
            openai_client.generate_word_problem(3, "easy", "addition")

    def test_daily_cap(self):
        limiter = openai_client._CallLimiter(per_minute=100, per_day=2)
        limiter.acquire()
        limiter.acquire()
        with self.assertRaises(openai_client.OpenAIRateLimitExceeded):
            limiter.acquire()


if __name__ == "__main__":
    unittest.main()
