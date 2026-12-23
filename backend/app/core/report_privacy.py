"""Remove URL secrets from saved and displayed report fields."""
import re
from urllib.parse import urlsplit

_URL = re.compile(r"https?://[^\s`<>\"']+", re.I)


def display_url(url):
    try:
        parts = urlsplit(url)
        return parts._replace(netloc=parts.netloc.rsplit("@", 1)[-1], query="", fragment="").geturl()
    except ValueError:
        return "[redacted URL]"


def public_report(value):
    if isinstance(value, list):
        return [public_report(item) for item in value]
    if isinstance(value, dict):
        # Legacy JSON may include numeric ratings and model-written grading prose.
        value = dict(value)
        if "score" in value or "grade" in value:
            if re.search(r"\b(score|grade|grading)\b|/100", str(value.get("summary", "")), re.I):
                value["summary"] = "Historical assessment. Review the recorded observations and coverage below."
        if value.get("tool") and re.search(r"\b(score|grade|grading|scoring)\b|/100",
                                           str(value.get("observation_preview", "")) + " " + str(value.get("reason", "")), re.I):
            value["observation_preview"] = "See the report for coverage and findings."
            value["reason"] = "Review assessment results"
        return {key: public_report(item) for key, item in value.items()
                if key.lower() not in {"grade", "score", "raw_headers", "cdp_url", "live_view_url", "session_id"}}
    if isinstance(value, str):
        if "Page.goto: Timeout" in value:
            return "Navigation timeout. The page did not load before the deadline. No controls were evaluated."
        value = re.sub(r"Session ID: '[^']*'\.?", "Browser session connected.", value)
        return _URL.sub(lambda match: display_url(match.group()), value)
    return value
