"""Local capability identities. The host operator controls roles at launch."""
import asyncio
import os
import secrets
import time
from collections import deque
from contextvars import ContextVar
from pathlib import Path

from itsdangerous import BadSignature, URLSafeTimedSerializer
from starlette.requests import Request
from starlette.responses import JSONResponse

PROFILE = os.getenv("AEGIS_PROFILE", "development")
ROLE = os.getenv("AEGIS_ROLE", "EVALUATOR")
if PROFILE not in {"development", "evaluation"} or ROLE not in {"USER", "EVALUATOR"}:
    raise RuntimeError("Invalid local simulator profile")
STATE_DIR = Path(os.getenv("XDG_STATE_HOME", Path.home()/".local/state")) / "aegis" / PROFILE
STATE_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
key_path = STATE_DIR / "browser.key"
try:
    fd = os.open(key_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
except FileExistsError:
    pass
else:
    with os.fdopen(fd, "wb") as out:
        out.write(secrets.token_bytes(32))
key = key_path.read_bytes()
if len(key) != 32:
    raise RuntimeError("Invalid browser signing key")
signer = URLSafeTimedSerializer(key, salt="aegis-browser-" + PROFILE + ROLE)
COOKIE = "aegis_" + PROFILE
principal = ContextVar("principal")
ORIGINS = {f"http://{host}:{port}" for host in ("127.0.0.1","localhost") for port in ((8001,) if PROFILE == "evaluation" else (5173,8000))}


def identity(value):
    try:
        return signer.loads(value or "", max_age=30 * 86400)
    except BadSignature:
        return None


class RequestBoundary:
    def __init__(self, app):
        self.app = app
        self.arrivals = deque()

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        request = Request(scope)
        async def reject(status, detail):
            await JSONResponse({"detail":detail}, status_code=status)(scope, receive, send)
        if request.headers.get("origin") not in ORIGINS | {None} or request.headers.get("sec-fetch-site") == "cross-site":
            return await reject(403, "Local console origin required")
        now = time.monotonic()
        while self.arrivals and self.arrivals[0] <= now - 60:
            self.arrivals.popleft()
        if len(self.arrivals) >= 600:
            return await reject(429, "Local request limit reached")
        self.arrivals.append(now)
        data = bytearray()
        try:
            async with asyncio.timeout(5):
                while True:
                    chunk = await receive()
                    if chunk["type"] == "http.disconnect":
                        return
                    if len(chunk.get("body", b"")) + len(data) > 16384:
                        return await reject(413, "Request too large")
                    data.extend(chunk.get("body", b""))
                    if not chunk.get("more_body"):
                        break
        except TimeoutError:
            return await reject(408, "Request timed out")
        if data and not scope["path"].endswith(
            (
                "/messages",
                "/consent",
                "/semantic-consent",
                "/rsi/join",
                "/rsi/deferral",
                "/rsi/takeover",
                "/analyze",
            )
        ):
            return await reject(422, "Unexpected request body")
        async def bounded_receive():
            nonlocal data
            if data is None:
                return await receive()
            body, data = bytes(data), None
            return {"type":"http.request", "body":body, "more_body":False}
        actor = identity(request.cookies.get(COOKIE))
        issue = actor is None
        actor = actor or secrets.token_hex(24)
        token = principal.set(actor)
        async def respond(event):
            if event["type"] == "http.response.start":
                headers = event.setdefault("headers", [])
                headers.extend([(b"cache-control",b"no-store"),(b"x-content-type-options",b"nosniff")])
                if issue and scope["path"].startswith("/api/"):
                    cookie = f"{COOKIE}={signer.dumps(actor)}; Path=/api; HttpOnly; SameSite=Strict; Max-Age=2592000"
                    headers.append((b"set-cookie",cookie.encode()))
            await send(event)
        try:
            await self.app(scope, bounded_receive, respond)
        finally:
            principal.reset(token)
