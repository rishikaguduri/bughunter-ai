"""Bounded, read-only browser exploration. No form submissions or arbitrary script execution."""

import base64
import ipaddress
import socket
import time
from urllib.parse import urlsplit

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

from .config import settings
from .demo import HOME, fixture
from .models import Finding, TestCase
from .security import safe_url

CHECKS = [
    ("HTTP response", "Functional"),
    ("Page title", "Functional"),
    ("Internal links", "Functional"),
    ("Browser console", "Runtime"),
    ("Image alternative text", "Accessibility"),
    ("Form control labels", "Accessibility"),
    ("Mobile viewport", "Responsive"),
    ("Navigation latency", "Performance"),
]

DOM = """() => ({
    title: document.title,
    links: [...document.querySelectorAll('a[href]')].map(a=>a.href).slice(0,30),
    missingAlt: [...document.images].filter(i=>!i.hasAttribute('alt')).map(i=>i.getAttribute('src')).slice(0,8),
    unlabeled: [...document.querySelectorAll('input:not([type=hidden]):not([type=submit]):not([type=button]), textarea, select')].filter(e=>!e.labels?.length && !e.getAttribute('aria-label') && !e.getAttribute('aria-labelledby') && !e.getAttribute('title')).map(e=>e.getAttribute('placeholder')||e.name||e.tagName).slice(0,8),
    overflow: document.documentElement.scrollWidth > window.innerWidth + 2,
    width: document.documentElement.scrollWidth
})"""


def scan_browser(target, demo=False, max_pages=3, home=HOME):
    target = safe_url(target, demo=demo)
    origin = urlsplit(target).netloc
    findings, results, visited = [], [], []
    queue = [target]
    seen = set()
    cache = {}
    # Pin resolution for approved external traffic; browser egress must also be isolated by operator.
    flags = [
        "--disable-background-networking",
        "--disable-sync",
        "--disable-quic",
        "--disable-features=PreconnectToSearch,NetworkPrediction",
        "--no-proxy-server",
    ]
    if not demo:
        host = urlsplit(target).hostname
        ip = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)[0][4][0]
        if not ipaddress.ip_address(ip).is_global:
            raise ValueError("DNS resolution no longer points to a public IP.")
        if ":" in ip:
            ip = f"[{ip}]"
        flags += [f"--host-resolver-rules=MAP {host} {ip}, MAP * ~NOTFOUND"]
    else:
        flags += [
            "--host-resolver-rules=MAP * ~NOTFOUND",
            "--disable-gpu",
            "--renderer-process-limit=1",
        ]
    with sync_playwright() as p:
        opts = {"headless": True, "args": flags}
        if settings.chromium_path:
            opts["executable_path"] = settings.chromium_path
        browser = p.chromium.launch(**opts)
        try:
            context = browser.new_context(
                viewport={"width": 1280, "height": 800},
                service_workers="block",
                accept_downloads=False,
                java_script_enabled=True,
            )
            context.set_default_timeout(7000)

            def route_request(route):
                req = route.request
                try:
                    url = safe_url(req.url, demo=demo)
                    if urlsplit(url).netloc != origin or req.method not in {
                        "GET",
                        "HEAD",
                    }:
                        return route.abort()
                    if demo:
                        status, content_type, body = fixture(urlsplit(url).path, home)
                        return route.fulfill(
                            status=status, content_type=content_type, body=body
                        )
                    return route.continue_()
                except (ValueError, PlaywrightError):
                    try:
                        route.abort()
                    except PlaywrightError:
                        pass

            context.route("**/*", route_request)
            context.route_web_socket("**/*", lambda ws: ws.close())
            page = context.new_page()
            page.on("popup", lambda popup: popup.close())
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)[:240]))
            page.on(
                "console",
                lambda m: errors.append(m.text[:240]) if m.type == "error" else None,
            )

            def test(
                title,
                category,
                url,
                passed,
                detail,
                finding=None,
                screenshot=None,
                elapsed=0,
            ):
                results.append(
                    TestCase(
                        title=title,
                        category=category,
                        url=url,
                        status="passed" if passed else "failed",
                        detail=detail[:600],
                        duration_ms=elapsed,
                    )
                )
                if not passed and finding:
                    name, severity = finding
                    findings.append(
                        Finding(
                            title=name,
                            severity=severity,
                            category=category,
                            url=url,
                            evidence=detail[:600],
                            screenshot=screenshot,
                        )
                    )

            while queue and len(visited) < max_pages:
                url = queue.pop(0)
                if url in seen:
                    continue
                seen.add(url)
                visited.append(url)
                errors.clear()
                page.set_viewport_size({"width": 1280, "height": 800})
                start = time.monotonic()
                try:
                    response = page.goto(
                        url, wait_until="domcontentloaded", timeout=12000
                    )
                    status = response.status if response else 0
                    page.wait_for_timeout(250)
                except PlaywrightError as exc:
                    test(
                        "HTTP response",
                        "Functional",
                        url,
                        False,
                        f"Navigation failed: {str(exc)[:220]}",
                        ("Page did not load", "high"),
                    )
                    continue
                elapsed = round((time.monotonic() - start) * 1000)
                screenshot = None
                if status >= 200 and status < 400:
                    try:
                        screenshot = (
                            "data:image/jpeg;base64,"
                            + base64.b64encode(
                                page.screenshot(type="jpeg", quality=45, timeout=4000)
                            ).decode()
                        )
                    except PlaywrightError:
                        pass
                test(
                    "HTTP response",
                    "Functional",
                    url,
                    200 <= status < 400,
                    f"HTTP {status}",
                    ("Page did not load", "high"),
                    screenshot,
                )
                if not 200 <= status < 400:
                    continue
                try:
                    dom = page.evaluate(DOM)
                except PlaywrightError:
                    test(
                        "DOM inspection",
                        "Functional",
                        url,
                        False,
                        "DOM could not be inspected.",
                        ("DOM inspection failed", "medium"),
                        screenshot,
                    )
                    continue
                test(
                    "Page title",
                    "Functional",
                    url,
                    bool(dom["title"].strip()),
                    dom["title"] or "Document title is missing.",
                    ("Missing page title", "low"),
                    screenshot,
                )
                bad_links, link_count = [], 0
                for href in list(dict.fromkeys(dom["links"]))[:12]:
                    try:
                        href = safe_url(href, demo=demo)
                        if urlsplit(href).netloc != origin:
                            continue
                    except ValueError:
                        continue
                    link_count += 1
                    if href not in cache:
                        # Check via isolated, routed browser page; never issue form or non-GET requests.
                        check = context.new_page()
                        try:
                            res = check.goto(href, wait_until="commit", timeout=7000)
                            cache[href] = res.status if res else 0
                        except PlaywrightError:
                            cache[href] = 0
                        finally:
                            check.close()
                    if cache[href] >= 400 or cache[href] == 0:
                        bad_links.append(
                            f"{urlsplit(href).path} returned {cache[href] or 'navigation error'}"
                        )
                    elif href not in seen and href not in queue:
                        queue.append(href)
                test(
                    "Internal links",
                    "Functional",
                    url,
                    not bad_links,
                    "; ".join(bad_links)
                    or f"{link_count} internal links responded successfully.",
                    ("Broken internal link", "high"),
                    screenshot,
                )
                test(
                    "Browser console",
                    "Runtime",
                    url,
                    not errors,
                    "; ".join(errors[:3]) or "No browser errors captured.",
                    ("Browser console error", "medium"),
                    screenshot,
                )
                test(
                    "Image alternative text",
                    "Accessibility",
                    url,
                    not dom["missingAlt"],
                    f"Missing alt attributes: {', '.join(str(i) for i in dom['missingAlt'])}"
                    if dom["missingAlt"]
                    else "All inspected images have alt attributes.",
                    ("Missing image alternative text", "medium"),
                    screenshot,
                )
                test(
                    "Form control labels",
                    "Accessibility",
                    url,
                    not dom["unlabeled"],
                    f"Unlabelled controls: {', '.join(dom['unlabeled'])}"
                    if dom["unlabeled"]
                    else "Inspected form controls have accessible labels.",
                    ("Unlabelled form control", "medium"),
                    screenshot,
                )
                page.set_viewport_size({"width": 390, "height": 844})
                mobile = page.evaluate(DOM)
                mobile_shot = screenshot
                if mobile["overflow"]:
                    try:
                        mobile_shot = (
                            "data:image/jpeg;base64,"
                            + base64.b64encode(
                                page.screenshot(type="jpeg", quality=45, timeout=4000)
                            ).decode()
                        )
                    except PlaywrightError:
                        pass
                test(
                    "Mobile viewport",
                    "Responsive",
                    url,
                    not mobile["overflow"],
                    f"Document width {mobile['width']}px at 390px viewport.",
                    ("Mobile horizontal overflow", "medium"),
                    mobile_shot,
                )
                test(
                    "Navigation latency",
                    "Performance",
                    url,
                    elapsed < 3000,
                    f"DOMContentLoaded + observation: {elapsed} ms (3 s threshold; controlled browser measurement).",
                    ("Slow page navigation", "low"),
                    screenshot,
                    elapsed,
                )
            context.close()
        finally:
            browser.close()
    return visited, results, findings


# Run browser automation in a separate process, not a LangGraph/FastAPI worker
# thread. This also provides a hard deadline if the browser driver stalls.
_scan_browser_in_process = scan_browser


def scan_browser(target, demo=False, max_pages=3, home=HOME):
    import json
    import os
    import signal
    import subprocess
    import sys

    payload = json.dumps(
        {"target": target, "demo": demo, "max_pages": max_pages, "home": home}
    )
    proc = subprocess.Popen(
        [sys.executable, "-m", "app.browser"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=os.name == "posix",
    )
    try:
        output, _ = proc.communicate(payload, timeout=120 if demo else 300)
    except subprocess.TimeoutExpired:
        if os.name == "posix":
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        else:
            proc.kill()
        proc.communicate()
        raise TimeoutError("Browser worker exceeded its execution deadline.") from None
    if proc.returncode:
        raise RuntimeError("Browser worker failed; browser may be unavailable.")
    pages, tests, findings = json.loads(output)
    return (
        pages,
        [TestCase.model_validate(t) for t in tests],
        [Finding.model_validate(f) for f in findings],
    )


if __name__ == "__main__":
    import json
    import sys

    pages, tests, findings = _scan_browser_in_process(**json.load(sys.stdin))
    json.dump(
        [pages, [t.model_dump() for t in tests], [f.model_dump() for f in findings]],
        sys.stdout,
    )
