"""Run after building frontend and starting FastAPI on port 8000."""

import os

from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(
        executable_path=os.environ.get("CHROMIUM_PATH") or None,
        headless=True,
        args=["--no-sandbox"],
    )
    page = browser.new_page(
        viewport={"width": 1440, "height": 1050}, accept_downloads=True
    )
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:8000")
    page.get_by_role("heading", name="Test with confidence.").wait_for()
    page.get_by_text("Engine online").wait_for()

    page.get_by_role("button", name="Run a live demo").click()
    page.get_by_role("heading", name="Test runs", exact=True).wait_for()
    page.locator(".run-top .status-completed").wait_for(timeout=60000)
    page.get_by_role("button", name="Broken internal link", exact=True).click()
    page.get_by_role("heading", name="Captured screenshot").wait_for()
    page.get_by_role("button", name="Close details").click()
    page.get_by_role("textbox", name="Search findings").fill("console")
    assert page.get_by_role(
        "button", name="Browser console error", exact=True
    ).is_visible()
    assert not page.get_by_role(
        "button", name="Broken internal link", exact=True
    ).is_visible()
    page.get_by_role("textbox", name="Search findings").fill("")
    page.get_by_role("tab", name="Repair proposals").click()
    page.get_by_role("button", name="Approve & retest").first.click()
    page.locator(".proposal .status-verified").first.wait_for(timeout=60000)
    with page.expect_download() as d:
        page.get_by_role("button", name="Export report").click()
    assert d.value.suggested_filename.endswith(".md")

    page.get_by_role("button", name="Overview", exact=True).click()
    page.evaluate("window.scrollTo(0,0)")
    page.wait_for_timeout(350)
    if os.environ.get("PREVIEW_PATH"):
        page.screenshot(path=os.environ["PREVIEW_PATH"], full_page=True)
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.evaluate("window.scrollTo(0,0)")
    page.wait_for_timeout(350)
    assert (
        page.locator(".sidebar").evaluate("(el)=>getComputedStyle(el).visibility")
        == "hidden"
    )
    page.get_by_role("button", name="Open navigation").click()
    assert (
        page.locator(".sidebar")
        .get_by_role("button", name="Agent activity", exact=True)
        .is_visible()
    )
    page.locator(".sidebar").get_by_role(
        "button", name="Agent activity", exact=True
    ).click()
    page.get_by_role("heading", name="Agent activity", exact=True).wait_for()
    assert (
        page.locator(".sidebar").evaluate("(el)=>getComputedStyle(el).visibility")
        == "hidden"
    )
    assert not errors, errors
    print(
        "UI E2E PASS: scan, findings/search, screenshot, approval/retest, markdown download, mobile width, no page errors"
    )
    browser.close()
