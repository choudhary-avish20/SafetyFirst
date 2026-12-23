import test from "node:test";
import assert from "node:assert/strict";
import { durationLabel, failureMessage, historyDetails, stepLabel, technicalRows } from "../src/lib/assessment.ts";

test("saved elapsed time never invents a duration for an older report", () => {
  assert.equal(durationLabel(undefined), "Duration unavailable");
  assert.equal(durationLabel(815), "<1 s");
  assert.equal(durationLabel(75123), "01:15");
});
test("legacy timeline and step labels", () => {
  assert.equal(stepLabel("browser_controls"), "Review cookies and headers");
  assert.equal(stepLabel("evidence_validator"), "Verify results and coverage");
});
test("legacy cookie explanations require an actual zero-cookie observation", () => {
  const row = {requirement_id:"V3.3.1", status:"NOT_TESTED", evidence:"Insufficient applicable browser evidence."};
  const results = {asvs_results:[row], agent_trace:[]};
  assert.equal(technicalRows(results)[0].evidence, row.evidence);
  results.agent_trace.push({tool:"recon_agent", observation_preview:"Observed 0 cookies and 16 response headers."});
  assert.match(technicalRows(results)[0].evidence, /No cookies/);
  assert.equal(row.evidence, "Insufficient applicable browser evidence.");
});

test("history shows scoped results and elapsed time", () => {
  const asvs_results = ["PASS","PASS","PASS","FAIL","FAIL",...Array(5).fill("MANUAL_VERIFY")].map(status=>({status}));
  assert.equal(historyDetails({status:"completed", results:{elapsed_ms:31169, asvs_results, findings:[{},{}]}}),
    "50% coverage · 2 findings · 5 for manual review · 00:31");
});
test("failed history entries show a reason and duration without invented results", () => {
  assert.match(historyDetails({status:"failed", error:"Navigation timeout", results:{elapsed_ms:24667}}),
    /couldn’t access.*timeout.*permissions.*00:24/);
});
test("missing history data stays distinct from zero coverage", () => {
  assert.match(historyDetails({status:"completed",results:null}), /Coverage unavailable/);
  assert.match(historyDetails({status:"not_assessed",results:{asvs_results:[{status:"NOT_TESTED"}]}}), /^0% coverage/);
  assert.equal(historyDetails({status:"running"}),"Assessment in progress");
});

import { reportMetrics, priorityNote } from "../src/lib/assessment.ts";
test("coverage and pass rate have different denominators", () => {
  const rows = ["PASS","PASS","PASS","FAIL","FAIL",...Array(5).fill("MANUAL_VERIFY")].map(status=>({status}));
  assert.deepEqual(reportMetrics(rows), {passed:3, evaluated:5, total:10, coverage:50, passRate:60});
  assert.equal(reportMetrics([{status:"ERROR"},{status:"NOT_TESTED"}]).passRate, null);
  assert.equal(reportMetrics([]).coverage, null);
  assert.equal(reportMetrics([{status:"FAIL"}]).passRate, 0);
});
test("credit AI prioritization only for a recorded failure", () => {
  const sample = {ai_synthesis_status:"SUCCESS",summary:"Gemini suggests reviewing V3.4.3 first.",asvs_results:[]};
  assert.equal(priorityNote(sample),"AI-assisted summary");
  sample.asvs_results.push({requirement_id:"V3.4.3",status:"FAIL"});
  assert.match(priorityNote(sample),/recorded failures/);
  assert.match(priorityNote({ai_synthesis_status:"FAILED"}),/AI unavailable/);
  assert.equal(priorityNote(null),"Browser results only");
});

test("site access failures explain permission uncertainty and preserve unrelated errors", () => {
  assert.match(failureMessage(null), /may not have permission/);
  assert.match(failureMessage("HTTP 403 Forbidden"), /may not have permission.*403/);
  assert.equal(failureMessage("Browser launch failed"), "Browser launch failed");
  assert.equal(failureMessage("Could not resolve the website address."), "Could not resolve the website address.");
});
