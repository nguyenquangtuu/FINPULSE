import unittest

from app.forwarder import build_forward_headers


class ForwardHeaderTests(unittest.TestCase):
    def test_client_cannot_override_gateway_identity_headers(self):
        headers = build_forward_headers(
            {
                "X-User-Id": "attacker",
                "x-user-role": "ADMIN",
                "X-User-Email": "attacker@example.invalid",
                "x-internal-service-key": "attacker-key",
                "Authorization": "Bearer user-token",
                "Content-Type": "application/json",
            },
            {
                "X-Internal-Service-Key": "gateway-key",
                "X-User-Id": "verified-user",
                "X-User-Role": "USER",
                "X-User-Email": "verified@example.invalid",
            },
        )

        normalized = {key.lower(): value for key, value in headers.items()}
        self.assertEqual(normalized["x-user-id"], "verified-user")
        self.assertEqual(normalized["x-user-role"], "USER")
        self.assertEqual(normalized["x-user-email"], "verified@example.invalid")
        self.assertEqual(normalized["x-internal-service-key"], "gateway-key")
        self.assertEqual(normalized["authorization"], "Bearer user-token")
        self.assertEqual(normalized["content-type"], "application/json")


if __name__ == "__main__":
    unittest.main()
