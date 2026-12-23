from collections import deque
from unittest import TestCase, IsolatedAsyncioTestCase
from unittest.mock import patch

from fastapi import HTTPException

from app.api.routes import scans
from app.core.scope import validate_public_page


class DemoLimits(TestCase):
    def test_shared_limits(self):
        with (patch.object(scans, "_starts", deque()),
              patch.object(scans.time, "monotonic") as clock):
            for index in range(120):
                clock.return_value = index * 5
                scans.check_demo_limit()
                with self.assertRaises(HTTPException) as error:
                    scans.check_demo_limit()
                self.assertEqual(error.exception.status_code, 429)
                if index == 0:
                    self.assertEqual(error.exception.headers["Retry-After"], "5")
                    self.assertIn("Another assessment", error.exception.detail)
            clock.return_value = 600
            with self.assertRaises(HTTPException) as error:
                scans.check_demo_limit()
            self.assertEqual(error.exception.status_code, 429)
            self.assertEqual(error.exception.headers["Retry-After"], "3000")
            self.assertIn("hourly limit", error.exception.detail)
            clock.return_value = 3600
            scans.check_demo_limit()


class PublicPages(IsolatedAsyncioTestCase):
    async def test_rejects_secret_and_private_addresses(self):
        for url in ["https://user:pass@example.org/", "https://example.org/?secret=x",
                    "http://localhost/", "https://example.org:8888/", "https://example.org/#key"]:
            with self.assertRaises(ValueError):
                await validate_public_page(url)
        with patch("asyncio.BaseEventLoop.getaddrinfo") as lookup:
            lookup.return_value = [(0, 0, 0, "", ("1.1.1.1", 0))]
            await validate_public_page("https://owned.example/page")
            lookup.return_value.append((0, 0, 0, "", ("127.0.0.1", 0)))
            with self.assertRaises(ValueError):
                await validate_public_page("https://owned.example/page")
