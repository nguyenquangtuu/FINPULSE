import unittest

from app.auth.routes import router


class DemoLoginRouteTests(unittest.TestCase):
    def test_demo_login_endpoint_is_not_registered(self):
        self.assertFalse(any(route.path == "/demo-login" for route in router.routes))


if __name__ == "__main__":
    unittest.main()
