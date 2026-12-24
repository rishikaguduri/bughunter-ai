"""A LangGraph state machine with nine distinct stages and a human repair gate."""

from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from . import store
from .ai import design_tests, diagnose, model_ready
from .browser import CHECKS, scan_browser
from .demo import HOME, REPAIRS
from .github import inspect_repo
from .models import Activity, Proposal, Scan, ScanRequest, now
from .security import DEMO_ORIGIN, safe_repo, safe_url

DIAGNOSES = {
    "Broken internal link": (
        "The linked resource did not respond successfully. The route may be missing or the href may be outdated.",
        "Check the intended route and update the link or restore the destination.",
    ),
    "Missing image alternative text": (
        "An image lacks an alt attribute, which makes its purpose unavailable to assistive technology.",
        "Add a descriptive alt value or an empty alt for a purely decorative image.",
    ),
    "Unlabelled form control": (
        "An input has no associated accessible name.",
        "Connect a visible label with for/id, or provide an appropriate accessible name.",
    ),
    "Mobile horizontal overflow": (
        "Content exceeds the mobile viewport; fixed-width elements are a likely cause.",
        "Inspect overflowing elements and use fluid widths and wrapping.",
    ),
    "Browser console error": (
        "The browser reported a console or runtime error. The exact source requires developer inspection.",
        "Reproduce the error in the browser and repair the originating script.",
    ),
    "Slow page navigation": (
        "Measured browser navigation exceeded the configured threshold.",
        "Profile network, script and rendering costs before optimizing.",
    ),
    "Silently swallowed exception": (
        "A broad exception handler discards errors, hiding operational failures.",
        "Catch specific expected exceptions or propagate unexpected errors.",
    ),
    "Python syntax error": (
        "The source could not be parsed as valid Python.",
        "Correct the syntax at the reported line and run the project's tests.",
    ),
}


class State(TypedDict):
    scan: Scan
    request: ScanRequest


def note(scan, agent, message, progress, status="completed"):
    scan.progress = progress
    scan.activity.append(Activity(agent=agent, status=status, message=message))
    store.save(scan)


def plan(state):
    s, r = state["scan"], state["request"]
    s.status = "running"
    if r.kind == "repository":
        s.target = safe_repo(r.target)
        message = "Plan bounded read-only source inspection, Python syntax and reliability checks."
    else:
        s.target = DEMO_ORIGIN + "/" if r.kind == "demo" else safe_url(r.target)
        message = f"Plan {len(CHECKS)} browser checks per page, up to {r.max_pages} pages. No form submissions."
    if r.ai_opt_in:
        s.ai_mode = "model" if model_ready() else "rules"
        if not model_ready():
            s.ai_warning = (
                "No AI model configured; using deterministic QA checks and diagnosis."
            )
    note(s, "Planner", message, 10)
    return {"scan": s}


def explore(state):
    s = state["scan"]
    note(
        s,
        "Explorer",
        "Target scoped; same-origin links or approved source files will be discovered during execution.",
        20,
    )
    return {"scan": s}


def engineer(state):
    s = state["scan"]
    message = (
        ", ".join(x[0] for x in CHECKS)
        if s.kind != "repository"
        else "Python syntax; silent exception handling"
    )
    if s.ai_mode == "model":
        try:
            proposed = design_tests(
                s.kind,
                [x[0] for x in CHECKS]
                if s.kind != "repository"
                else ["Python syntax", "Silent exception handling"],
            )
            if proposed:
                message += ". Model-generated hypotheses: " + "; ".join(proposed)
        except Exception:
            s.ai_warning = "Model test planning unavailable; bounded deterministic checks retained."
    note(s, "Test Engineer", f"Generated test plan: {message}.", 30)
    return {"scan": s}


def execute(state):
    s, r = state["scan"], state["request"]
    note(
        s,
        "Execution",
        "Executing bounded tests and collecting observations.",
        35,
        "running",
    )
    if s.kind == "repository":
        s.pages, s.tests, s.findings, s.proposals = inspect_repo(s.target)
    else:
        s.pages, s.tests, s.findings = scan_browser(
            s.target, demo=s.kind == "demo", max_pages=r.max_pages
        )
    note(
        s,
        "Execution",
        f"Executed {len(s.tests)} checks across {len(s.pages)} targets.",
        55,
    )
    return {"scan": s}


def detect(state):
    s = state["scan"]
    note(
        s,
        "Bug Detection",
        f"Captured {len(s.findings)} evidence-backed findings; no findings are invented by the model.",
        65,
    )
    return {"scan": s}


def debug(state):
    s = state["scan"]
    for f in s.findings:
        f.diagnosis, f.recommendation = DIAGNOSES.get(
            f.title,
            (
                "A measured check failed. Root cause is not yet established.",
                "Inspect the recorded evidence and reproduce the failure.",
            ),
        )
    if s.ai_mode == "model" and s.findings:
        try:
            values = diagnose(s.findings)
            for f in s.findings:
                v = values.get(f.id, {})
                if isinstance(v.get("diagnosis"), str):
                    f.diagnosis = v["diagnosis"][:500]
                if isinstance(v.get("recommendation"), str):
                    f.recommendation = v["recommendation"][:500]
        except Exception:
            s.ai_mode = "rules"
            s.ai_warning = (
                "Model request did not complete; deterministic diagnosis retained."
            )
    note(
        s,
        "Debugger",
        f"Prepared diagnosis and remediation guidance for {len(s.findings)} findings ({s.ai_mode} mode).",
        75,
    )
    return {"scan": s}


def develop(state):
    s = state["scan"]
    if s.kind == "demo":
        for f in s.findings:
            if f.title not in REPAIRS or f.url != DEMO_ORIGIN + "/":
                continue
            old, new = REPAIRS[f.title]
            replacement = HOME.replace(old, new, 1)
            if replacement == HOME:
                continue
            # Character-level replacement is presented as a readable focused diff.
            diff = (
                "--- a/demo/index.html\n+++ b/demo/index.html\n@@ focused change @@\n-"
                + old
                + "\n+"
                + new
                + "\n"
            )
            s.proposals.append(
                Proposal(
                    title=f"Repair: {f.title}",
                    finding_id=f.id,
                    path="demo/index.html",
                    diff=diff,
                    replacement=replacement,
                )
            )
    note(
        s,
        "Developer",
        f"Produced {len(s.proposals)} bounded repair proposals. Other findings retain advisory guidance.",
        83,
    )
    return {"scan": s}


def review(state):
    s = state["scan"]
    for p in s.proposals:
        if s.kind == "demo":
            p.review = "Focused fixture change. No external code or repository mutation. Browser retest requires approval."
        elif not p.review:
            p.review = "Static review only; project tests are required."
    note(
        s,
        "Reviewer",
        "Reviewed proposal scope and verification requirements. No repository changes made.",
        92,
    )
    return {"scan": s}


def verify_gate(state):
    s = state["scan"]
    s.status = "completed"
    s.finished_at = now()
    note(
        s,
        "Verification",
        "Scan complete. Approve a specific repair to retest the demo or validate a repository proposal."
        if s.proposals
        else "Scan complete. No executable repair proposals.",
        100,
        "waiting" if s.proposals else "completed",
    )
    return {"scan": s}


graph = StateGraph(State)
stages = [
    ("plan", plan),
    ("explore", explore),
    ("engineer", engineer),
    ("execute", execute),
    ("detect", detect),
    ("debug", debug),
    ("develop", develop),
    ("review", review),
    ("verify", verify_gate),
]
for name, func in stages:
    graph.add_node(name, func)
graph.add_edge(START, stages[0][0])
for (a, _), (b, _) in zip(stages, stages[1:]):
    graph.add_edge(a, b)
graph.add_edge(stages[-1][0], END)
pipeline = graph.compile()


def run_scan(run_id, request_dict):
    s = store.get(run_id)
    if not s or s.status != "queued":
        return
    try:
        pipeline.invoke(
            {"scan": s, "request": ScanRequest.model_validate(request_dict)}
        )
    except Exception as exc:
        s = store.get(run_id) or s
        s.status = "failed"
        # Avoid leaking credentials, arbitrary target content or service internals in errors.
        text = str(exc)
        if "Executable doesn't exist" in text or "BrowserType.launch" in text:
            s.error = "Browser could not start. Install Playwright Chromium and its OS dependencies."
        else:
            s.error = f"Scan could not complete ({type(exc).__name__}). Check target access and server logs."
        s.finished_at = now()
        note(s, "Execution", s.error, s.progress, "failed")


def verify_proposal(run_id, proposal_id):
    s = store.get(run_id)
    if s is None:
        return
    p = next((p for p in s.proposals if p.id == proposal_id), None)
    if p is None or p.status != "approved":
        return
    try:
        original = next(f for f in s.findings if f.id == p.finding_id)
        if s.kind == "demo":
            _, tests, findings = scan_browser(
                DEMO_ORIGIN + "/", demo=True, max_pages=s.max_pages, home=p.replacement
            )
            still_present = any(
                f.title == original.title and f.url == original.url for f in findings
            )
            execution_ok = any(
                t.url == original.url
                and t.title == "HTTP response"
                and t.status == "passed"
                for t in tests
            )
            original_fingerprints = {(f.title, f.url) for f in s.findings}
            new_findings = [
                f for f in findings if (f.title, f.url) not in original_fingerprints
            ]
            p.status = (
                "verified"
                if execution_ok and not still_present and not new_findings
                else "failed"
            )
            p.verification = f"Isolated browser retest: {sum(t.status == 'passed' for t in tests)}/{len(tests)} checks passed; targeted defect {'resolved' if p.status == 'verified' else 'not verified'}. New findings: {len(new_findings)}. Other original defects may remain."
        else:
            import ast

            ast.parse(p.replacement)
            p.status = "unverified"
            p.verification = "Static syntax check passed. Runtime behavior was not verified; repository code was not executed."
    except Exception:
        p.status = "failed"
        p.verification = "Retest could not be completed."
    note(
        s,
        "Verification",
        p.verification,
        100,
        "completed" if p.status == "verified" else p.status,
    )
