import type { ASVSTestItem } from "@/lib/types";
import { reportMetrics } from "@/lib/assessment";

export function ReportMetrics({ rows }: { rows: ASVSTestItem[] }) {
  const { passed, evaluated, total, coverage, passRate } = reportMetrics(rows);
  const values = [
    ["Coverage", coverage, total ? `${evaluated} of ${total} evaluated` : "No controls recorded"],
    ["Pass rate", passRate, evaluated ? `${passed} of ${evaluated} evaluated passed` : "No decisions yet"],
  ] as const;
  return (
    <dl className="grid grid-cols-2 divide-x divide-slate-200 rounded-xl border border-slate-200 bg-slate-50 py-4 text-left">
      {values.map(([name, percent, explanation]) => (
        <div key={name} className="px-4">
          <dt className="text-xs font-semibold text-slate-600">{name}</dt>
          <dd className="my-1 text-2xl font-semibold tabular-nums text-slate-900">{percent === null ? "—" : percent + "%"}</dd>
          <dd className="text-xs text-slate-600">{explanation}</dd>
        </div>
      ))}
    </dl>
  );
}
