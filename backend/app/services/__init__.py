"""Domain services package."""
from typing import Any

__all__ = [
    "evaluate_asvs_requirements",
    "deduplicate_findings",
    "REQUIRED_HEADERS",
    "DOM_AUDIT_JS",
    "execute_scan_task",
    "update_scan_status",
    "save_live_trace",
]

def __getattr__(name: str) -> Any:
    if name in ("evaluate_asvs_requirements", "deduplicate_findings", "REQUIRED_HEADERS", "DOM_AUDIT_JS"):
        from app.services import checks
        return getattr(checks, name)
    if name in ("execute_scan_task", "update_scan_status", "save_live_trace"):
        from app.services import scanner
        return getattr(scanner, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
