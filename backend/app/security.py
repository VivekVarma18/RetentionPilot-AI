"""
Runtime security utilities for RetentionPilot AI (Phase 9B — AUD-09):
- Thread-safe sliding-window IP rate limiter for POST /api/auth/login
- Trusted-proxy-aware client IP extraction
- HTTP security headers & Content-Security-Policy (CSP) builder
"""
from __future__ import annotations

import ipaddress
import os
import threading
import time
from collections import defaultdict, deque
from typing import Deque, Dict, Tuple

from fastapi import Request

from app.config import get_auth_login_rate_limit


def _is_loopback_ip(ip_str: str) -> bool:
    if ip_str in ("localhost", "127.0.0.1", "::1"):
        return True
    try:
        return ipaddress.ip_address(ip_str).is_loopback
    except ValueError:
        return False


def _is_trusted_proxy(peer_ip: str, forwarded_allow_raw: str) -> bool:
    """Checks whether peer socket matches loopback or explicitly configured FORWARDED_ALLOW_IPS."""
    if _is_loopback_ip(peer_ip):
        return True
    if not forwarded_allow_raw:
        # Local Starlette TestClient uses peer_ip='testclient' when FORWARDED_ALLOW_IPS is unset
        return peer_ip == "testclient"
    tokens = [t.strip() for t in forwarded_allow_raw.split(",") if t.strip()]
    if "*" in tokens:
        return True
    try:
        peer_addr = ipaddress.ip_address(peer_ip)
    except ValueError:
        return peer_ip in tokens
    for tok in tokens:
        try:
            if "/" in tok:
                if peer_addr in ipaddress.ip_network(tok, strict=False):
                    return True
            elif peer_addr == ipaddress.ip_address(tok):
                return True
        except ValueError:
            continue
    return False


def _extract_untrusted_xff_client(xff_raw: str, forwarded_allow_raw: str) -> str:
    """Walks X-Forwarded-For right-to-left to return the first non-proxy client hop."""
    hops = [h.strip() for h in xff_raw.split(",") if h.strip()]
    if not hops:
        return ""
    if not forwarded_allow_raw or "*" in [t.strip() for t in forwarded_allow_raw.split(",")]:
        return hops[0]
    for hop in reversed(hops):
        if not _is_trusted_proxy(hop, forwarded_allow_raw):
            return hop
    return hops[0]


def extract_client_ip(request: Request) -> str:
    """
    Extracts client IP cleanly without blindly trusting arbitrary X-Forwarded-For headers.
    Forwarded headers are honored ONLY when:
    - immediate peer socket is local loopback, OR
    - TRUST_PROXY_HEADERS=true AND peer matches FORWARDED_ALLOW_IPS (or TestClient in local tests).
    """
    peer_ip = request.client.host if request.client and request.client.host else "unknown"
    trust_proxy = os.environ.get("TRUST_PROXY_HEADERS", "false").strip().lower() in ("1", "true", "yes")
    forwarded_allow_raw = os.environ.get("FORWARDED_ALLOW_IPS", "").strip()

    if _is_loopback_ip(peer_ip) or (trust_proxy and _is_trusted_proxy(peer_ip, forwarded_allow_raw)):
        xff = request.headers.get("x-forwarded-for", "").strip()
        if xff:
            client_hop = _extract_untrusted_xff_client(xff, forwarded_allow_raw)
            if client_hop:
                return client_hop
        x_real = request.headers.get("x-real-ip", "").strip()
        if x_real:
            return x_real

    return peer_ip


class SlidingWindowRateLimiter:
    """Thread-safe in-memory per-IP sliding window rate limiter."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)

    def check_and_record(self, key: str, now: float | None = None) -> Tuple[bool, int, int]:
        """
        Checks whether client key is within allowed rate limit and records the attempt.
        Returns (allowed, retry_after_seconds, remaining_attempts).
        """
        max_attempts, window_seconds = get_auth_login_rate_limit()
        ts = time.monotonic() if now is None else now
        cutoff = ts - float(window_seconds)

        with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= max_attempts:
                oldest = bucket[0]
                retry_after = max(1, int(oldest + window_seconds - ts) + 1)
                return False, retry_after, 0

            bucket.append(ts)
            remaining = max(0, max_attempts - len(bucket))
            return True, 0, remaining

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


_login_rate_limiter = SlidingWindowRateLimiter()


def get_login_rate_limiter() -> SlidingWindowRateLimiter:
    return _login_rate_limiter


def build_security_headers(request_path: str, is_prod: bool) -> Dict[str, str]:
    """Builds defensive HTTP security headers for API responses."""
    is_dev_docs = (not is_prod) and request_path in ("/docs", "/docs/oauth2-redirect", "/redoc")
    csp = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
        "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
        "img-src 'self' data: https://fastapi.tiangolo.com; "
        "frame-ancestors 'none'; base-uri 'self'"
        if is_dev_docs
        else "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    )

    headers: Dict[str, str] = {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "strict-origin-when-cross-origin",
        "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
        "X-XSS-Protection": "0",
        "Content-Security-Policy": csp,
    }
    if request_path.startswith("/api/auth"):
        headers["Cache-Control"] = "no-store"
        headers["Pragma"] = "no-cache"
    if is_prod:
        headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return headers
