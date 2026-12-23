# SafetyFirst

SafetyFirst helps developers review cookies and response headers on a page they have permission to assess. The dashboard shows a browser timeline, an executive summary and a technical report with the evidence behind each decision.

## Competition demo

This branch runs a live proof of concept on the sample storefront at `/demo.html` or a public page the visitor has permission to review. The API accepts one start every 5 seconds and 120 per rolling hour across all visitors. Limits reset on restart. Use one backend process. History is shared and temporary.

1. Deploy the `demo` branch on Render using the root `render.yaml`. Set `TINYFISH_API_KEY` on Render only. Set `ALLOWED_ORIGINS` to the exact HTTPS frontend origin without a trailing slash. Use `https://placeholder.invalid` until Vercel assigns a URL.
2. Deploy `frontend` from `demo` on Vercel. Set `NEXT_PUBLIC_API_URL` to the Render service origin. Update Render with the final Vercel production origin and open that exact address for judging.

Custom assessments use TinyFish only and require explicit permission confirmation. Enter a public HTTP(S) page without credentials, a custom port, query or fragment. Only storefront reports appear in History. Custom reports and screenshots are temporary and accessible by direct link without authentication. Avoid sensitive data.

For local testing use http://localhost:3000 as the first allowed origin. The demo limits are always enabled on this branch.

## Scope

One browser session provides observations for ten selected OWASP ASVS 5.0.0 V3 controls. The report covers cookie attributes and size (V3.3.1–5), HSTS, CSP, content type protection, referrer policy and framing (V3.4.1 and V3.4.3–6). Some controls require application context and remain manual by design.

Coverage is the number of pass or fail decisions divided by ten. A manual review or missing observation contributes no pass. The current rules can conclude at most six of ten controls. The remaining controls need context. A single document cannot establish site-wide compliance. History shows coverage, findings, manual reviews, untested controls and elapsed time when available. Previous runs retain their original evidence.

If navigation takes longer than 20 seconds, the browser retries once. A second timeout ends the visit before evaluation. Failed runs show the reason and elapsed time separately from completed assessments.

## Workflow

The Next.js dashboard sends a URL to FastAPI. Playwright opens a TinyFish session when configured for a remote target, with local Chromium available for local runs and fallback. LangGraph runs four steps in order.

1. Capture browser observations and a baseline screenshot.
2. Evaluate the selected controls using deterministic rules.
3. Deduplicate findings and calculate coverage.
4. Assemble the report. Gemini can select a recorded failure to prioritize. The summary and remediation text come from recorded observations and predefined guidance. Invalid or unavailable model output leaves the deterministic report intact.

The screenshot provides context for the page visited. The individual observations support control decisions. SQLite stores the timeline and results.

## Local setup

Use a controlled demo app and a single URL without credentials or sensitive query parameters. Keep private session data, screenshots and environment files out of published materials.

From the repository root, start the backend with Python and uv. Set optional TINYFISH_API_KEY, GEMINI_API_KEY and GEMINI_MODEL in backend/.env. Install Chromium for the local browser path.

```sh
cd backend
uv sync
uv run playwright install chromium
uv run uvicorn main:app --reload
```

In a second terminal, start the frontend.

```sh
cd frontend
npm ci
npm run dev
```

Open [localhost:3000](http://localhost:3000). For a local production build, set NEXT_PUBLIC_API_URL to http://localhost:8000 before building. Production deployments require NEXT_PUBLIC_API_URL. Next.js downloads Geist during the build.

## API and tests

POST /api/scans accepts only a JSON object with a single url field. GET /api/scans lists history. GET /api/scans/{id} returns the stored result and GET /api/scans/{id}/stream provides progress events.

Run the following checks from the repository root. The frontend tests use Node 22.18+ for native TypeScript support. The backend tests use synthetic observations and an isolated database for the API round trip.

```sh
(cd backend && uv run python -m unittest discover)
(cd frontend && node --test tests/*.mjs && npm run lint -- --max-warnings 0 && npm run build)
```
