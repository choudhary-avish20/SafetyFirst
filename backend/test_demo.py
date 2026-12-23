from collections import deque
from unittest import TestCase
from unittest.mock import patch

from fastapi import HTTPException

from app.api.routes import scans


class DemoLimits(TestCase):
    def test_sample_only_and_shared_limits(self):
        target = "https://demo.example/demo.html"
        with (patch.object(scans, "ALLOWED_ORIGINS", ["https://demo.example"]),
              patch.object(scans, "_starts", deque()),
              patch.object(scans.time, "monotonic") as clock):
            for url in ["https://other.example/demo.html", target + "?x=1"]:
                with self.assertRaises(HTTPException) as error:
                    scans.check_demo_limit(url)
                self.assertEqual(error.exception.status_code, 403)
            for index in range(30):
                clock.return_value = index * 15
                scans.check_demo_limit(target)
                with self.assertRaises(HTTPException) as error:
                    scans.check_demo_limit(target)
                self.assertEqual(error.exception.status_code, 429)
            clock.return_value = 450
            with self.assertRaises(HTTPException) as error:
                scans.check_demo_limit(target)
            self.assertEqual(error.exception.status_code, 429)
            clock.return_value = 3600
            scans.check_demo_limit(target)
