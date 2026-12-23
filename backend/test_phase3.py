"""Replay the same synthetic observations with and without model availability."""
import unittest
from copy import deepcopy
from unittest.mock import AsyncMock, MagicMock, patch

from app.graph.nodes.synthesizer import synthesizer_node
from test_phase2 import evaluate, cookie, headers


class ReportComparison(unittest.IsolatedAsyncioTestCase):
    async def test_model_only_changes_priority(self):
        state = await evaluate({
            **cookie(name="example"),
            **headers(**{"strict-transport-security": "max-age=31536000",
                         "x-content-type-options": "nosniff"}),
        })
        client = MagicMock()
        client.aio.models.generate_content = AsyncMock(return_value=MagicMock(text="V3.4.3"))
        reports = []
        for provider in (client, None):
            with patch("app.graph.nodes.synthesizer._get_client", return_value=provider):
                reports.append((await synthesizer_node(deepcopy(state)))["final_report"])
        assisted, fallback = reports
        self.assertIn("V3.4.3 first", assisted["summary"])
        self.assertIn("prioritization unavailable", fallback["summary"])
        for key in ("asvs_results", "metrics", "findings", "coverage_percentage", "pass_rate_percentage"):
            self.assertEqual(assisted[key], fallback[key])
        self.assertEqual(assisted["coverage_percentage"], 50)
        self.assertEqual(assisted["pass_rate_percentage"], 60)
        self.assertEqual(assisted["metrics"]["manual_verify"], 5)
