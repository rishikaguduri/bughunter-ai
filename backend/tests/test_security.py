import socket

import pytest
from app.security import DEMO_ORIGIN, safe_repo, safe_source, safe_url


def resolver(address):
    return lambda *a, **kw: [
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, 443))
    ]


def test_demo_scope():
    assert (
        safe_url(DEMO_ORIGIN + "/catalog#details", demo=True)
        == DEMO_ORIGIN + "/catalog"
    )
    with pytest.raises(ValueError):
        safe_url("https://example.com", demo=True)


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/passwd",
        "http://user:pass@example.com",
        "https://example.com:8443",
        "https://unknown.com",
        "http://example.com:443",
        "http://127.0.0.1",
    ],
)
def test_reject_unsafe_urls(url):
    with pytest.raises(ValueError):
        safe_url(url, hosts={"example.com"}, resolver=resolver("8.8.8.8"))


@pytest.mark.parametrize(
    "ip",
    [
        "127.0.0.1",
        "10.0.0.1",
        "169.254.169.254",
        "192.168.1.1",
        "0.0.0.0",
        "100.64.1.1",
    ],
)
def test_reject_nonpublic_dns(ip):
    with pytest.raises(ValueError):
        safe_url("https://example.com", hosts={"example.com"}, resolver=resolver(ip))


def test_approved_public_target():
    assert (
        safe_url(
            "https://example.com/path?q=1#x",
            hosts={"example.com"},
            resolver=resolver("8.8.8.8"),
        )
        == "https://example.com/path?q=1"
    )


def test_repository_scope():
    assert (
        safe_repo("https://github.com/owner/project.git", allowed={"owner/project"})
        == "owner/project"
    )
    with pytest.raises(ValueError):
        safe_repo("https://github.com/owner/other", allowed={"owner/project"})
    assert safe_source("src/main.py")
    assert not safe_source("../main.py")
    assert not safe_source(".github/workflows/x.py")
    assert not safe_source("src/secrets.py")
