import asyncio
import hmac
import os
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import (
    FastAPI,
    Header,
    HTTPException,
    Request,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import store
from .ai import model_ready
from .config import settings
from .github import GitHub
from .models import Activity, Scan, ScanRequest
from .security import DEMO_ORIGIN, safe_repo, safe_url
from .workflow import run_scan, verify_proposal


@asynccontextmanager
async def lifespan(app):
    store.init()
    yield


app = FastAPI(title="BugHunter AI", version="1.0.0", lifespan=lifespan)
pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="bughunter")
limits = {}
global_events = deque()
queued = set()


def admin(token):
    return bool(
        settings.admin_token
        and token
        and hmac.compare_digest(token, settings.admin_token)
    )


def authorized(scan, token):
    return scan.kind == "demo" or admin(token)


def view(scan):
    data = scan.model_dump()
    data["quality_score"] = scan.quality_score
    for proposal in data["proposals"]:
        proposal.pop("replacement", None)
        proposal.pop("base_sha", None)
    return data


def get_run(run_id, token):
    scan = store.get(run_id)
    if not scan or not authorized(scan, token):
        raise HTTPException(404, "Run not found.")
    return scan


def limit(request):
    # Bounded per-process rate and queue. Use gateway-level throttling for distributed production.
    key = request.client.host if request.client else "unknown"
    now = time.monotonic()
    with store.lock:
        for k in list(limits):
            if not limits[k] or now - limits[k][-1] > 60:
                del limits[k]
        events = limits.setdefault(key, deque())
        while events and now - events[0] > 60:
            events.popleft()
        while global_events and now - global_events[0] > 60:
            global_events.popleft()
        if len(events) >= 5 or len(global_events) >= 20 or len(queued) >= 8:
            raise HTTPException(429, "Runner is busy. Try again in a minute.")
        events.append(now)
        global_events.append(now)


def dispatch(run_id, func, *args):
    if settings.task_mode == "celery":
        from .tasks import scan_task, verify_task

        task = scan_task if func == run_scan else verify_task
        task.delay(run_id, *args)
    else:
        with store.lock:
            if len(queued) >= 8:
                raise HTTPException(429, "Local runner queue is full.")
            job = (
                run_id,
                func.__name__,
                *([args[0]] if isinstance(args[0], str) else []),
            )
            queued.add(job)
        try:
            future = pool.submit(func, run_id, *args)
        except Exception:
            with store.lock:
                queued.discard(job)
            raise

        def done(_):
            with store.lock:
                queued.discard(job)

        future.add_done_callback(done)


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "version": "1.0.0",
        "ai_configured": model_ready(),
        "public_demo": settings.public_demo,
        "external_targets": bool(settings.admin_token and settings.hosts),
        "repositories": bool(settings.admin_token and settings.repositories),
        "task_mode": settings.task_mode,
    }


@app.post("/api/runs", status_code=202)
def create_run(
    data: ScanRequest,
    request: Request,
    x_admin_token: str | None = Header(default=None),
):
    if data.kind == "demo":
        if not settings.public_demo and not admin(x_admin_token):
            raise HTTPException(403, "Public demo disabled.")
        if not admin(x_admin_token):
            data.ai_opt_in = False
    elif not admin(x_admin_token):
        raise HTTPException(403, "Operator token required for external targets.")
    try:
        target = (
            DEMO_ORIGIN + "/"
            if data.kind == "demo"
            else safe_url(data.target)
            if data.kind == "website"
            else safe_repo(data.target)
        )
    except ValueError as e:
        raise HTTPException(400, str(e))
    limit(request)
    scan = Scan(kind=data.kind, target=target, max_pages=data.max_pages)
    store.save(scan)
    try:
        dispatch(scan.id, run_scan, data.model_dump())
    except Exception:
        scan.status = "failed"
        scan.error = "Could not enqueue the run."
        store.save(scan)
        raise HTTPException(503, "Could not enqueue scan.")
    return view(scan)


@app.get("/api/runs")
def list_runs(x_admin_token: str | None = Header(default=None)):
    return [view(s) for s in store.list_runs(admin(x_admin_token))]


@app.get("/api/runs/{run_id}")
def read_run(run_id: str, x_admin_token: str | None = Header(default=None)):
    return view(get_run(run_id, x_admin_token))


class Decision(BaseModel):
    approve: bool


@app.post("/api/runs/{run_id}/proposals/{proposal_id}/decision")
def repair_decision(
    run_id: str,
    proposal_id: str,
    data: Decision,
    request: Request,
    x_admin_token: str | None = Header(default=None),
):
    limit(request)
    with store.lock:
        scan = get_run(run_id, x_admin_token)
        if scan.status != "completed":
            raise HTTPException(409, "Wait until the scan completes.")
        proposal = next((p for p in scan.proposals if p.id == proposal_id), None)
        if not proposal:
            raise HTTPException(404, "Proposal not found.")
        if proposal.status != "pending" or any(
            p.status == "approved" for p in scan.proposals
        ):
            raise HTTPException(
                409, "A decision was already made or a retest is running."
            )
        proposal.status = "approved" if data.approve else "rejected"
        scan.activity.append(
            Activity(
                agent="Reviewer",
                status=proposal.status,
                message=f"Human {'approved' if data.approve else 'rejected'}: {proposal.title}",
            )
        )
        store.save(scan)
        if data.approve:
            try:
                dispatch(run_id, verify_proposal, proposal_id)
            except Exception:
                proposal.status = "pending"
                store.save(scan)
                raise HTTPException(503, "Verification could not be queued.")
    return view(scan)


@app.post("/api/runs/{run_id}/proposals/{proposal_id}/pull-request")
def publish_pull_request(
    run_id: str,
    proposal_id: str,
    data: Decision,
    x_admin_token: str | None = Header(default=None),
):
    if not admin(x_admin_token) or not data.approve:
        raise HTTPException(403, "Explicit operator approval is required.")
    with store.lock:
        scan = get_run(run_id, x_admin_token)
        p = next((p for p in scan.proposals if p.id == proposal_id), None)
        if (
            scan.kind != "repository"
            or not p
            or p.status != "unverified"
            or p.pull_request
        ):
            raise HTTPException(409, "Proposal must pass static validation first.")
        try:
            p.pull_request = GitHub(scan.target).pull_request(p, scan.id)
            p.status = "published"
            store.save(scan)
        except Exception:
            raise HTTPException(
                502,
                "GitHub publication failed; check token permissions, branch and source state.",
            )
    return view(scan)


@app.post("/api/runs/{run_id}/findings/{finding_id}/issue")
def publish_issue(
    run_id: str,
    finding_id: str,
    data: Decision,
    x_admin_token: str | None = Header(default=None),
):
    if not admin(x_admin_token) or not data.approve:
        raise HTTPException(403, "Explicit operator approval is required.")
    scan = get_run(run_id, x_admin_token)
    f = next((f for f in scan.findings if f.id == finding_id), None)
    if scan.kind != "repository" or not f:
        raise HTTPException(409, "Requires a repository finding.")
    try:
        return {"url": GitHub(scan.target).issue(f)}
    except Exception:
        raise HTTPException(502, "GitHub issue creation failed.")


@app.get("/api/runs/{run_id}/report")
def report(run_id: str, x_admin_token: str | None = Header(default=None)):
    scan = get_run(run_id, x_admin_token)
    lines = [
        "# BugHunter AI Quality Report",
        "",
        f"Target: {scan.target}",
        f"Run: {scan.id}",
        f"Status: {scan.status}",
        f"Generated: {scan.finished_at or scan.created_at}",
        f"Diagnosis mode: {scan.ai_mode}",
        f"Quality score (passed / checks): {scan.quality_score if scan.quality_score is not None else 'N/A'}%",
        "",
        "## Tests",
    ]
    for t in scan.tests:
        lines.append(f"- [{t.status.upper()}] {t.title} — {t.url}: {t.detail}")
    lines += ["", "## Findings"]
    for f in scan.findings:
        lines += [
            f"### {f.severity.upper()} — {f.title}",
            f"- Location: {f.url}",
            f"- Evidence: {f.evidence}",
            f"- Diagnosis: {f.diagnosis}",
            f"- Recommendation: {f.recommendation}",
        ]
    lines += ["", "## Repair proposals"]
    for p in scan.proposals:
        lines += [f"- {p.title}: {p.status}. {p.verification or p.review}"]
    lines += [
        "",
        "## Limitations",
        "Bounded, non-destructive checks; not a security audit or exhaustive accessibility/performance review. Runtime repository verification is not performed.",
    ]
    return PlainTextResponse(
        "\n".join(lines),
        media_type="text/markdown",
        headers={
            "Content-Disposition": f'attachment; filename="bughunter-{scan.id[:8]}.md"'
        },
    )


@app.websocket("/ws/runs/{run_id}")
async def stream(ws: WebSocket, run_id: str):
    await ws.accept()
    try:
        auth = await asyncio.wait_for(ws.receive_json(), timeout=5)
        token = auth.get("token") if isinstance(auth, dict) else None
        last = ""
        for _ in range(300):
            scan = await asyncio.to_thread(store.get, run_id)
            if not scan or not authorized(scan, token):
                await ws.close(code=4404)
                return
            data = view(scan)
            encoded = scan.model_dump_json()
            if encoded != last:
                await ws.send_json(data)
                last = encoded
            await asyncio.sleep(1)
        await ws.close()
    except (WebSocketDisconnect, asyncio.TimeoutError, ValueError):
        return


@app.exception_handler(HTTPException)
async def http_error(request, exc):
    return JSONResponse(
        {"detail": exc.detail}, status_code=exc.status_code, headers=exc.headers
    )


dist = Path(
    os.environ.get(
        "FRONTEND_DIST", Path(__file__).resolve().parents[2] / "frontend" / "dist"
    )
)
if (dist / "index.html").exists():
    app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
