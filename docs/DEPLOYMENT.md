# Deployment guide

## GitHub

Create a public repository named `bughunter-ai` and push the checked-in source to its main branch. The included GitHub Actions workflow tests on pushes and pull requests. Configure the repository description as "Autonomous multi-agent software quality engineering platform."

The app's source does not require AI provider secrets; the external integration remains disabled until configured.

## Render

This repository contains `render.yaml` and `Dockerfile`. Connect the repository to Render and create a Blueprint (or Docker web service). Choose the no-cost instance if it is offered and review its resource limits before confirming.

- Runtime: Docker
- Dockerfile: `./Dockerfile`
- Health check: `/api/health`
- Start: Dockerfile CMD, listening on the assigned `PORT`
- Public demo: true
- AI provider: off
- External target allowlists and operator token: unset by default

The free blueprint uses SQLite on the instance filesystem. Run history may disappear after restart or redeployment. Chromium can require significant memory; if the instance cannot start the browser reliably, use a container service with more RAM. Do not purchase a paid service without approval. For durable data configure PostgreSQL. For queue separation configure Redis and a worker service. The Compose file shows the local multi-service architecture.

After deployment, open the public URL, confirm `/api/health` returns `status: ok`, run the live demo, inspect real findings, approve a repair and wait for verification, and download the Markdown report. Do not call deployment successful merely because the frontend loaded.

## Optional real integrations

1. Configure a server-generated operator token and exact authorized host/repository allowlists.
2. For GitHub writes, configure a fine-grained scoped token with minimum repository permissions for the approved repo; leave writes disabled otherwise.
3. To use a model, create a provider key and select an available model; set `AI_PROVIDER`, `AI_API_KEY` and `AI_MODEL` via the hosting provider's secret settings.
4. Follow SECURITY.md for isolated worker setup before enabling external browser scans.
