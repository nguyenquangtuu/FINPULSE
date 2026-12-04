import unittest

from app.core.security import create_access_token, decode_token


class AccessTokenSessionTests(unittest.TestCase):
    def test_access_token_contains_its_revocable_session_id(self):
        token = create_access_token(
            "user-1", "user@example.test", "USER", "session-1"
        )

        claims = decode_token(token)

        self.assertEqual(claims["sid"], "session-1")
        self.assertEqual(claims["sub"], "user-1")
        self.assertEqual(claims["type"], "access")


if __name__ == "__main__":
    unittest.main()
