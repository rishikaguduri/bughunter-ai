import ipaddress
import re
import socket
from urllib.parse import urlsplit, urlunsplit

from .config import settings

DEMO_ORIGIN = "https://demo.bughunter.test"


def safe_url(value: str, demo=False, hosts=None, resolver=socket.getaddrinfo):
    p = urlsplit(value.strip())
    if p.scheme not in {"http", "https"} or not p.hostname or p.username or p.password:
        raise ValueError("Use an http(s) URL without credentials.")
    try:
        port = p.port
    except ValueError:
        raise ValueError("Invalid port.")
    host = p.hostname.lower().rstrip(".")
    if demo:
        if (
            p.scheme != "https"
            or host != "demo.bughunter.test"
            or port not in (None, 443)
        ):
            raise ValueError("Demo requests must stay inside the fixture.")
    else:
        if port not in (None, 80, 443) or (
            port and port != (443 if p.scheme == "https" else 80)
        ):
            raise ValueError("Only default HTTP(S) ports are allowed.")
        if host not in (settings.hosts if hosts is None else hosts):
            raise ValueError("Target hostname is not approved by the operator.")
        try:
            ips = {
                ipaddress.ip_address(item[4][0])
                for item in resolver(
                    host,
                    port or (443 if p.scheme == "https" else 80),
                    type=socket.SOCK_STREAM,
                )
            }
        except (OSError, ValueError):
            raise ValueError("Unable to resolve approved hostname.")
        if not ips or any(not ip.is_global for ip in ips):
            raise ValueError("Private, reserved and local addresses are blocked.")
    return urlunsplit((p.scheme, host, p.path or "/", p.query, ""))


def safe_repo(value: str, allowed=None):
    value = value.strip()
    if value.startswith("https://github.com/"):
        value = value.removeprefix("https://github.com/").rstrip("/")
    value = value.removesuffix(".git")
    if not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}", value
    ) or value.split("/")[1] in {".", ".."}:
        raise ValueError("Use owner/repository or a GitHub repository URL.")
    if value.lower() not in (settings.repositories if allowed is None else allowed):
        raise ValueError("Repository is not approved by the operator.")
    return value


def safe_source(path: str):
    parts = path.lower().split("/")
    return (
        not path.startswith("/")
        and ".." not in parts
        and all(not p.startswith(".") for p in parts)
        and not any(
            x in path.lower()
            for x in (
                "secret",
                "credential",
                "password",
                "token",
                "private",
                "config",
                "lock",
                "node_modules",
            )
        )
        and path.lower().endswith(
            (".py", ".js", ".jsx", ".ts", ".tsx", ".html", ".css")
        )
    )
