import time

from app.main import app
from fastapi.testclient import TestClient


def wait(client, run_id, condition, seconds=150):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        r = client.get(f"/api/runs/{run_id}")
        assert r.status_code == 200
        obj = r.json()
        if condition(obj):
            return obj
        time.sleep(0.3)
    raise AssertionError(
        f"Timed out waiting for run state: {obj['status']} at {obj['progress']}%"
    )


def test_api_blocks_unapproved_targets():
    with TestClient(app) as c:
        assert c.get("/api/health").json()["status"] == "ok"
        assert (
            c.post(
                "/api/runs",
                json={
                    "kind": "website",
                    "target": "https://example.com",
                    "authorized": True,
                },
            ).status_code
            == 403
        )
        assert (
            c.post(
                "/api/runs", json={"kind": "website", "target": "https://example.com"}
            ).status_code
            == 422
        )
        assert (
            c.post(
                "/api/runs",
                json={"kind": "repository", "target": "owner/repo", "authorized": True},
            ).status_code
            == 403
        )
        assert c.get("/api/runs/missing").status_code == 404


def test_demo_api_end_to_end():
    with TestClient(app) as c:
        r = c.post("/api/runs", json={"kind": "demo", "max_pages": 3})
        assert r.status_code == 202
        run_id = r.json()["id"]
        run = wait(c, run_id, lambda d: d["status"] in {"completed", "failed"})
        assert run["status"] == "completed", run["error"]
        assert len(run["findings"]) == 5
        assert len(run["tests"]) == 16
        assert run["quality_score"] == 69
        assert len({a["agent"] for a in run["activity"]}) == 9
        p = run["proposals"][0]
        assert "replacement" not in p
        assert p["status"] == "pending"
        assert (
            c.post(
                f"/api/runs/{run_id}/proposals/{p['id']}/decision",
                json={"approve": True},
            ).status_code
            == 200
        )
        verified = wait(
            c, run_id, lambda d: d["proposals"][0]["status"] in {"verified", "failed"}
        )
        assert verified["proposals"][0]["status"] == "verified", verified["proposals"][
            0
        ]
        assert (
            c.post(
                f"/api/runs/{run_id}/proposals/{p['id']}/decision",
                json={"approve": True},
            ).status_code
            == 409
        )
        report = c.get(f"/api/runs/{run_id}/report")
        assert report.status_code == 200
        assert "BugHunter AI Quality Report" in report.text
        assert "verified" in report.text
