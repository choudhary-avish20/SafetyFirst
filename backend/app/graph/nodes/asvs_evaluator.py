"""Page-level evidence for a fixed subset of ASVS V3, never a compliance verdict."""
import re
from app.graph.state import AuditGraphState

CHAPTER_NAMES = {"V3": "Web Frontend Security"}
CONTROLS = {
    "V3.3.1": ("Secure cookie attributes", "Review Secure flags and cookie prefixes."),
    "V3.3.2": ("SameSite policy", "Confirm SameSite matches each cookie's purpose."),
    "V3.3.3": ("Cookie scope", "Review host prefixes and documented sharing requirements."),
    "V3.3.4": ("Session cookie confidentiality", "Identify session cookies and verify HttpOnly and token handling."),
    "V3.3.5": ("Cookie size", "Keep each cookie name and value within 4096 bytes."),
    "V3.4.1": ("Strict-Transport-Security", "Review HSTS duration and subdomain coverage on HTTPS responses."),
    "V3.4.3": ("Content-Security-Policy", "Review the enforced CSP including object-src and base-uri."),
    "V3.4.4": ("X-Content-Type-Options", "Set X-Content-Type-Options to nosniff."),
    "V3.4.5": ("Referrer-Policy", "Review and set an explicit referrer policy."),
    "V3.4.6": ("CSP frame-ancestors", "Review framing requirements and the frame-ancestors directive."),
}


def unavailable_reason(state):
    status = state.get("http_status")
    headers = {k.lower(): v for k, v in state.get("doc_headers", {}).items()}
    title = (state.get("initial_recon", {}).get("title") or "").strip().lower()
    if headers.get("cf-mitigated", "").lower() == "challenge" or title.startswith(
        ("just a moment", "performing security verification")
    ):
        return "A verification page interrupted the visit. The application page was not verified."
    if not status:
        return "Navigation ended without a document response."
    if status != 200:
        return f"HTTP {status} did not establish a complete application page for this assessment."
    return None


def hsts_result(value):
    if not value:
        return "FAIL", "The sampled HTTPS response had no HSTS policy."
    parts = [part.strip() for part in value.split(";")]
    ages = [part for part in parts if part.lower().split("=")[0].strip() == "max-age"]
    match = re.fullmatch(r'max-age\s*=\s*("?)([0-9]{1,15})\1', ages[0], re.I) if len(ages) == 1 else None
    if not match or "," in value:
        return "MANUAL_VERIFY", "The HSTS duration was ambiguous or invalid. Review the response header."
    age = int(match[2])
    return ("PASS" if age >= 31536000 else "FAIL",
            f"Sampled HTTPS response: max-age={age} seconds. Level 1 minimum: 31536000. Subdomain coverage excluded.")


def frame_result(value):
    directives = [d.split() for d in value.lower().split(";") if d.strip()]
    rules = [d[1:] for d in directives if d[0] == "frame-ancestors"]
    if rules == [["'none'"]] and "," not in value:
        return "PASS", "The sampled document explicitly denies framing with frame-ancestors 'none'."
    if not value:
        return "MANUAL_VERIFY", "No enforced CSP header. Review framing alongside the missing policy in V3.4.3."
    return "MANUAL_VERIFY", "Check frame-ancestors against the application's permitted embedding origins."


def observations(state):
    headers = {key.lower(): value.strip() for key, value in state.get("doc_headers", {}).items()}
    results = {}
    cookies = state.get("cookies", [])
    if cookies and state.get("cookies_available", True):
        count = len(cookies)
        names = [c.get("name") for c in cookies]
        if all(isinstance(n, str) and n for n in names):
            host = sum(n.startswith("__Host-") for n in names)
            results["V3.3.3"] = ("PASS" if host == count else "MANUAL_VERIFY",
                                  f"{host}/{count} observed cookies use __Host-. Confirm any sharing exceptions.")
            if all(isinstance(c.get("secure"), bool) for c in cookies):
                valid = sum(c["secure"] and c["name"].startswith(("__Host-", "__Secure-")) for c in cookies)
                results["V3.3.1"] = ("PASS" if valid == count else "FAIL",
                                      f"{valid}/{count} observed cookies have Secure and a required name prefix.")
            if all(isinstance(c.get("value"), str) for c in cookies):
                size = max(len(c["name"].encode()) + len(c["value"].encode()) for c in cookies)
                results["V3.3.5"] = ("PASS" if size <= 4096 else "FAIL", f"Largest stored cookie name and value: {size} bytes.")
        for key, attribute in [("V3.3.2", "sameSite"), ("V3.3.4", "httpOnly")]:
            observed = sum(bool(c.get(attribute)) for c in cookies)
            results[key] = ("MANUAL_VERIFY", f"{observed}/{count} cookies with recorded {attribute}. Verify intended use.")
    if headers:
        if state.get("protocol") == "https:":
            results["V3.4.1"] = hsts_result(headers.get("strict-transport-security"))
        mime = headers.get("x-content-type-options", "")
        results["V3.4.4"] = ("PASS" if mime.lower() == "nosniff" else "FAIL", f"X-Content-Type-Options: {mime or 'absent'}.")
        if "text/html" in headers.get("content-type", "").lower():
            csp = headers.get("content-security-policy", "")
            results["V3.4.3"] = ("MANUAL_VERIFY" if csp else "FAIL", "CSP present. Review directives." if csp else "No enforced CSP header on this document.")
            results["V3.4.6"] = frame_result(csp)
            policy = headers.get("referrer-policy")
            results["V3.4.5"] = ("MANUAL_VERIFY", f"Referrer-Policy header: {policy or 'absent'}. Verify effective policy.")
    return results


async def asvs_standards_evaluator_node(state: AuditGraphState):
    blocked = unavailable_reason(state)
    observed = {} if blocked else observations(state)
    rows, findings = [], []
    for code, (title, advice) in CONTROLS.items():
        if code.startswith("V3.3."):
            if not state.get("cookies_available", True):
                reason = "Cookie collection was unavailable during this visit."
            elif not state.get("cookies"):
                reason = "No cookies were observed during this visit. Cookie configuration could not be evaluated."
            else:
                reason = "The browser did not return all cookie attributes needed for this check."
        elif not state.get("doc_headers"):
            reason = "No document response headers were captured."
        elif code == "V3.4.1":
            reason = "HSTS requires a confirmed HTTPS response."
        else:
            reason = "The response was not confirmed as an HTML document."
        status, evidence = observed.get(code, ("NOT_TESTED", blocked or reason))
        severity = "medium" if status == "FAIL" else "info"
        rows.append(dict(requirement_id=code, chapter_code="V3", chapter_name=CHAPTER_NAMES["V3"],
                         description=title, status=status, severity=severity, evidence=evidence, remediation=advice))
        if status == "FAIL":
            findings.append(dict(asvs=code, title=title, type=title, detail=evidence, severity=severity,
                                 evidence=evidence, remediation=advice))
    step = state.get("current_step", 1)
    entry = dict(step=step, tool="browser_controls", reason="Review cookies and main document headers",
                 observation_preview=blocked or f"{len(observed)} of {len(rows)} controls have observations.", status="completed")
    return {"asvs_results": rows, "raw_findings": findings, "current_step": step + 1,
            "agent_trace": [*state.get("agent_trace", []), entry]}
