"use client";

import { useScanStore } from "@/stores/scan-store";
import { durationLabel } from "@/lib/assessment";
import { formatElapsed } from "@/lib/utils";
import { useEffect, useState } from "react";
import { Clock } from "lucide-react";

export function ElapsedTimer() {
  const startTime = useScanStore((s) => s.startTime);
  const elapsed = useScanStore((s) => s.results?.elapsed_ms);
  const status = useScanStore((s) => s.status);
  const terminal = status === "completed" || status === "failed" || status === "not_assessed";
  const [tick, setTick] = useState(0);

  useEffect(() => {
    if (terminal || !startTime) return;
    const interval = setInterval(() => setTick(Date.now()), 1000);
    return () => clearInterval(interval);
  }, [startTime, terminal]);

  const seconds = Math.max(0, (tick - (startTime ?? tick)) / 1000);
  return (
    <div className="flex items-center gap-1.5 px-2 py-1 rounded bg-[#f5f7fa] border border-[#dfe5ec] text-[11px] font-mono text-[#15202b]">
      <Clock className="h-3 w-3 text-[#5d6b7b]" />
      <span>{terminal ? durationLabel(elapsed) : formatElapsed(seconds)}</span>
    </div>
  );
}
