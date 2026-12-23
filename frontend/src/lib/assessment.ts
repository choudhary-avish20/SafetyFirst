import type { Scan, ScanResults } from "./types";

export function technicalRows(results: ScanResults | null) {
  const noCookies = results?.agent_trace?.some(step =>
    step.tool === "recon_agent" && step.observation_preview?.includes("Observed 0 cookies")
  );
  return (results?.asvs_results || []).map(row =>
    noCookies && row.status === "NOT_TESTED" && row.requirement_id.startsWith("V3.3.") &&
    row.evidence === "Insufficient applicable browser evidence."
      ? { ...row, evidence: "No cookies were observed during this visit. Cookie configuration could not be evaluated." }
      : row
  );
}

const labels: Record<string, string> = {
  tinyfish_browser_api: "TinyFish browser session",
  playwright_local: "Local browser session",
  browser_navigator: "Open page",
  recon_agent: "Capture browser observations",
  browser_controls: "Review cookies and headers",
  evidence_validator: "Verify results and coverage",
  report_synthesizer: "Prepare report",
};

export function stepLabel(tool: string = "") {
  return labels[tool] || tool.replaceAll("_", " ") || "Assessment step";
}

export function durationLabel(ms: unknown) {
  if (typeof ms !== "number" || !Number.isFinite(ms) || ms <= 0) return "Duration unavailable";
  if (ms < 1000) return "<1 s";
  const seconds = Math.floor(ms / 1000);
  return [Math.floor(seconds / 60), seconds % 60].map(v => String(v).padStart(2, "0")).join(":");
}

export function failureMessage(error: unknown) {
  const reason = typeof error === "string" ? error.trim() : "";
  const access = "SafetyFirst couldn’t access this site. You may not have permission to access it.";
  if (!reason) return access;
  if (/navigation timeout|page\.goto: timeout/i.test(reason)) {
    return "SafetyFirst couldn’t access this site before the timeout. The site may be slow or restrict access. Check your permissions and try again.";
  }
  if (/access denied|forbidden|unauthorized|HTTP (401|403)|refused the connection|could not open the page|cannot be reached|without a document response/i.test(reason)) {
    return access + " " + reason;
  }
  return reason;
}

export function historyDetails(scan: Scan) {
  if (scan.status === "queued") return "Waiting to start";
  if (scan.status === "running") return "Assessment in progress";
  const results = scan.results;
  const duration = durationLabel(results?.elapsed_ms);
  if (scan.status === "failed") {
    const reason = failureMessage(scan.error || results?.error);
    return [reason, duration].join(" · ");
  }
  const rows = results?.asvs_results ?? [];
  const evaluated = rows.filter(r => r.status === "PASS" || r.status === "FAIL").length;
  const coverage = rows.length ? Math.round(1000 * evaluated / rows.length) / 10 : null;
  const manual = rows.filter(r => r.status === "MANUAL_VERIFY").length;
  const untested = rows.filter(r => r.status === "NOT_TESTED").length;
  const findings = results?.findings?.length ?? rows.filter(r => r.status === "FAIL").length;
  return [
    coverage === null ? "Coverage unavailable" : coverage + "% coverage",
    findings + (findings === 1 ? " finding" : " findings"),
    manual ? manual + " for manual review" : null,
    untested ? untested + " untested" : null,
    duration,
  ].filter(Boolean).join(" · ");
}

export function reportMetrics(rows: ScanResults["asvs_results"]) {
  const passed = rows.filter(row => row.status === "PASS").length;
  const evaluated = passed + rows.filter(row => row.status === "FAIL").length;
  const percent = (n: number, total: number) =>
    total ? Math.round(1000 * n / total) / 10 : null;
  return {
    passed, evaluated, total: rows.length,
    coverage: percent(evaluated, rows.length),
    passRate: percent(passed, evaluated),
  };
}

export function priorityNote(results: ScanResults | null) {
  const status = results?.ai_synthesis_status;
  if (status === "FAILED") return "AI unavailable. The browser findings and next steps remain available.";
  if (status !== "SUCCESS") return "Browser results only";
  const match = results?.summary?.match(/Gemini suggests reviewing (V[\d.]+) first/);
  if (match && results?.asvs_results?.some(row => row.status === "FAIL" && row.requirement_id === match[1])) {
    return "Gemini selected a review priority from the recorded failures. The rules determined each result.";
  }
  return "AI-assisted summary";
}
