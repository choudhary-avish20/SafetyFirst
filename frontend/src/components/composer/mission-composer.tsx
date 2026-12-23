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
  const [custom, setCustom] = useState(false);
  const [target, setTarget] = useState("");
  const [authorized, setAuthorized] = useState(false);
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
      const input = target.trim();
      let url = new URL("/demo.html", window.location.origin);
      if (custom) {
        if (!authorized || !input || /\s/.test(input)) {
          throw new Error("Enter one website address and confirm permission.");
        }
        url = new URL(input.includes("://") ? input : "https://" + input);
        if (!["https:", "http:"].includes(url.protocol) || url.username || url.password ||
            url.port || /[?#]/.test(url.href)) {
          throw new Error("Use a public HTTP or HTTPS page without credentials, custom ports, queries or fragments.");
        }
      }
      const scan = await createScan({ url: url.href, ...(custom && { authorized }) });
      if (!custom) onScanCreated?.(scan);
      router.push("/scan/" + scan.id);
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : "Unable to start assessment.");
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <form id="composer" onSubmit={handleSubmit} className="mx-auto w-full max-w-3xl rounded-3xl border border-[#d5dee7] bg-white p-5 text-left shadow-lg">
      <fieldset disabled={isSubmitting}>
        <legend className="sr-only">Choose a website to assess</legend>
        <div className="mb-5 flex rounded-xl bg-slate-100 p-1">
          {["Sample storefront", "Your website"].map((label, index) => (
            <button key={label} type="button" aria-pressed={custom === Boolean(index)}
              onClick={() => { setCustom(Boolean(index)); setErrorMessage(null); }}
              className="flex-1 rounded-lg px-2 py-2.5 text-sm font-semibold text-slate-600 aria-pressed:bg-white aria-pressed:text-slate-950 aria-pressed:shadow-sm">
              {label}
            </button>
          ))}
        </div>
        {custom && (
          <div className="mb-4 space-y-3 text-sm text-slate-700">
            <label htmlFor="target-url" className="block font-semibold">Public website URL</label>
            <input id="target-url" inputMode="url" required value={target} autoCapitalize="none" spellCheck={false}
              onChange={(event) => { setTarget(event.target.value); setAuthorized(false); setErrorMessage(null); }}
              placeholder="https://example.com" className="w-full rounded-xl border border-slate-300 bg-white px-4 py-3 text-slate-900 focus:outline-orange-500" />
            <label className="flex items-start gap-2">
              <input type="checkbox" required checked={authorized} className="mt-1 accent-orange-600"
                onChange={(event) => setAuthorized(event.target.checked)} />
              I own this site or have permission to assess it.
            </label>
            <p className="text-xs leading-5">Use a public page without sensitive data. TinyFish visits it and captures a screenshot. The temporary report stays out of History, but anyone with the link can view it.</p>
          </div>
        )}
        <div className="flex flex-wrap items-center justify-between gap-4">
          {!custom && (
            <a href="/demo.html" target="_blank" rel="noopener noreferrer" className="text-sm text-blue-700 underline underline-offset-4">
              Preview the sample storefront ↗
            </a>
          )}
          <Button type="submit" className="ml-auto" variant="primary" disabled={isSubmitting}>
            {isSubmitting ? "Starting…" : "Start assessment"}
          </Button>
        </div>
      </fieldset>
      <p className="mt-3 text-xs text-slate-600">After inactivity, the server can take about a minute to start.</p>
      {errorMessage && <p role="alert" className="mt-2 text-sm text-red-700">{errorMessage}</p>}
    </form>
  );
}
