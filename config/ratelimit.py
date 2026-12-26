"""Counts attempts in Django's default cache: in each web process's own memory, so with
two workers the real limit can be up to twice as high."""

from django.conf import settings
from django.core.cache import cache
from django.http import HttpRequest
from django.utils.crypto import salted_hmac


def visitor_ip(request: HttpRequest) -> str:
    # Behind nginx every request comes from the proxy. It writes the real address last;
    # what stands before it can be made up by the visitor.
    forwarded = request.headers.get("X-Forwarded-For", "").split(",")[-1].strip()
    if settings.SECURE_PROXY_SSL_HEADER and forwarded:
        return forwarded
    return str(request.META.get("REMOTE_ADDR", ""))


def _key(action: str, who: str) -> str:
    return f"ratelimit:{salted_hmac(action, who, algorithm='sha256').hexdigest()}"


def is_blocked(action: str, who: str, *, limit: int) -> bool:
    count: int = cache.get(_key(action, who), 0)
    return count >= limit


def count_attempt(action: str, who: str, *, seconds: int) -> None:
    key = _key(action, who)
    cache.add(key, 0, seconds)
    try:
        cache.incr(key)
    except ValueError:  # it expired between the two calls
        cache.set(key, 1, seconds)


def forget(action: str, who: str) -> None:
    cache.delete(_key(action, who))
