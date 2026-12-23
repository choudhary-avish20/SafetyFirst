"""Labeled synthetic observations. No network or live browser required."""
import unittest
from app.graph.nodes.asvs_evaluator import asvs_standards_evaluator_node
from app.graph.nodes.validator import evidence_validator_node

HTML = {"content-type": "text/html"}
BASE = dict(http_status=200, protocol="https:", doc_headers=HTML, cookies=[])
HOST = dict(name="__Host-demo", value="x", secure=True)

def headers(**values):
    return {"doc_headers": {**HTML, **values}}

def cookie(**values):
    return {"cookies": [{**HOST, **values}]}

# Each row is a single independently labeled decision.
CASES = [
    ("no-cookie", "V3.3.1", "NOT_TESTED", {}),
    ("missing-flag", "V3.3.1", "NOT_TESTED", {"cookies": [{"name": "__Host-demo"}]}),
    ("prefix", "V3.3.1", "FAIL", cookie(name="demo")),
    ("secure", "V3.3.1", "PASS", cookie()),
    ("shared", "V3.3.3", "MANUAL_VERIFY", cookie(name="__Secure-demo")),
    ("host-only", "V3.3.3", "PASS", cookie()),
    ("purpose", "V3.3.2", "MANUAL_VERIFY", cookie(sameSite="Strict")),
    ("session", "V3.3.4", "MANUAL_VERIFY", cookie(httpOnly=True)),
    ("4096", "V3.3.5", "PASS", cookie(name="ab", value="é"*2047)),
    ("4097", "V3.3.5", "FAIL", cookie(name="abc", value="é"*2047)),
    ("https-only", "V3.4.1", "FAIL", {}),
    ("one-year", "V3.4.1", "PASS", headers(**{"Strict-Transport-Security": "max-age=31536000"})),
    ("short", "V3.4.1", "FAIL", headers(**{"strict-transport-security": "max-age=300"})),
    ("duplicate", "V3.4.1", "MANUAL_VERIFY", headers(**{"strict-transport-security": "max-age=0; max-age=63072000"})),
    ("http", "V3.4.1", "NOT_TESTED", {"protocol":"http:"}),
    ("no-csp", "V3.4.3", "FAIL", {}),
    ("policy-review", "V3.4.3", "MANUAL_VERIFY", headers(**{"content-security-policy":"default-src 'self'"})),
    ("nosniff", "V3.4.4", "PASS", headers(**{"x-content-type-options":" Nosniff "})),
    ("mime-absent", "V3.4.4", "FAIL", {}),
    ("referrer", "V3.4.5", "MANUAL_VERIFY", {}),
    ("frame-deny", "V3.4.6", "PASS", headers(**{"content-security-policy":"frame-ancestors 'none'"})),
    ("frame-allow", "V3.4.6", "MANUAL_VERIFY", headers(**{"content-security-policy":"frame-ancestors 'self'"})),
    ("no-headers", "V3.4.4", "NOT_TESTED", {"doc_headers":{}}),
    ("challenge", "V3.4.4", "NOT_TESTED", headers(**{"cf-mitigated":"challenge"})),
    ("challenge-title", "V3.4.3", "NOT_TESTED", {"initial_recon":{"title":"Just a moment..."}}),
    ("interrupted", "V3.4.3", "NOT_TESTED", {"http_status":None}),
    ("denied", "V3.4.3", "NOT_TESTED", {"http_status":403}),
    ("empty", "V3.4.4", "NOT_TESTED", {"http_status":204}),
]

async def evaluate(change):
    output = await asvs_standards_evaluator_node({**BASE, **change})
    return await evidence_validator_node(output)

class PhaseTwo(unittest.IsolatedAsyncioTestCase):
    async def test_matrix(self):
        for name, code, expected, change in CASES:
            with self.subTest(case=name):
                result = await evaluate(change)
                rows = {r["requirement_id"]: r for r in result["asvs_results"]}
                self.assertEqual(len(rows), 10)
                self.assertEqual(rows[code]["status"], expected)
                self.assertTrue(rows[code]["evidence"])
                self.assertEqual(result["coverage_percentage"], 10 * sum(r["status"] in ("PASS","FAIL") for r in rows.values()))
                self.assertNotIn("score", result)

    async def test_scan_two_replay(self):
        sample = headers(**{"strict-transport-security":"max-age=63072000"})
        runs = [await evaluate(sample) for _ in range(3)]
        self.assertEqual(runs[0], runs[1])
        self.assertEqual(runs[1], runs[2])
        report = runs[0]
        self.assertEqual(report["coverage_percentage"], 30)
        self.assertEqual([report["metrics"][k] for k in ("passed","failed","manual_verify","not_tested")], [1,2,2,5])
        self.assertNotIn("N/A/100", str(report))
        self.assertEqual(len(report["raw_findings"]), 2)
        self.assertIn("No cookies", report["asvs_results"][0]["evidence"])

    async def test_missing_telemetry(self):
        result = await evaluate({"cookies_available":False})
        self.assertIn("unavailable",result["asvs_results"][0]["evidence"])

    async def test_ai_cannot_add_unverified_claims(self):
        from unittest.mock import MagicMock, AsyncMock, patch
        from app.graph.nodes.synthesizer import synthesizer_node
        state = await evaluate({})
        for answer, status in [("V3.4.3","SUCCESS"),("V3.3.5","FAILED"),("unverified attack","FAILED")]:
            client = MagicMock()
            client.aio.models.generate_content = AsyncMock(return_value=MagicMock(text=answer))
            with patch("app.graph.nodes.synthesizer._get_client",return_value=client):
                report = (await synthesizer_node(state))["final_report"]
            self.assertEqual(report["ai_synthesis_status"], status)
            self.assertNotIn("unverified attack",report["summary"])
            self.assertEqual(report["asvs_results"],state["asvs_results"])
            self.assertEqual("Gemini suggests" in report["summary"],status=="SUCCESS")

    async def test_conclusive_sample_still_requires_context(self):
        result = await evaluate({**cookie(), **headers(**{
            "strict-transport-security": "max-age=63072000",
            "content-security-policy":"frame-ancestors 'none'",
            "x-content-type-options":"nosniff",
        })})
        self.assertEqual(result["metrics"]["passed"], 6)
        self.assertEqual(result["coverage_percentage"],60)
        self.assertNotIn("score", result)

    async def test_unresolved_statuses_do_not_score(self):
        result = await evidence_validator_node({"asvs_results": [
            {"status": status, "chapter_code":"V3"} for status in ("MANUAL_VERIFY", "ERROR", "NOT_TESTED")
        ]})
        self.assertEqual(result["metrics"]["passed"], 0)
        self.assertEqual(result["coverage_percentage"], 0)
        self.assertNotIn("score", result)
        self.assertNotIn("grade", result)
