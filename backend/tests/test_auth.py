import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import jwt

from app import auth


class AccessTokenTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(auth, "SECRET_KEY", "test-key-" * 4))

    def test_round_trip(self):
        token = auth.create_access_token("admin")
        self.assertEqual(auth.decode_access_token(token), "admin")

    def test_expired_token(self):
        token = jwt.encode(
            {"sub": "admin", "exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
            auth.SECRET_KEY,
            algorithm=auth.ALGORITHM,
        )
        self.assertIsNone(auth.decode_access_token(token))

    def test_malformed_token(self):
        self.assertIsNone(auth.decode_access_token("not-a-jwt"))
