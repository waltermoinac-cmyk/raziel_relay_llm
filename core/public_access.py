"""Anonymous public mode: request budgets per client address and for the whole server.

Public mode lets anyone use the web UI without an API key. Each anonymous
request is charged against three rolling budgets so that a single visitor, or
a crowd, cannot exhaust the free quotas of the upstream LLM providers:

- per client address and minute
- per client address and day (24 hours)
- for the whole server and day (24 hours)

State is in memory and per process; it resets on restart.
"""
from collections import deque
from math import ceil
from threading import BoundedSemaphore, Lock
from time import monotonic

from fastapi import HTTPException

MINUTE = 60
DAY = 24 * 60 * 60


def env_flag(value):
    """Interpret an environment setting such as "true", "1", "yes" or "on"."""
    return (value or "").strip().lower() in {"1", "true", "yes", "on"}


def positive_int(value, default, name):
    """Parse a positive integer setting, rejecting zero and negatives."""
    if value is None or not str(value).strip():
        return default
    number = int(str(value).strip())
    if number < 1:
        raise ValueError(f"{name} must be a positive integer")
    return number


def non_negative_int(value, default, name):
    """Parse an integer setting that may be zero."""
    if value is None or not str(value).strip():
        return default
    number = int(str(value).strip())
    if number < 0:
        raise ValueError(f"{name} must be zero or a positive integer")
    return number


def client_address(peer_host, forwarded_for, trusted_hops):
    """Return the client address, trusting only the last ``trusted_hops`` proxies.

    Every proxy appends the address it received the connection from to
    ``X-Forwarded-For``, so the entry ``trusted_hops`` positions from the end
    was written by the outermost trusted proxy. Entries further left can be
    forged by the client and are ignored. With ``trusted_hops`` set to 0 the
    header is ignored and the socket peer address is used.
    """
    if trusted_hops > 0 and forwarded_for:
        hops = [part.strip() for part in forwarded_for.split(",") if part.strip()]
        if len(hops) >= trusted_hops:
            return hops[-trusted_hops]
    return peer_host or "unknown"


def _retry_after(oldest, window, now):
    return max(1, ceil(oldest + window - now))


class PublicLimiter:
    """Rolling per-client and global budgets for anonymous requests."""

    def __init__(self, per_minute=5, per_day=50, global_per_day=100,
                 max_clients=10000, clock=monotonic):
        for name, value in (("per_minute", per_minute), ("per_day", per_day),
                            ("global_per_day", global_per_day), ("max_clients", max_clients)):
            if value < 1:
                raise ValueError(f"{name} must be positive")
        self._per_minute = per_minute
        self._per_day = per_day
        self._global_per_day = global_per_day
        self._max_clients = max_clients
        self._clock = clock
        self._lock = Lock()
        self._clients = {}
        self._global = deque()

    @staticmethod
    def _expire(requests, now, window):
        while requests and requests[0] <= now - window:
            requests.popleft()

    def _prune_idle_clients(self, now):
        for address in [a for a, r in self._clients.items() if not r or r[-1] <= now - DAY]:
            del self._clients[address]

    def charge(self, address):
        """Record one request for ``address`` or raise 429 with ``Retry-After``."""
        with self._lock:
            now = self._clock()
            self._expire(self._global, now, DAY)
            if len(self._global) >= self._global_per_day:
                raise HTTPException(
                    429, "The daily limit of this public server has been reached. Try again later.",
                    headers={"Retry-After": str(_retry_after(self._global[0], DAY, now))},
                )

            requests = self._clients.get(address)
            if requests is None:
                if len(self._clients) >= self._max_clients:
                    self._prune_idle_clients(now)
                if len(self._clients) >= self._max_clients:
                    raise HTTPException(
                        429, "The server is busy. Try again later.", headers={"Retry-After": "60"}
                    )
                requests = self._clients[address] = deque()

            self._expire(requests, now, DAY)
            if len(requests) >= self._per_day:
                raise HTTPException(
                    429, "Daily limit reached for your connection. Try again later.",
                    headers={"Retry-After": str(_retry_after(requests[0], DAY, now))},
                )
            recent = [t for t in requests if t > now - MINUTE]
            if len(recent) >= self._per_minute:
                raise HTTPException(
                    429, "Rate limit exceeded",
                    headers={"Retry-After": str(_retry_after(recent[0], MINUTE, now))},
                )
            requests.append(now)
            self._global.append(now)


class ConcurrencyGate:
    """Cap simultaneous pipeline runs; extra requests get 503 instead of queueing."""

    def __init__(self, limit):
        if limit < 1:
            raise ValueError("limit must be positive")
        self._semaphore = BoundedSemaphore(limit)

    def __enter__(self):
        if not self._semaphore.acquire(blocking=False):
            raise HTTPException(
                503, "The server is busy answering other questions. Try again shortly.",
                headers={"Retry-After": "10"},
            )
        return self

    def __exit__(self, *exc):
        self._semaphore.release()
        return False
