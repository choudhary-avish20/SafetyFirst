import type { ASVSTestItem, FindingItem } from "@/lib/types";

interface Props {
  findings: FindingItem[];
  asvsResults: ASVSTestItem[];
}

export function ExecutiveLapsesGrid({ findings, asvsResults }: Props) {
  const manual = asvsResults.filter(row => row.status === "MANUAL_VERIFY");
  const failed = asvsResults.filter(row => row.status === "FAIL");
  const cards = findings.length ? findings : failed.map(row => ({
    ...row, title: row.description, asvs: row.requirement_id,
  }));
  return (
    <section className="space-y-3 text-[#15202b]">
      <h2 className="font-semibold text-lg">Findings from this visit ({cards.length})</h2>
      <p className="text-sm text-slate-600">
        {cards.length
          ? "These observations apply to the sampled page. They do not establish that an attack is possible."
          : "Check the technical report for unresolved controls before drawing conclusions."}
      </p>
      <div className="grid gap-4 md:grid-cols-2">
        {cards.map((item: FindingItem, index) => (
          <article key={index} className="break-words rounded-2xl border border-slate-200 bg-white p-5 space-y-3">
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded bg-orange-50 px-2 py-1 text-xs font-mono text-orange-900">
                {item.asvs || item.requirement_id || "Observation"}
              </span>
              <h3 className="font-semibold">{item.title || item.type || item.category || "Browser finding"}</h3>
            </div>
            <p className="text-sm">{item.evidence || item.detail || "No evidence recorded."}</p>
            <div className="rounded-lg bg-slate-50 p-3 text-sm">
              <strong className="block mb-1">Next step</strong>
              {item.remediation || "Review the evidence in the technical report."}
            </div>
          </article>
        ))}
      </div>
      {manual.length > 0 && (
        <div className="rounded-2xl border border-amber-200 bg-amber-50 p-5">
          <h3 className="font-semibold">Needs developer review ({manual.length})</h3>
          <p className="mt-1 text-sm">These observations need application context. They count toward neither passes nor failures.</p>
          <ul className="mt-3 divide-y divide-amber-200">
            {manual.map(row => (
              <li className="py-3 text-sm break-words" key={row.requirement_id}>
                <strong>{row.requirement_id} · {row.description || row.chapter_name}</strong>
                <p className="mt-1">{row.evidence}</p>
                <p className="mt-1 text-slate-700">{row.requirement_id === "V3.3.2"
                  ? "Identify what the cookie does and which cross-site flows need it. Then compare the intended behavior with its SameSite setting."
                  : row.remediation}</p>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
