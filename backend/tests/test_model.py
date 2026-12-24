from app.demo import HOME, REPAIRS
from app.models import Scan
from app.models import TestCase as Case
from app.workflow import DIAGNOSES


def test_quality_score():
    s = Scan(kind="demo", target="demo")
    assert s.quality_score is None
    s.tests = [
        Case(title="good", category="Functional", url="/", detail="ok"),
        Case(
            title="bad", category="Functional", url="/", detail="error", status="failed"
        ),
    ]
    assert s.quality_score == 50


def test_repair_targets_unique():
    for name, (old, new) in REPAIRS.items():
        assert HOME.count(old) == 1
        assert old != new
        assert name in DIAGNOSES
