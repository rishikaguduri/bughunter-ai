from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field, model_validator


def now():
    return datetime.now(timezone.utc).isoformat()


def uid():
    return str(uuid4())


AGENTS = [
    "Planner",
    "Explorer",
    "Test Engineer",
    "Execution",
    "Bug Detection",
    "Debugger",
    "Developer",
    "Reviewer",
    "Verification",
]


class ScanRequest(BaseModel):
    kind: Literal["demo", "website", "repository"] = "demo"
    target: str = Field(default="", max_length=500)
    authorized: bool = False
    max_pages: int = Field(default=3, ge=1, le=5)
    ai_opt_in: bool = False

    @model_validator(mode="after")
    def check_target(self):
        if self.kind != "demo" and (not self.authorized or not self.target.strip()):
            raise ValueError("Confirm authorization and enter a target.")
        return self


class TestCase(BaseModel):
    id: str = Field(default_factory=uid)
    title: str
    category: str
    url: str
    status: Literal["passed", "failed", "skipped"] = "passed"
    detail: str
    duration_ms: int = 0


class Finding(BaseModel):
    id: str = Field(default_factory=uid)
    title: str
    severity: Literal["critical", "high", "medium", "low"]
    category: str
    url: str
    evidence: str
    diagnosis: str = ""
    recommendation: str = ""
    screenshot: str | None = None


class Proposal(BaseModel):
    id: str = Field(default_factory=uid)
    title: str
    finding_id: str
    path: str = ""
    diff: str = ""
    replacement: str = ""
    base_sha: str = ""
    review: str = ""
    status: Literal[
        "pending",
        "approved",
        "verified",
        "failed",
        "rejected",
        "published",
        "unverified",
    ] = "pending"
    verification: str = ""
    pull_request: str = ""


class Activity(BaseModel):
    agent: str
    status: str
    message: str
    time: str = Field(default_factory=now)


class Scan(BaseModel):
    id: str = Field(default_factory=uid)
    kind: str
    target: str
    status: Literal["queued", "running", "completed", "failed"] = "queued"
    created_at: str = Field(default_factory=now)
    finished_at: str | None = None
    progress: int = 0
    max_pages: int = 3
    ai_mode: str = "rules"
    ai_warning: str = ""
    pages: list[str] = Field(default_factory=list)
    tests: list[TestCase] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    proposals: list[Proposal] = Field(default_factory=list)
    activity: list[Activity] = Field(default_factory=list)
    error: str = ""

    @property
    def quality_score(self):
        return (
            round(100 * sum(t.status == "passed" for t in self.tests) / len(self.tests))
            if self.tests
            else None
        )
