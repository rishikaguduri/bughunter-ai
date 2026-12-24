# System architecture

The app follows a bounded workflow rather than unrestricted model-led browser control.

## Layers

1. **Frontend** — React SPA, TypeScript, Tailwind, custom dashboard styles. One same-origin API. Operator token exists only in tab memory; it is sent via the request header or first WebSocket message.
2. **API** — FastAPI validates target and operator scope, persists a scan before enqueueing it, and exposes reports, approval endpoints and status snapshots.
3. **Execution** — Thread pool in local/demo mode; Celery worker backed by Redis for Compose. Playwright uses an isolated browser context for each scan. The in-memory fixture routes every browser request to known synthetic content.
4. **Orchestration** — LangGraph executes the nine stages. Rules determine real test outcomes. A configured model may produce bounded test hypotheses and assist with diagnosis; malformed or failed responses do not change measured results.
5. **Data** — SQLAlchemy stores typed scan state as JSON inside SQLite or PostgreSQL rows; evidence is stored with each finding. WebSockets stream state changes to the frontend, with regular polling as a fallback.
6. **Repair gate** — Each proposal carries its review and status. A human approves or rejects it. Synthetic fixture changes are applied in a new isolated browser context, then retested for the same defect and new findings. Source proposals receive syntax validation only. GitHub writes require a second explicit approval and operator token.

## Agent stages

| Stage | Actual work |
|---|---|
| Planner | Validate scope and establish bounded test budget |
| Explorer | Prepare restricted discovery strategy |
| Test Engineer | Select deterministic browser/static checks; optional model hypotheses |
| Execution | Crawl, inspect and collect test evidence |
| Bug Detection | Convert failed measured checks into findings |
| Debugger | Rule-based diagnosis; optional provider-assisted recommendation |
| Developer | Generate focused supported repairs and diffs |
| Reviewer | Assess scope and verification requirements |
| Verification | Gate pending changes on human approval; run retests afterward |

## API

- `GET /api/health` — engine status and configured capabilities
- `POST /api/runs` — enqueue authorised scan
- `GET /api/runs`, `GET /api/runs/{id}` — list/read results
- `WS /ws/runs/{id}` — first message `{"token":""}`, then state snapshots
- `POST /api/runs/{id}/proposals/{pid}/decision` — `{"approve":true|false}`
- `POST /api/runs/{id}/proposals/{pid}/pull-request` — explicitly approved draft PR
- `POST /api/runs/{id}/findings/{fid}/issue` — explicitly approved issue
- `GET /api/runs/{id}/report` — downloadable Markdown report

## Test and severity policy

A score is the number of passed checks divided by all recorded checks, rounded to a percentage; it does not represent statistical reliability, security or WCAG conformance. Failed checks are classified by deterministic impact heuristics. Screenshot evidence is stored per finding. A repair's verified status applies to that one fixture repair, not a cumulative patch or a production site.
