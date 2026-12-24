# BugHunter AI

**Discover. Diagnose. Repair. Verify.**

An autonomous, evidence-driven software quality engineering workspace. BugHunter AI coordinates nine bounded QA stages through LangGraph, runs genuine Chromium browser checks, captures defects, prepares reviewable repair proposals, and verifies explicitly approved fixture repairs.

> The default live demo uses an intentionally flawed, isolated synthetic store. It does not probe third-party websites or use a language model without configuration.

![BugHunter dashboard after a real demo run](docs/dashboard.png)

## Features

- Real Playwright browser navigation, bounded same-origin link discovery and HTTP response checks
- Desktop/mobile layout checks, page titles, console errors, basic accessible names, image alt attributes, and navigation timings
- Deterministic test-result evidence, severity analytics, browser screenshots and downloadable Markdown reports
- Nine-stage LangGraph pipeline and live WebSocket activity (with REST polling fallback)
- Optional Groq or Gemini test hypotheses and evidence-based diagnosis; deterministic fallback when unavailable
- Human-gated focused repair proposals and isolated browser regression retests against the synthetic fixture
- Read-only GitHub repository inspection for Python syntax and silent exception handlers; statically validated repair suggestions
- Explicit GitHub issue and draft pull request publication, with stale-source detection; no automatic merging
- Responsive React / TypeScript / Tailwind dashboard
- SQLite/local execution for development; PostgreSQL, Redis and Celery configuration for container deployment

## Run locally

Requirements: Python 3.12, Node.js 24, and Git.

### 1. Backend (terminal 1)

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m playwright install chromium
python -m uvicorn app.main:app --reload --port 8000
```

On Linux/macOS use `source .venv/bin/activate`. If Chromium launch reports missing system libraries on Linux, install its supported OS dependencies with `python -m playwright install --with-deps chromium`.

### 2. Frontend (terminal 2)

```powershell
cd frontend
npm ci
npm run dev
```

Visit **http://localhost:5173**. Select **Run a live demo**. A full demo inspection normally produces five intentional defects; approve a repair under **Test runs → Repair proposals** to run a fresh browser verification. Each proposal is verified independently against the original fixture. No repository is created or modified in demo mode.

The API reference is at **http://localhost:8000/docs**. To serve a single production-style app, run `npm run build` in frontend and restart the backend, then open http://localhost:8000.

### Docker

```bash
docker build -t bughunter-ai .
docker run --rm -p 127.0.0.1:8000:8000 bughunter-ai
```

For local PostgreSQL + Redis + Celery (Docker Compose v2):

```bash
docker compose up --build
```

The bundled Compose password is for local development only. Do not expose those services publicly. Configure secrets before using a remote host.

## Architecture

```mermaid
flowchart TD
  UI[React / TypeScript dashboard] --> API[FastAPI + WebSockets]
  API --> Queue[Local thread pool or Celery / Redis]
  Queue --> P[Planner]
  P --> E[Explorer]
  E --> T[Test Engineer]
  T --> X[Execution: Playwright or static source analysis]
  X --> B[Bug Detection]
  B --> D[Debugger: optional Gemini / Groq]
  D --> F[Developer: bounded repair proposals]
  F --> R[Reviewer]
  R --> V[Verification gate]
  V --> Approval{Human approves?}
  Approval -->|Yes| Retest[Isolated fixture retest or static check]
  Approval -->|No| End[No modification]
  Retest --> Report[Quality report]
  API <--> DB[(SQLite or PostgreSQL)]
```

See [architecture details](docs/ARCHITECTURE.md), [security model](SECURITY.md), and [deployment instructions](docs/DEPLOYMENT.md).

## Configuration

Copy `.env.example` into `backend/.env` for direct local execution or to `.env` for Docker Compose.

| Setting | Purpose |
|---|---|
| `PUBLIC_DEMO` | Enable the synthetic public demo (default true). |
| `ADMIN_TOKEN` | High-entropy operator secret for real targets. Enter it in workspace Settings; kept in tab memory. |
| `ALLOWED_HOSTS` | Comma-separated exact authorised public hostnames. External mode is off by default. |
| `ALLOWED_REPOSITORIES` | Exact authorised `owner/repo` values, comma-separated. |
| `GITHUB_TOKEN` | Scoped token for allowed private source access or approved issue/PR writes. |
| `AI_PROVIDER` | `off`, `groq`, or `gemini`. |
| `AI_API_KEY`, `AI_MODEL` | Provider credentials and a current model ID available to your account. |
| `DATABASE_URL` | SQLAlchemy SQLite or PostgreSQL URL. |
| `TASK_MODE`, `REDIS_URL` | `local` or `celery`, with Redis URL for distributed tasks. |
| `CHROMIUM_PATH` | Optional locally installed compatible Chromium binary. |

External targets require operator configuration and explicit scan consent. Repository code is never executed. Model opt-in sends only limited finding evidence and the check catalog, never screenshots, credentials or full source. See the security document before enabling real targets.

## Quality verification

```bash
cd backend
python -m pytest -q
cd ../frontend
npm run build
```

The tests cover target authorization, private-address rejection, the real demo browser, all five fixture repairs, model scoring, mocked GitHub source/repair flows, an end-to-end scan and human-approved retest. CI runs tests and a TypeScript/Vite build on GitHub Actions. The optional browser UI smoke test is available at `scripts/ui_smoke.py`; start the built FastAPI service, then run it using the backend Python environment.

## Deployment

The included Dockerfile is a single-service application image with bundled frontend and Chromium. The Render blueprint provides a demo-only free-tier configuration, subject to the provider's resource constraints. See [deployment](docs/DEPLOYMENT.md).

## Scope and limitations

This v1 is a portfolio-ready, bounded QA workbench, not a replacement for full manual QA or production security testing. The browser checks do not perform arbitrary clicks, credentials, checkout or destructive submission; accessibility and performance checks are lightweight proxies rather than exhaustive audits. Visual checks currently identify layout overflow, not screenshot pixel-diff regressions. Repair generation is deterministic for supported defects; AI-assisted plans and diagnoses require a provider key. Real GitHub code receives static verification only, so review and run the project's own tests before merging. Public demo sessions are shared and ephemeral on free-tier hosting; do not use them for private data.

## License

No open-source license has been selected.
