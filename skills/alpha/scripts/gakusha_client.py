"""Talk to Gakusha over HTTP without letting the token travel anywhere else."""

from __future__ import annotations

import http.client
import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from urllib.parse import quote, urlsplit

# A first publication computes the vector of every document, so it may take minutes.
GET_SECONDS = 30
PUT_SECONDS = 600
LOCAL_HOSTS = ("127.0.0.1", "localhost")
LIMIT = 10 * 1024 * 1024  # The largest body Gakusha reads.


class Unreachable(Exception):
    """The request got no complete answer."""


class TooLarge(Exception):
    """The publication is larger than Gakusha reads; `size` is in bytes."""

    def __init__(self, size: int):
        super().__init__(size)
        self.size = size


@dataclass(frozen=True)
class Answer:
    status: int
    data: dict | None  # None when the answer holds no JSON object.


def _printable(text: str) -> bool:
    return all("!" <= character <= "~" for character in text)


def check_token(token: str) -> str:
    """Return the token without surrounding space. The error never quotes it."""
    token = token.strip()
    if not token:
        raise ValueError("Set GAKUSHA_PUBLISH_TOKEN to a token that can publish.")
    # http.client quotes a header it cannot send in its exception, so it must never see one.
    if not _printable(token):
        raise ValueError("GAKUSHA_PUBLISH_TOKEN has spaces or characters that a token cannot "
                         "have. Copy it again.")
    return token


def check_url(url: str) -> str:
    """Return the address without its final slash. The error never quotes it: it may hold a key."""
    try:
        parts = urlsplit(url)
        parts.port  # Raises when it is not a number.
    except ValueError:
        raise ValueError("GAKUSHA_URL is not a valid address.") from None
    if (not _printable(url) or any(c in url for c in "\\?#") or "@" in parts.netloc
            or parts.scheme not in ("http", "https") or not parts.hostname):
        raise ValueError("GAKUSHA_URL must be an address like https://host or "
                         "https://host:port/path, without user, `?` or `#`.")
    # A trailing dot is a legal way to write a host; an empty or too long part is not.
    if not all(0 < len(label) <= 63 for label in parts.hostname.removesuffix(".").split(".")):
        raise ValueError("GAKUSHA_URL has a host name that cannot exist.")
    if parts.scheme == "http" and parts.hostname not in LOCAL_HOSTS:
        raise ValueError("GAKUSHA_URL must use https. Plain http is only accepted for 127.0.0.1 "
                         "and localhost, because the token would travel readable.")
    return url.rstrip("/")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None  # The redirect then arrives as an answer, and the token stays here.


def opener(url: str) -> urllib.request.OpenerDirector:
    handlers: list = [_NoRedirect]
    # A proxy from the environment would receive a request meant for this machine, token included.
    if urlsplit(url).hostname in LOCAL_HOSTS:
        handlers.append(urllib.request.ProxyHandler({}))
    return urllib.request.build_opener(*handlers)


def _object(raw: bytes) -> dict | None:
    try:
        data = json.loads(raw)
    except (ValueError, RecursionError):
        return None
    return data if isinstance(data, dict) else None


class Client:
    def __init__(self, url: str, token: str):
        self.url, self._token = url, token

    def state(self, project: str) -> Answer:
        return self._send("GET", project, None, GET_SECONDS)

    def publish(self, project: str, body: dict) -> Answer:
        encoded = json.dumps(body, ensure_ascii=False).encode("utf-8")
        # Gakusha stops reading a larger body, which looks like a lost connection.
        if len(encoded) > LIMIT:
            raise TooLarge(len(encoded))
        return self._send("PUT", project, encoded, PUT_SECONDS)

    def _send(self, method: str, project: str, body: bytes | None, seconds: float) -> Answer:
        address = f"{self.url}/projects/{quote(project, safe='')}/context"
        request = urllib.request.Request(address, data=body, method=method)
        request.add_unredirected_header("Authorization", f"Bearer {self._token}")
        if body is not None:
            request.add_header("Content-Type", "application/json")
        try:
            try:
                with opener(self.url).open(request, timeout=seconds) as response:
                    return Answer(response.status, _object(response.read()))
            except urllib.error.HTTPError as refused:
                with refused:
                    return Answer(refused.code, _object(refused.read()))
        except (OSError, http.client.HTTPException) as error:
            raise Unreachable(str(getattr(error, "reason", error))) from None
