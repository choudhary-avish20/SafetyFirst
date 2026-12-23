import asyncio
import json
from typing import Dict, Any
from google.genai import types

from app.graph.state import AuditGraphState
from app.config import GEMINI_MODEL
from app.services.agent import _get_client

async def synthesizer_node(state: AuditGraphState) -> Dict[str, Any]:
    """Generates the executive summary and synthesizes the finalized audit report."""
    target_url = state.get("target_url", "")
    findings = state.get("raw_findings", [])
    metrics = state.get("metrics", {})
    coverage_pct = state.get("coverage_percentage", 0.0)
    agent_trace = list(state.get("agent_trace", []))
    step = state.get("current_step", 1)

    failed_findings = [f for f in findings if f.get("severity") in ["high", "medium", "low"]]

    default_summary = (
        f"Evaluated {metrics.get('total_evaluated', 0)} of {metrics.get('total_requirements', 0)} "
        f"cookie and header controls ({coverage_pct}% coverage). "
        f"{len(failed_findings)} findings on the observed page. "
        "Results apply only to the sampled browser session."
    )

    rows = state.get("asvs_results", [])
    if rows and not metrics.get("total_evaluated"):
        reasons = {row.get("evidence") for row in rows}
        if len(reasons) == 1:
            default_summary += " " + str(rows[0].get("evidence", ""))
    summary_text = default_summary
    ai_status = "SKIPPED"
    ai_error = None

    if failed_findings:
        ai_status = "RUNNING"
        try:
            client = _get_client()
            if client is None:
                raise RuntimeError("AI summaries are not configured")
            # The model may prioritize a documented action but cannot invent claims.
            choices = {row["requirement_id"]: row["remediation"] for row in rows
                       if row.get("status") == "FAIL" and row.get("remediation")}
            prompt = ("Select one priority for developer review from these observations. "
                      "Return only the exact control ID. " + json.dumps([
                          [row["requirement_id"], row["evidence"]] for row in rows
                          if row.get("requirement_id") in choices
                      ]))
            resp = await asyncio.wait_for(client.aio.models.generate_content(
                model=GEMINI_MODEL, contents=prompt,
                config=types.GenerateContentConfig(max_output_tokens=300),
            ), timeout=12)
            priority = (resp.text or "").strip()
            if priority not in choices:
                raise ValueError("Unrecognized priority")
            summary_text += f" Gemini suggests reviewing {priority} first. {choices[priority]}"
            ai_status = "SUCCESS"
        except Exception as exc:
            ai_status = "FAILED"
            ai_error = type(exc).__name__
            summary_text += " AI prioritization unavailable. Showing browser results."

    trace_entry = {
        "step": step,
        "tool": "report_synthesizer",
        "reason": "Prepared the assessment summary and next steps",
        "observation_preview": summary_text,
        "status": "completed",
    }
    agent_trace.append(trace_entry)

    final_report = {
        "target_url": target_url,
        "workflow": "browser_assessment",
        "scan_status": state.get("scan_status", "completed"),
        "coverage_percentage": coverage_pct,
        "pass_rate_percentage": state.get("pass_rate_percentage"),
        "summary": summary_text,
        "ai_synthesis_status": ai_status,
        "ai_synthesis_error": ai_error,
        "metrics": metrics,
        "findings": findings,
        "asvs_results": state.get("asvs_results", []),
        "chapter_breakdown": state.get("chapter_breakdown", {}),
        "agent_trace": agent_trace,
        "raw_headers": state.get("doc_headers", {}),
        "screenshot": state.get("baseline_screenshot"),
    }

    return {
        "summary": summary_text,
        "ai_synthesis_status": ai_status,
        "ai_error": ai_error,
        "agent_trace": agent_trace,
        "final_report": final_report,
    }
