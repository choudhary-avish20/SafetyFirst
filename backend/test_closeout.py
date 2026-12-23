"""Offline navigation and legacy report regression tests."""
import json
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from playwright.async_api import TimeoutError as NavigationTimeout
from app.graph.runner import run_langgraph_security_audit
from app.api.routes.scans import public_scan
from app.models.scan import Scan


class CloseoutTests(unittest.IsolatedAsyncioTestCase):
    async def simulate(self, attempts):
        browser = AsyncMock()
        page = MagicMock(url="https://example.test/")
        page.goto = AsyncMock(side_effect=attempts)
        page.evaluate = AsyncMock(return_value={"title": "Fixture", "protocol": "https:"})
        context = AsyncMock()
        context.new_page.return_value = page
        context.new_cdp_session.side_effect = RuntimeError("No CDP in fixture")
        browser.new_context.return_value = context
        driver = MagicMock()
        driver.chromium.launch = AsyncMock(return_value=browser)
        with (patch.dict("os.environ", {"TINYFISH_API_KEY": ""}),
              patch("app.graph.runner.async_playwright") as runtime,
              patch("app.graph.nodes.recon.capture_hud_screenshot", return_value=None),
              patch("app.graph.nodes.synthesizer._get_client", return_value=None)):
            runtime.return_value.__aenter__.return_value = driver
            result = await run_langgraph_security_audit(page.url)
        browser.close.assert_awaited_once()
        self.assertEqual(page.goto.await_count, len(attempts))
        for call in page.goto.await_args_list:
            self.assertEqual(call.kwargs["timeout"], 20000)
        self.assertNotIn('"grade"', json.dumps(result))
        self.assertNotIn('"score"', json.dumps(result))
        return result

    async def test_retry_success(self):
        response = MagicMock(status=200, headers={"content-type":"text/html"})
        result = await self.simulate([NavigationTimeout("slow"), response])
        self.assertEqual(result["scan_status"], "completed")
        self.assertEqual(len(result["asvs_results"]), 10)
        self.assertEqual(sum(s["status"] == "retrying" for s in result["agent_trace"]), 1)

    async def test_timeout_stops_without_assessment(self):
        result = await self.simulate([NavigationTimeout("slow"), NavigationTimeout("slow")])
        self.assertIn("Navigation timeout", result["error"])
        self.assertEqual(result["scan_status"], "failed")
        self.assertEqual(result["asvs_results"], [])
        self.assertEqual(result["findings"], [])

    async def test_other_errors_do_not_retry(self):
        result = await self.simulate([RuntimeError("net::ERR_NAME_NOT_RESOLVED")])
        self.assertIn("resolve", result["error"])

    def test_legacy_results_are_read_only(self):
        original = Scan(url="https://example.test/", results={
            "score":100, "grade":"A", "summary":"Perfect score 100/100",
            "chapter_breakdown":{"V1":{"score":100,"grade":"A"}},
            "agent_trace":[{"tool":"evidence_validator","observation_preview":"Grade A"}],
        })
        exposed = public_scan(original).model_dump_json().lower()
        for token in ['"score"', '"grade"', '100/100', 'grade a']:
            self.assertNotIn(token, exposed)
        self.assertEqual(original.results["grade"], "A")
