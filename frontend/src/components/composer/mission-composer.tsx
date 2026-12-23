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
  const [target, setTarget] = useState("");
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
    const input = target.trim();
    if (!input || /\s/.test(input)) {
      setErrorMessage("Enter one website address.");
      return;
    }
    setIsSubmitting(true);
    setErrorMessage(null);
    try {
      const url = new URL(input.includes("://") ? input : "https://" + input);
      if (!["http:", "https:"].includes(url.protocol) || url.username || url.password) {
        throw new Error("Use an HTTP or HTTPS URL without credentials.");
      }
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
      <label htmlFor="target-url" className="text-sm font-semibold text-slate-800">Website URL</label>
      <div className="mt-3 flex flex-col gap-3 sm:flex-row">
        <input id="target-url" inputMode="url" required value={target}
          onChange={(event) => { setTarget(event.target.value); setErrorMessage(null); }}
          placeholder="https://example.com" className="min-w-0 flex-1 rounded-xl border border-slate-300 px-4 py-3 text-slate-900 focus:outline-orange-500" />
        <Button type="submit" variant="primary" disabled={isSubmitting}>
          {isSubmitting ? "Starting…" : "Start assessment"}
        </Button>
      </div>
      <p className="mt-3 text-xs text-slate-600">Only assess sites you own or have permission to review.</p>
      {errorMessage && <p role="alert" className="mt-2 text-sm text-red-700">{errorMessage}</p>}
    </form>
  );
}
