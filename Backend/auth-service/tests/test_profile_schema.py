import unittest

from app.auth.schemas import UpdateProfileRequest


class UpdateProfileSchemaTests(unittest.TestCase):
    def test_accepts_https_avatar_and_normalizes_empty_value(self):
        payload = UpdateProfileRequest(avatar_url="https://images.example.com/avatar.png")
        self.assertEqual(payload.avatar_url, "https://images.example.com/avatar.png")
        self.assertEqual(UpdateProfileRequest(avatar_url="  ").avatar_url, "")

    def test_rejects_non_https_or_malformed_avatar_urls(self):
        for value in ("http://images.example.com/avatar.png", "javascript:alert(1)", "https://host:bad/path"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    UpdateProfileRequest(avatar_url=value)


if __name__ == "__main__":
    unittest.main()
