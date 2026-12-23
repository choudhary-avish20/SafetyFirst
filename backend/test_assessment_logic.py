import os
import sys
import unittest
from pathlib import Path

# Add backend directory to sys.path
BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

from checks import evaluate_asvs_requirements, deduplicate_findings, REQUIRED_HEADERS
from app.core.scope import validate_target_scope
from app.models.schemas import ASVSTestItem, FindingItem, GeminiSecurityReport


class TestAssessmentLogic(unittest.IsolatedAsyncioTestCase):

    # -------------------------------------------------------------------------
    # 1. Empty Scans
    # -------------------------------------------------------------------------
    def test_empty_scan_checks(self):
        """Empty requirement list has no coverage."""
        res = evaluate_asvs_requirements(
            requirements=[],
            headers={},
            cookies=[],
            dom_data={},
            cdp_issues=[],
            protocol="https:",
        )
        self.assertNotIn("score", res)
        self.assertNotIn("grade", res)
        self.assertEqual(res["coverage_percentage"], 0.0)
        self.assertEqual(len(res["asvs_results"]), 0)
        self.assertEqual(len(res["findings"]), 0)

    def test_valid_pass_and_fail_checks(self):
        """Verify valid PASS for TLS on HTTPS and FAIL for missing Content-Type."""
        reqs = [
            {"requirement_id": "V12.1.1", "chapter_code": "V12", "description": "Verify TLS protocol versions"},
            {"requirement_id": "V4.1.1", "chapter_code": "V4", "description": "Verify Content-Type header"},
        ]
        # Case A: HTTPS with Content-Type -> both pass
        res_pass = evaluate_asvs_requirements(
            requirements=reqs,
            headers={"content-type": "text/html; charset=utf-8"},
            cookies=[],
            dom_data={},
            cdp_issues=[],
            protocol="https:",
        )
        self.assertNotIn("score", res_pass)
        self.assertNotIn("grade", res_pass)
        self.assertEqual(res_pass["asvs_results"][0]["status"], "PASS")
        self.assertEqual(res_pass["asvs_results"][1]["status"], "PASS")

        # Case B: HTTP without Content-Type -> both fail
        res_fail = evaluate_asvs_requirements(
            requirements=reqs,
            headers={},
            cookies=[],
            dom_data={},
            cdp_issues=[],
            protocol="http:",
        )
        self.assertEqual(res_fail["asvs_results"][0]["status"], "FAIL")
        self.assertEqual(res_fail["asvs_results"][1]["status"], "FAIL")
        self.assertNotIn("score", res_fail)
        self.assertIn("Insecure HTTP connection", res_fail["findings"][0]["detail"])

    # -------------------------------------------------------------------------
    # 3. Incorrect ASVS Mappings & HSTS vs TLS Distinction
    # -------------------------------------------------------------------------
    def test_hsts_vs_tls_mapping(self):
        """HSTS header check must map to V3.4.1 and must NOT cause TLS (V12.1.1) to fail."""
        self.assertEqual(REQUIRED_HEADERS["strict-transport-security"]["asvs"], "V3.4.1")

        reqs = [
            {"requirement_id": "V12.1.1", "chapter_code": "V12", "description": "Verify TLS protocol versions"},
            {"requirement_id": "V3.4.1", "chapter_code": "V3", "description": "Verify Strict-Transport-Security header"},
        ]

        # HTTPS site WITHOUT HSTS header
        res = evaluate_asvs_requirements(
            requirements=reqs,
            headers={"content-type": "text/html"},
            cookies=[],
            dom_data={},
            cdp_issues=[],
            protocol="https:",
        )

        v12_result = next(r for r in res["asvs_results"] if r["requirement_id"] == "V12.1.1")
        v3_result = next(r for r in res["asvs_results"] if r["requirement_id"] == "V3.4.1")

        # V12.1.1 (TLS) must PASS because connection is HTTPS
        self.assertEqual(v12_result["status"], "PASS")
        self.assertIn("TLS encryption active", v12_result["evidence"])

        # V3.4.1 (HSTS) must FAIL because header is missing
        self.assertEqual(v3_result["status"], "FAIL")
        self.assertIn("Strict-Transport-Security (HSTS) header is missing", v3_result["evidence"])

    def test_forms_not_confused_with_encoding(self):
        """Insecure forms must NOT fail or pass Chapter V1 encoding requirements."""
        reqs = [
            {"requirement_id": "V1.1.1", "chapter_code": "V1", "description": "Verify input encoding and sanitization"},
        ]
        # Insecure form present
        res = evaluate_asvs_requirements(
            requirements=reqs,
            headers={},
            cookies=[],
            dom_data={"insecureForms": ["http://insecure.test/login"]},
            cdp_issues=[],
            protocol="https:",
        )
        v1_result = res["asvs_results"][0]
        # Passive check cannot establish encoding compliance: must be NOT_TESTED, not PASS/FAIL
        self.assertEqual(v1_result["status"], "NOT_TESTED")
        # Insecure form finding should be mapped to transport (V12.2.1), not V1
        form_finding = next((f for f in res["findings"] if f.get("type") == "form"), None)
        self.assertIsNotNone(form_finding)
        self.assertIn("V12.2.1", form_finding.get("requirement_ids", []))

    # -------------------------------------------------------------------------
    # 4. Missing Evidence
    # -------------------------------------------------------------------------
    def test_never_pass_cookies_without_evidence(self):
        """When 0 cookies are observed, V7.1.1 must be NOT_TESTED, never PASS."""
        reqs = [{"requirement_id": "V7.1.1", "chapter_code": "V7", "description": "Session cookies"}]
        res = evaluate_asvs_requirements(
            requirements=reqs,
            headers={},
            cookies=[],  # No cookies set
            dom_data={},
            cdp_issues=[],
            protocol="https:",
        )
        self.assertEqual(res["asvs_results"][0]["status"], "NOT_TESTED")
        self.assertIn("No cookies were observed", res["asvs_results"][0]["evidence"])

    def test_deduplicate_findings(self):
        """Identical findings must be deduplicated while preserving all evidence and valid ASVS mappings."""
        raw_findings = [
            {
                "type": "header",
                "detail": "Missing Content-Security-Policy (CSP)",
                "asvs": "V3.1.1",
                "evidence": "No CSP header present in response.",
                "severity": "medium",
            },
            {
                "type": "header",
                "detail": "Missing Content-Security-Policy (CSP)",
                "asvs": "V3.4.2",
                "evidence": "Directive script-src not defined.",
                "severity": "high",
            },
            {
                "type": "cookie",
                "detail": "Insecure cookie flags",
                "asvs": "V7.1.1",
                "evidence": "Cookie 'sess' missing HttpOnly.",
                "severity": "medium",
            },
        ]
        deduped = deduplicate_findings(raw_findings)
        self.assertEqual(len(deduped), 2)  # 1 CSP + 1 Cookie

        csp_finding = next(f for f in deduped if "Content-Security-Policy" in f["detail"])
        self.assertIn("V3.1.1", csp_finding["requirement_ids"])
        self.assertIn("V3.4.2", csp_finding["requirement_ids"])
        self.assertIn("No CSP header present in response.", csp_finding["evidence"])
        self.assertIn("Directive script-src not defined.", csp_finding["evidence"])

    # -------------------------------------------------------------------------
    # -------------------------------------------------------------------------
    def test_out_of_scope_target_rejection(self):
        """Validate target scope rejects non-HTTP schemes and metadata IPs."""
        # Allowed
        valid_http, _ = validate_target_scope("http://localhost:8001/test")
        self.assertTrue(valid_http)
        valid_https, _ = validate_target_scope("https://example.com/app")
        self.assertTrue(valid_https)

        # Disallowed schemes
        ftp_valid, err_ftp = validate_target_scope("ftp://ftp.example.com/file")
        self.assertFalse(ftp_valid)
        self.assertIn("Unsupported scheme 'ftp'", err_ftp)

        file_valid, err_file = validate_target_scope("file:///etc/passwd")
        self.assertFalse(file_valid)
        self.assertIn("Unsupported scheme 'file'", err_file)

        js_valid, err_js = validate_target_scope("javascript:alert(1)")
        self.assertFalse(js_valid)
        self.assertIn("Unsupported scheme", err_js)

        # Disallowed metadata IPs
        meta_valid, err_meta = validate_target_scope("http://169.254.169.254/latest/meta-data")
        self.assertFalse(meta_valid)
        self.assertIn("cloud metadata endpoint", err_meta)

        gcp_meta_valid, err_gcp = validate_target_scope("http://metadata.google.internal/computeMetadata/v1/")
        self.assertFalse(gcp_meta_valid)
        self.assertIn("cloud metadata endpoint", err_gcp)

        # Empty hostname
        empty_valid, err_empty = validate_target_scope("http://")
        self.assertFalse(empty_valid)
        self.assertIn("missing a valid hostname", err_empty)

    # -------------------------------------------------------------------------
    # 9. Screenshots Facility via Browser API CDP Session & Schema Consistency
    # -------------------------------------------------------------------------
    def test_screenshot_schemas_serialization(self):
        """ASVSTestItem, FindingItem, and GeminiSecurityReport schemas must support screenshot."""
        sample_screenshot = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="

        # ASVSTestItem Pydantic schema
        asvs_item = ASVSTestItem(
            requirement_id="V1.2.1",
            chapter_code="V1",
            chapter_name="Encoding and Sanitization",
            status="FAIL",
            severity="high",
            evidence="Probe reflected",
            remediation="HTML encode dynamic variables",
            screenshot=sample_screenshot,
        )
        self.assertEqual(asvs_item.screenshot, sample_screenshot)
        self.assertIn("screenshot", asvs_item.model_dump())

        # FindingItem Pydantic schema
        finding_item = FindingItem(
            severity="high",
            category="Encoding",
            title="Reflected XSS Vulnerability",
            evidence="Probe reflected unescaped",
            remediation="Sanitize input",
            screenshot=sample_screenshot,
        )
        self.assertEqual(finding_item.screenshot, sample_screenshot)
        self.assertIn("screenshot", finding_item.model_dump())

        # GeminiSecurityReport Pydantic schema
        report_item = GeminiSecurityReport(
            summary="Audit completed",
            asvs_results=[asvs_item],
            findings=[finding_item],
            screenshot=sample_screenshot,
        )
        self.assertEqual(report_item.screenshot, sample_screenshot)
        self.assertIn("screenshot", report_item.model_dump())

