from app.browser import scan_browser
from app.demo import HOME, REPAIRS
from app.security import DEMO_ORIGIN


def test_real_browser_fixture_and_repair():
    pages, tests, findings = scan_browser(DEMO_ORIGIN + "/", demo=True, max_pages=3)
    assert len(pages) == 2
    assert len(tests) == 16
    assert {f.title for f in findings} == set(REPAIRS)
    assert all(
        f.screenshot and f.screenshot.startswith("data:image/jpeg;base64,")
        for f in findings
    )
    patched = HOME
    for before, after in REPAIRS.values():
        patched = patched.replace(before, after, 1)
    _, tests_after, findings_after = scan_browser(
        DEMO_ORIGIN + "/", demo=True, max_pages=3, home=patched
    )
    assert len(findings_after) == 0
    assert all(t.status == "passed" for t in tests_after)
