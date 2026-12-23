import type { Scan, ScanRequest } from "./types";
import { getBackendUrl } from "./backend-url";

async function fetchJSON<T>(path: string, init?: RequestInit): Promise<T> {
  const base = getBackendUrl();
  const url = `${base}${path}`;
  const res = await fetch(url, {
    cache: "no-store",
    ...init,
    headers: {
      "Content-Type": "application/json",
      Pragma: "no-cache",
      "Cache-Control": "no-cache, no-store, must-revalidate",
      ...init?.headers,
    },
  });

  if (!res.ok) {
    let errorDetail = `API Error ${res.status}: ${res.statusText}`;
    try {
      const errJson = await res.json();
      if (errJson.detail) {
        errorDetail = typeof errJson.detail === "string" ? errJson.detail : JSON.stringify(errJson.detail);
      }
    } catch {
      const errText = await res.text();
      if (errText) errorDetail = errText;
    }
    throw new Error(errorDetail);
  }

  return res.json() as Promise<T>;
}

export async function createScan(payload: ScanRequest): Promise<Scan> {
  return fetchJSON<Scan>("/api/scans", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function getScan(id: number | string): Promise<Scan> {
  return fetchJSON<Scan>(`/api/scans/${id}`);
}

export async function listScans(): Promise<Scan[]> {
  return fetchJSON<Scan[]>("/api/scans");
}

export function getSSEStreamUrl(scanId: number | string): string {
  const base = getBackendUrl();
  return `${base}/api/scans/${scanId}/stream`;
}
