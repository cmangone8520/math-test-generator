import os
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import jwt

from app import auth


class AccessTokenTests(unittest.TestCase):
    def setUp(self):
        auth.get_secret_key.cache_clear()
        self.addCleanup(auth.get_secret_key.cache_clear)
        self.enterContext(patch.dict(os.environ, {"JWT_SECRET_KEY": "test-key-" * 4}))

    def test_round_trip(self):
        token = auth.create_access_token("admin")
        self.assertEqual(auth.decode_access_token(token), "admin")

    def test_expired_token(self):
        token = jwt.encode(
            {"sub": "admin", "exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
            auth.get_secret_key(),
            algorithm=auth.ALGORITHM,
        )
        self.assertIsNone(auth.decode_access_token(token))

    def test_malformed_token(self):
        self.assertIsNone(auth.decode_access_token("not-a-jwt"))

    def test_blank_secret_uses_default(self):
        with TemporaryDirectory() as directory:
            secret_file = Path(directory) / ".jwt_secret"
            with patch.dict(os.environ, {"JWT_SECRET_FILE": str(secret_file)}):
                for value in ("", " \t"):
                    with self.subTest(value=value):
                        os.environ["JWT_SECRET_KEY"] = value
                        auth.get_secret_key.cache_clear()
                        token = auth.create_access_token("admin")
                        self.assertEqual(auth.decode_access_token(token), "admin")
                        self.assertEqual(auth.get_secret_key(), secret_file.read_text())
