"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { createScan } from "@/lib/api";
import { Button } from "@/components/ui/button";
import type { Scan } from "@/lib/types";

interface MissionComposerProps {
  onScanCreated?: (scan: Scan) => void;
}

export function MissionComposer({ onScanCreated }: MissionComposerProps) {
  const router = useRouter();
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Ensure isSubmitting is reset when navigating back via Next.js or browser bfcache
  useEffect(() => {
    const handlePageShow = () => {
      setIsSubmitting(false);
    };

    window.addEventListener("pageshow", handlePageShow);
    return () => window.removeEventListener("pageshow", handlePageShow);
  }, []);

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (isSubmitting) return;
    setIsSubmitting(true);
    setErrorMessage(null);
    try {
      const url = new URL("/demo.html", window.location.origin);
      const scan = await createScan({ url: url.href });
      onScanCreated?.(scan);
      router.push("/scan/" + scan.id);
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : "Unable to start assessment.");
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <form id="composer" onSubmit={handleSubmit} className="mx-auto w-full max-w-3xl rounded-3xl border border-[#d5dee7] bg-white p-5 text-left shadow-lg">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-sm font-semibold text-slate-800">Demo target</p>
          <a href="/demo.html" target="_blank" rel="noopener noreferrer" className="text-sm text-blue-700 underline underline-offset-4">
            Preview the sample storefront ↗
          </a>
        </div>
        <Button type="submit" variant="primary" disabled={isSubmitting}>
          {isSubmitting ? "Starting…" : "Start assessment"}
        </Button>
      </div>
      <p className="mt-3 text-xs text-slate-600">This demo assesses only the sample storefront. After inactivity, the server can take about a minute to start.</p>
      {errorMessage && <p role="alert" className="mt-2 text-sm text-red-700">{errorMessage}</p>}
    </form>
  );
}
