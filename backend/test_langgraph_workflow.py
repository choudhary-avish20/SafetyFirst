import unittest
from unittest.mock import AsyncMock, MagicMock, patch
from pydantic import ValidationError
from app.models.scan import ScanRequest
from app.graph.state import AuditGraphState
from app.graph.workflow import create_security_audit_graph
from app.graph.nodes.asvs_evaluator import asvs_standards_evaluator_node
from app.graph.nodes.validator import evidence_validator_node
from app.graph.nodes.synthesizer import synthesizer_node


class TestLangGraphWorkflow(unittest.IsolatedAsyncioTestCase):
    def test_url_only_request(self):
        url = "https://example.com/"
        self.assertEqual(str(ScanRequest(url=url).url), url)
        for key in ("suite", "focus_prompt", "test_id"):
            with self.assertRaises(ValidationError):
                ScanRequest(url=url, **{key: "legacy"})

    def test_routes(self):
        from main import app
        paths = app.openapi()["paths"]
        self.assertIn("/scans", paths)
        self.assertFalse(any("harness" in path or "asvs" in path for path in paths))

    async def test_challenge_has_no_grade(self):
        for state in ({"http_status": 403}, {"http_status": 200, "doc_headers": {"cf-mitigated": "challenge"}}, {}):
            output = await asvs_standards_evaluator_node(state)
            result = await evidence_validator_node(output)
            self.assertEqual(result["metrics"]["not_tested"], 10)
            self.assertNotIn("score", result)

    async def test_graph_without_external_services(self):
        page = MagicMock(url="https://example.com/")
        page.evaluate = AsyncMock(return_value={"title": "Demo", "protocol": "https:"})
        cdp = MagicMock()
        cdp.send = AsyncMock(return_value={"cookies": []})
        client = MagicMock()
        client.aio.models.generate_content = AsyncMock(side_effect=RuntimeError("unavailable"))
        with patch("app.graph.nodes.recon.capture_hud_screenshot", return_value="baseline.png"), patch(
            "app.graph.nodes.synthesizer._get_client", return_value=client
        ):
            result = await create_security_audit_graph().ainvoke({
                "target_url": page.url, "page": page, "cdp": cdp, "http_status": 200,
                "doc_headers": {"content-type": "text/html", "x-content-type-options": "nosniff"}
            })
        report = result["final_report"]
        self.assertEqual(report["ai_synthesis_status"], "FAILED")
        self.assertEqual(len(report["agent_trace"]), 4)
        rows = {row["requirement_id"]: row for row in report["asvs_results"]}
        self.assertEqual(len(rows), 10)
        self.assertEqual(rows["V3.4.4"]["status"], "PASS")
        self.assertEqual(rows["V3.4.3"]["status"], "FAIL")
        self.assertEqual(rows["V3.3.1"]["status"], "NOT_TESTED")
        self.assertEqual(report["coverage_percentage"], 30)
        self.assertNotIn("score", report)
        self.assertNotIn("grade", report)
        self.assertFalse(any(row.get("screenshot") for row in rows.values()))

    @patch("app.graph.nodes.synthesizer._get_client", return_value=None)
    async def test_validator_and_synthesizer_nodes(self, _client):
        """Tests evidence validator coverage calculations and synthesizer report generation with chapter breakdown."""
        mock_asvs = [
            {"requirement_id": "V12.1.1", "chapter_code": "V12", "status": "PASS", "severity": "info", "evidence": "HTTPS"},
            {"requirement_id": "V3.4.3", "chapter_code": "V3", "status": "FAIL", "severity": "medium", "evidence": "No CSP"},
        ]
        mock_findings = [
            {"asvs": "V3.4.3", "type": "header", "severity": "medium", "detail": "Missing CSP", "evidence": "No CSP header"},
        ]
        validator_state: AuditGraphState = {
            "target_url": "https://example.com",
            "raw_findings": mock_findings,
            "asvs_results": mock_asvs,
            "chapter_breakdown": {
                "V3": {"chapter_code": "V3", "chapter_name": "Web Frontend Security", "total": 1, "passed": 0, "failed": 1, "status": "completed"},
                "V12": {"chapter_code": "V12", "chapter_name": "Secure Communication", "total": 1, "passed": 1, "failed": 0, "status": "completed"},
            },
            "agent_trace": [],
            "current_step": 1,
        }
        val_output = await evidence_validator_node(validator_state)
        self.assertNotIn("score", val_output)
        self.assertNotIn("grade", val_output)
        self.assertEqual(val_output["scan_status"], "completed")
        self.assertEqual(val_output["coverage_percentage"], 100.0)
        self.assertIn("V3", val_output["chapter_breakdown"])

        # Feed to synthesizer
        synth_state: AuditGraphState = {
            "target_url": "https://example.com",
            "scan_status": val_output["scan_status"],
            "coverage_percentage": val_output["coverage_percentage"],
            "pass_rate_percentage": val_output["pass_rate_percentage"],
            "raw_findings": val_output["raw_findings"],
            "asvs_results": val_output["asvs_results"],
            "chapter_breakdown": val_output["chapter_breakdown"],
            "metrics": val_output["metrics"],
            "agent_trace": val_output["agent_trace"],
            "current_step": 2,
        }
        synth_output = await synthesizer_node(synth_state)
        report = synth_output["final_report"]
        self.assertEqual(report["workflow"], "browser_assessment")
        self.assertNotIn("score", report)
        self.assertNotIn("grade", report)
        self.assertIn("summary", report)
        self.assertEqual(len(report["findings"]), 1)
        self.assertIn("chapter_breakdown", report)


class TestAssessmentAPI(unittest.TestCase):
    def test_history_round_trip(self):
        from collections import deque
        from fastapi.testclient import TestClient
        from sqlalchemy.pool import StaticPool
        from sqlmodel import create_engine
        from app.api.app import create_app

        db = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)

        async def browser_fixture(target_url, on_step_callback, on_session_callback, use_local_fallback):
            self.assertEqual(use_local_fallback, target_url == "https://example.com/demo.html")
            on_session_callback({"provider": "fixture"})
            result = await create_security_audit_graph().ainvoke({
                "target_url": target_url, "http_status": 200, "doc_headers": {"content-type": "text/html"},
            })
            on_step_callback(result["agent_trace"])
            return result["final_report"]

        with (patch("app.api.routes.scans.ALLOWED_ORIGINS", ["https://example.com"]),
              patch("app.api.routes.scans._starts", deque()),
              patch("app.core.database.engine", db), patch("app.services.scanner.engine", db),
              patch("app.graph.runner.run_langgraph_security_audit", browser_fixture),
              patch("app.graph.nodes.recon.capture_hud_screenshot", return_value=None),
              patch("app.graph.nodes.synthesizer._get_client", return_value=None),
              TestClient(create_app()) as client):
            payload = {"url": "https://example.com/?token=private-fixture"}
            self.assertEqual(client.post("/api/scans", json={**payload, "suite": "full"}).status_code, 422)
            self.assertEqual(client.post("/scans", json=payload).status_code, 403)
            payload = {"url": "https://example.com/demo.html"}
            response = client.post("/api/scans", json=payload)
            self.assertEqual(client.post("/scans", json=payload).status_code, 429)
            self.assertEqual(response.status_code, 200)
            scan_id = response.json()["id"]
            saved = client.get(f"/api/scans/{scan_id}").json()
            self.assertEqual(saved["status"], "completed")
            self.assertEqual(saved["results"]["workflow"], "browser_assessment")
            self.assertEqual(len(saved["results"]["asvs_results"]), 10)
            history = client.get("/api/scans").json()
            self.assertEqual(history[0]["id"], scan_id)
            elapsed = saved["results"]["elapsed_ms"]
            self.assertGreater(elapsed, 0)
            self.assertEqual(history[0]["results"]["elapsed_ms"], elapsed)
            stream = client.get(f"/api/scans/{scan_id}/stream").text
            self.assertIn("event: done", stream)
            self.assertIn("elapsed_ms", stream)
            self.assertNotIn("private-fixture", str((response.json(), history, saved, stream)))
            with patch("app.api.routes.scans.validate_public_page"):
                custom = {"url": "https://owned.example/page", "authorized": True}
                self.assertEqual(client.post("/api/scans", json=custom).status_code, 429)
                with patch("app.api.routes.scans._starts", deque()):
                    result = client.post("/api/scans", json=custom)
                self.assertEqual(result.status_code, 200)
                custom_id = result.json()["id"]
                report = client.get(f"/api/scans/{custom_id}").json()
                self.assertEqual(report["status"], "completed")
                self.assertEqual(len(report["results"]["asvs_results"]), 10)
                self.assertEqual([row["id"] for row in client.get("/scans").json()], [scan_id])
        db.dispose()


if __name__ == "__main__":
    unittest.main()
