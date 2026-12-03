import datetime
import unittest
from unittest.mock import patch

import jwt
from fastapi import HTTPException, Request

from app.config import settings
from app.main import PUBLIC_PREFIXES, require_admin


def build_request(token=None):
    headers = []
    if token:
        headers.append((b"authorization", f"Bearer {token}".encode()))
    return Request(
        {
            "type": "http",
            "method": "GET",
            "path": "/api/admin/access",
            "headers": headers,
            "query_string": b"",
            "server": ("testserver", 80),
            "client": ("testclient", 50000),
            "scheme": "http",
            "http_version": "1.1",
        }
    )


def build_token(role="ADMIN", token_type="access"):
    now = datetime.datetime.now(datetime.timezone.utc)
    return jwt.encode(
        {
            "sub": "admin-user-id",
            "role": role,
            "type": token_type,
            "iat": now,
            "exp": now + datetime.timedelta(minutes=5),
        },
        settings.JWT_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )


class FakeResponse:
    def __init__(self, status_code, body):
        self.status_code = status_code
        self.body = body

    def json(self):
        return self.body


class FakeAsyncClient:
    def __init__(self, response):
        self.response = response
        self.request_args = None

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return False

    async def get(self, url, headers):
        self.request_args = (url, headers)
        return self.response


class AdminAccessTests(unittest.IsolatedAsyncioTestCase):
    async def test_demo_login_is_not_a_public_route(self):
        self.assertNotIn("/api/auth/demo-login", PUBLIC_PREFIXES)

    async def test_missing_token_is_rejected(self):
        with self.assertRaises(HTTPException) as raised:
            await require_admin(build_request())

        self.assertEqual(raised.exception.status_code, 401)

    async def test_refresh_token_is_rejected(self):
        with self.assertRaises(HTTPException) as raised:
            await require_admin(build_request(build_token(token_type="refresh")))

        self.assertEqual(raised.exception.status_code, 401)

    async def test_non_admin_role_is_rejected_before_account_lookup(self):
        with self.assertRaises(HTTPException) as raised:
            await require_admin(build_request(build_token(role="USER")))

        self.assertEqual(raised.exception.status_code, 403)

    async def test_database_role_and_status_must_still_allow_admin(self):
        client = FakeAsyncClient(
            FakeResponse(
                200,
                {"data": {"role": "ADMIN", "status": "INACTIVE"}},
            )
        )
        with patch("app.main.httpx.AsyncClient", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                await require_admin(build_request(build_token()))

        self.assertEqual(raised.exception.status_code, 403)

    async def test_current_database_role_must_still_be_admin(self):
        client = FakeAsyncClient(
            FakeResponse(
                200,
                {"data": {"role": "USER", "status": "ACTIVE"}},
            )
        )
        with patch("app.main.httpx.AsyncClient", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                await require_admin(build_request(build_token()))

        self.assertEqual(raised.exception.status_code, 403)

    async def test_auth_service_failure_fails_closed(self):
        client = FakeAsyncClient(FakeResponse(500, {"error": "unavailable"}))
        with patch("app.main.httpx.AsyncClient", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                await require_admin(build_request(build_token()))

        self.assertEqual(raised.exception.status_code, 503)

    async def test_active_admin_is_allowed_and_looked_up_in_auth_service(self):
        client = FakeAsyncClient(
            FakeResponse(
                200,
                {"data": {"role": "ADMIN", "status": "ACTIVE"}},
            )
        )
        with patch("app.main.httpx.AsyncClient", return_value=client):
            claims = await require_admin(build_request(build_token()))

        self.assertEqual(claims["role"], "ADMIN")
        self.assertEqual(
            client.request_args[0],
            f"{settings.AUTH_SERVICE_URL}/api/auth/internal/users/admin-user-id",
        )
        self.assertEqual(
            client.request_args[1]["X-Internal-Service-Key"],
            settings.INTERNAL_SERVICE_KEY,
        )


if __name__ == "__main__":
    unittest.main()
