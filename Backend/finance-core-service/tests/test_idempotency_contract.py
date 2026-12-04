import unittest

from fastapi import FastAPI

from app.finance.routes import router


class IdempotencyContractTests(unittest.TestCase):
    def test_create_endpoints_require_idempotency_key_header(self):
        app = FastAPI()
        app.include_router(router, prefix="/api/finance")
        schema = app.openapi()

        for path in ("/api/finance/transactions", "/api/finance/transfers"):
            with self.subTest(path=path):
                parameters = schema["paths"][path]["post"]["parameters"]
                key_header = next(
                    parameter
                    for parameter in parameters
                    if parameter["name"] == "Idempotency-Key"
                )
                self.assertEqual(key_header["in"], "header")
                self.assertTrue(key_header["required"])
                self.assertEqual(key_header["schema"]["minLength"], 16)
                self.assertEqual(key_header["schema"]["maxLength"], 128)


if __name__ == "__main__":
    unittest.main()
