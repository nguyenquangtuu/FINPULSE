import unittest
from unittest.mock import patch

from app.core.errors import AppError
from app.core.security import get_current_user_claims


class ForwardedIdentitySecurityTests(unittest.TestCase):
    def test_user_id_header_requires_the_internal_service_key(self):
        with self.assertRaises(AppError):
            get_current_user_claims(
                x_user_id="attacker",
                x_user_role="ADMIN",
                x_internal_service_key=None,
            )

    def test_forwarded_identity_is_accepted_with_the_internal_service_key(self):
        with patch("app.core.security.settings.INTERNAL_SERVICE_KEY", "gateway-key"):
            claims = get_current_user_claims(
                x_user_id="verified-user",
                x_user_role="USER",
                x_internal_service_key="gateway-key",
            )

        self.assertEqual(claims["sub"], "verified-user")
        self.assertEqual(claims["role"], "USER")


if __name__ == "__main__":
    unittest.main()
