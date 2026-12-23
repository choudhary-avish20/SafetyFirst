from time import monotonic
from app.core.report_privacy import public_report
import asyncio
from typing import Optional, Dict, Any
from sqlmodel import Session
from sqlalchemy.orm.attributes import flag_modified

from app.config import MAX_CONCURRENT_SESSIONS
from app.core.database import engine
from app.models.scan import Scan
from app.core.scope import validate_target_scope

tinyfish_semaphore = asyncio.Semaphore(MAX_CONCURRENT_SESSIONS)

def update_scan_status(scan_id: int, status: str, error: Optional[str] = None) -> None:
    """Updates scan execution status and optional error message in SQLite."""
    with Session(engine) as db:
        scan = db.get(Scan, scan_id)
        if scan:
            scan.status = status
            if error:
                scan.error = error
            db.add(scan)
            db.commit()

def save_live_trace(scan_id: int, trace: list) -> None:
    """Writes intermediate tool steps to SQLite so polling clients show live progress."""
    with Session(engine) as db:
        scan = db.get(Scan, scan_id)
        if scan:
            if not scan.results:
                scan.results = {}
            scan.results["agent_trace"] = public_report(list(trace))
            flag_modified(scan, "results")
            db.add(scan)
            db.commit()

def save_browser_session(scan_id: int, session_info: Dict[str, Any]) -> None:
    """Writes browser session details (provider, session_id, cdp_url, status) to SQLite."""
    with Session(engine) as db:
        scan = db.get(Scan, scan_id)
        if scan:
            if not scan.results:
                scan.results = {}
            scan.results["browser_session"] = public_report(dict(session_info))
            flag_modified(scan, "results")
            db.add(scan)
            db.commit()

def _save_scan_report(scan_id: int, report: Dict[str, Any]) -> None:
    """Persists finalized audit report to the database with coverage and completion status."""
    with Session(engine) as db:
        scan = db.get(Scan, scan_id)
        if not scan:
            return

        asvs_results = report.get("asvs_results", [])
        evaluated = [
            r for r in asvs_results
            if (isinstance(r, dict) and r.get("status") in ["PASS", "FAIL"])
            or (hasattr(r, "status") and getattr(r, "status") in ["PASS", "FAIL"])
        ]
        if report.get("scan_status") == "failed":
            scan.status = "failed"
            scan.error = report.get("error") or report.get("summary") or "Target cannot be reached. Session terminated."
        elif len(evaluated) == 0:
            scan.status = "not_assessed"
        else:
            scan.status = report.get("scan_status", "completed")

        scan.results = report
        flag_modified(scan, "results")
        db.add(scan)
        db.commit()

async def execute_scan_task(
    scan_id: int,
    target_url: str,
    use_local_fallback: bool = False,
) -> None:
    """Run the single browser assessment after scope validation."""
    started = monotonic()

    def elapsed():
        return max(1, round((monotonic() - started) * 1000))

    # 1. Target Scope Validation
    valid, scope_err = validate_target_scope(target_url)
    if not valid:
        update_scan_status(scan_id, "failed", f"Out-of-scope target rejected: {scope_err}")
        with Session(engine) as db:
            scan = db.get(Scan, scan_id)
            if scan:
                scan.results = {
                    "elapsed_ms": elapsed(),
                    "error": f"Target URL out of scope: {scope_err}",
                    "findings": [],
                    "asvs_results": [],
                }
                flag_modified(scan, "results")
                db.add(scan)
                db.commit()
        return

    async with tinyfish_semaphore:
        update_scan_status(scan_id, "running")
        try:
            from app.graph.runner import run_langgraph_security_audit
            report = await run_langgraph_security_audit(
                target_url=target_url,
                use_local_fallback=use_local_fallback,
                on_step_callback=lambda trace: save_live_trace(scan_id, trace),
                on_session_callback=lambda session_info: save_browser_session(scan_id, session_info),
            )
            report["elapsed_ms"] = elapsed()
            _save_scan_report(scan_id, public_report(report))
        except Exception as exc:
            with Session(engine) as db:
                scan = db.get(Scan, scan_id)
                if scan:
                    scan.status = "failed"
                    scan.error = public_report(str(exc))
                    scan.results = {**(scan.results or {}), "elapsed_ms": elapsed()}
                    db.add(scan)
                    db.commit()
        return
