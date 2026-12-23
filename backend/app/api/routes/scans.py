import secrets
from math import ceil
import time
from collections import deque
from app.config import ALLOWED_ORIGINS

from app.core.report_privacy import display_url, public_report
from typing import List
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlmodel import Session, select

from app.core.database import get_session
from app.models.scan import Scan, ScanRequest
from app.core.scope import validate_target_scope, validate_public_page
from app.services.scanner import execute_scan_task
from app.services.checks import deduplicate_findings

router = APIRouter(tags=["Scans"])

def public_scan(scan: Scan) -> Scan:
    return scan.model_copy(update={"url": display_url(scan.url), "results": public_report(scan.results),
                                   "error": public_report(scan.error)})


def normalize_scan_record(scan: Scan, db: Session) -> Scan:
    """Return a normalized view without rewriting saved records on read."""
    if not scan.results:
        return scan
    results = dict(scan.results)
    status = scan.status
    if isinstance(results.get("findings"), list):
        results["findings"] = deduplicate_findings(results["findings"])
    if status == "completed" and not any(
        row.get("status") in ("PASS", "FAIL") for row in results.get("asvs_results") or []
    ):
        status = "not_assessed"
        results.update(scan_status=status, coverage_percentage=0.0, pass_rate_percentage=None)
    return scan.model_copy(update={"status": status, "results": results})


DEMO_HOURLY_LIMIT = 120
DEMO_COOLDOWN = 5
_starts = deque()


def sample_url() -> str:
    origin = ALLOWED_ORIGINS[0].rstrip("/") if ALLOWED_ORIGINS else ""
    return origin + "/demo.html"


def check_demo_limit():
    now = time.monotonic()
    while _starts and now - _starts[0] >= 3600:
        _starts.popleft()
    if len(_starts) >= DEMO_HOURLY_LIMIT:
        wait = ceil(3600 - (now - _starts[0]))
        message = "The demo has reached its shared hourly limit."
    elif _starts and now - _starts[-1] < DEMO_COOLDOWN:
        wait = ceil(DEMO_COOLDOWN - (now - _starts[-1]))
        message = "Another assessment just started."
    else:
        _starts.append(now)
        return

    minutes, seconds = divmod(wait, 60)
    delay = f"{minutes} min {seconds} sec" if minutes else f"{seconds} sec"
    raise HTTPException(
        429, f"{message} Try again in {delay} or open a recent report in History.",
        headers={"Retry-After": str(wait)},
    )



@router.post("/scans", response_model=Scan)
async def start_scan(
    payload: ScanRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_session),
):
    url_str = str(payload.url)
    valid, scope_err = validate_target_scope(url_str)
    if not valid:
        raise HTTPException(
            status_code=400,
            detail=f"Target URL is out of scope or invalid: {scope_err}"
        )

    if url_str != sample_url():
        if not payload.authorized:
            raise HTTPException(403, "Confirm you have permission to assess this website.")
        try:
            await validate_public_page(url_str)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc

    check_demo_limit()
    scan = Scan(
        # Unlisted report links must not be sequential. Stay within JS safe integers.
        id=secrets.randbelow(2**53 - 1) + 1,
        url=display_url(url_str),
        status="queued",
        results={"agent_trace": [], "findings": [], "asvs_results": []}
    )
    db.add(scan)
    db.commit()
    db.refresh(scan)

    background_tasks.add_task(
        execute_scan_task,
        scan.id,
        url_str,
        use_local_fallback=url_str == sample_url(),
    )
    return scan

@router.get("/scans/{scan_id}", response_model=Scan)
def get_scan(scan_id: int, db: Session = Depends(get_session)):
    scan = db.get(Scan, scan_id)
    if not scan:
        raise HTTPException(status_code=404, detail="Scan not found")
    return public_scan(normalize_scan_record(scan, db))

@router.get("/scans/{scan_id}/stream")
async def stream_scan_progress(scan_id: int):
    """
    Server-Sent Events (SSE) stream yielding real-time browser session state,
    agent execution traces, and final report. Ideal for live UI progress indicators.
    """
    import json
    import asyncio
    from fastapi.responses import StreamingResponse
    from app.core.database import engine

    async def event_generator():
        last_step_count = -1
        last_status = None
        seen_browser_session = False
        iteration = 0
        max_idle_ticks = 800  # 800 * 0.25s = 200 seconds safety

        # Send initial connected comment to immediately flush headers to client
        yield ": connected\n\n"

        while iteration < max_idle_ticks:
            iteration += 1
            with Session(engine) as db:
                scan = db.get(Scan, scan_id)
                if not scan:
                    yield f"event: error\ndata: {json.dumps({'error': 'Scan not found'})}\n\n"
                    break

                normalized = public_scan(normalize_scan_record(scan, db))
                status = normalized.status
                results = normalized.results or {}
                trace = results.get("agent_trace", [])
                browser_session = results.get("browser_session")

                has_new_session = bool(browser_session and not seen_browser_session)
                has_new_trace = len(trace) != last_step_count
                status_changed = status != last_status

                if has_new_trace or status_changed or has_new_session:
                    last_step_count = len(trace)
                    last_status = status
                    if browser_session:
                        seen_browser_session = True

                    payload = {
                        "id": normalized.id,
                        "url": normalized.url,
                        "status": status,
                        "browser_session": browser_session,
                        "trace_count": len(trace),
                        "agent_trace": trace,
                        "latest_step": trace[-1] if trace else None,
                        "error": normalized.error,
                    }
                    if status in ["completed", "failed", "not_assessed"]:
                        payload["results"] = results

                    yield f"event: message\ndata: {json.dumps(payload, default=str)}\n\n"

                if status in ["completed", "failed", "not_assessed"]:
                    yield f"event: done\ndata: {json.dumps({'status': status})}\n\n"
                    break

            await asyncio.sleep(0.25)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )

@router.get("/scans", response_model=List[Scan])
def list_scans(db: Session = Depends(get_session)):
    scans = db.exec(select(Scan).where(Scan.url == sample_url()).order_by(Scan.created_at.desc()).limit(20)).all()
    return [public_scan(normalize_scan_record(s, db)) for s in scans]
