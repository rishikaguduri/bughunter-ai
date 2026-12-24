"""GitHub repository inspection and explicitly approved writes. No cloning or running untrusted code."""

import ast
import base64
import difflib
import re
from urllib.parse import quote

import httpx

from .config import settings
from .models import Finding, Proposal, TestCase
from .security import safe_repo, safe_source


class GitHub:
    def __init__(self, repo):
        self.repo = safe_repo(repo)
        self.root = f"https://api.github.com/repos/{self.repo}"
        self.headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if settings.github_token:
            self.headers["Authorization"] = f"Bearer {settings.github_token}"

    def call(self, method, path="", **kwargs):
        with httpx.Client(
            headers=self.headers, timeout=18, follow_redirects=False
        ) as client:
            res = client.request(method, self.root + path, **kwargs)
            res.raise_for_status()
            return res.json()

    def files(self):
        repo = self.call("GET")
        branch = repo["default_branch"]
        tree = self.call("GET", f"/git/trees/{quote(branch, safe='')}?recursive=1")
        selected = sorted(
            (
                f
                for f in tree.get("tree", [])
                if f.get("type") == "blob"
                and safe_source(f["path"])
                and 0 < f.get("size", 0) <= 30000
            ),
            key=lambda f: f["path"],
        )[:15]
        return branch, selected

    def content(self, path, ref):
        if not safe_source(path):
            raise ValueError("Source path is outside the permitted set.")
        file = self.call(
            "GET", f"/contents/{quote(path, safe='/')}", params={"ref": ref}
        )
        if file.get("encoding") != "base64" or file.get("size", 0) > 30000:
            raise ValueError("Unsupported source file.")
        return base64.b64decode(file["content"]).decode("utf-8"), file["sha"]

    def issue(self, finding):
        if not settings.github_token:
            raise ValueError("GitHub token is not configured.")
        return self.call(
            "POST",
            "/issues",
            json={
                "title": f"[BugHunter] {finding.title}",
                "body": f"**Severity:** {finding.severity}\n\n**Evidence:** {finding.evidence}\n\n**Diagnosis:** {finding.diagnosis}\n\n**Recommendation:** {finding.recommendation}",
            },
        )["html_url"]

    def pull_request(self, proposal, run_id):
        if (
            not settings.github_token
            or not safe_source(proposal.path)
            or not proposal.replacement
        ):
            raise ValueError("No approved publishable source proposal.")
        repo = self.call("GET")
        main = repo["default_branch"]
        _, sha = self.content(proposal.path, main)
        if sha != proposal.base_sha:
            raise ValueError("The source changed since review. Run another scan.")
        head = self.call("GET", f"/git/ref/heads/{quote(main, safe='')}")["object"][
            "sha"
        ]
        # Re-check the exact base commit rather than a moving branch.
        _, exact_sha = self.content(proposal.path, head)
        if exact_sha != proposal.base_sha:
            raise ValueError("Base commit changed during publish.")
        branch = f"bughunter/{run_id[:8]}-{proposal.id[:8]}"
        self.call(
            "POST", "/git/refs", json={"ref": f"refs/heads/{branch}", "sha": head}
        )
        self.call(
            "PUT",
            f"/contents/{quote(proposal.path, safe='/')}",
            json={
                "message": "Apply reviewed BugHunter repair proposal",
                "content": base64.b64encode(proposal.replacement.encode()).decode(),
                "sha": proposal.base_sha,
                "branch": branch,
            },
        )
        return self.call(
            "POST",
            "/pulls",
            json={
                "title": proposal.title,
                "head": branch,
                "base": main,
                "body": "Reviewed repair proposal. Static verification only; run your project tests before merging.",
                "draft": True,
            },
        )["html_url"]


def inspect_repo(repo):
    api = GitHub(repo)
    branch, files = api.files()
    tests, findings, proposals, pages = [], [], [], []
    for item in files:
        path = item["path"]
        if not path.endswith(".py"):
            continue
        try:
            source, sha = api.content(path, branch)
        except (ValueError, UnicodeError, httpx.HTTPError):
            tests.append(
                TestCase(
                    title="Source retrieval",
                    category="Static",
                    url=path,
                    status="skipped",
                    detail="Source could not be read.",
                )
            )
            continue
        pages.append(path)
        try:
            tree = ast.parse(source, filename=path)
        except SyntaxError as e:
            detail = f"Syntax error at line {e.lineno}: {e.msg}"
            tests.append(
                TestCase(
                    title="Python syntax",
                    category="Static",
                    url=path,
                    status="failed",
                    detail=detail,
                )
            )
            findings.append(
                Finding(
                    title="Python syntax error",
                    severity="high",
                    category="Static",
                    url=path,
                    evidence=detail,
                )
            )
            continue
        tests.append(
            TestCase(
                title="Python syntax",
                category="Static",
                url=path,
                detail="AST parsed successfully.",
            )
        )
        # Detect the literal placeholder 'except: pass' and propose a narrowly scoped, syntax checked re-raise.
        silent = [
            n
            for n in ast.walk(tree)
            if isinstance(n, ast.ExceptHandler)
            and n.type is None
            and len(n.body) == 1
            and isinstance(n.body[0], ast.Pass)
        ]
        tests.append(
            TestCase(
                title="Silent exception handling",
                category="Reliability",
                url=path,
                status="failed" if silent else "passed",
                detail=f"{len(silent)} bare except/pass handlers.",
            )
        )
        if silent:
            f = Finding(
                title="Silently swallowed exception",
                severity="medium",
                category="Reliability",
                url=path,
                evidence=f"Bare except/pass at line {silent[0].lineno}.",
            )
            findings.append(f)
            lines = source.splitlines(keepends=True)
            node = silent[0].body[0]
            index = node.lineno - 1
            if re.fullmatch(r"[ \t]*pass[ \t]*(?:\n|\r\n)?", lines[index]):
                lines[index] = lines[index].replace("pass", "raise", 1)
                replacement = "".join(lines)
                try:
                    ast.parse(replacement)
                    diff = "".join(
                        difflib.unified_diff(
                            source.splitlines(True),
                            replacement.splitlines(True),
                            f"a/{path}",
                            f"b/{path}",
                        )
                    )
                    proposals.append(
                        Proposal(
                            title="Re-raise silently swallowed exception",
                            finding_id=f.id,
                            path=path,
                            diff=diff,
                            replacement=replacement,
                            base_sha=sha,
                            review="Syntax valid. Behavioral change requires owner review and project-specific tests.",
                        )
                    )
                except SyntaxError:
                    pass
    if not pages and not tests:
        tests.append(
            TestCase(
                title="Supported source discovery",
                category="Static",
                url=repo,
                status="skipped",
                detail="No eligible Python files were found in the bounded source selection.",
            )
        )
    return pages, tests, findings, proposals
