"""Apply the host's login to every mounted HTTP and WebSocket request."""

import base64
import binascii
import hmac
import inspect

from starlette.requests import HTTPConnection, Request
from starlette.responses import JSONResponse

REALM = 'Basic realm="Omokage"'


class HostAuth:
    """Let through what the host's own pages let through, and nothing else.

    Gradio guards its pages with a session cookie (``auth``) or with a dependency the host supplies
    (``auth_dependency``); a deployment driven only through its API uses HTTP Basic credentials from
    ``--api-auth``. WebSockets carry the same cookies and headers, so one check covers the page, the
    API, the files and the socket.
    """

    def __init__(self, app, parent, *, api_only: bool = False, api_auth: str | None = None):
        self.app = app
        self.parent = parent
        self.api_only = api_only
        self.api_auth_configured = bool(api_auth)
        self.credentials = [entry.split(":", 1) for entry in (api_auth or "").split(",") if ":" in entry]

    async def session(self, scope) -> bool:
        dependency = getattr(self.parent, "auth_dependency", None)
        if dependency is not None:
            # Gradio auth dependencies operate on HTTP cookies/headers, also for sockets.
            request = Request(dict(scope, type="http", method=scope.get("method", "GET")))
            user = dependency(request)
            if inspect.isawaitable(user):
                user = await user
            return user is not None
        if getattr(self.parent, "auth", None) is not None:
            connection = HTTPConnection(scope)
            cookie_id = getattr(self.parent, "cookie_id", None)
            suffix = f"-{cookie_id}" if cookie_id else ""
            tokens = getattr(self.parent, "tokens", {})
            return any(tokens.get(connection.cookies.get(name + suffix)) is not None for name in ("access-token", "access-token-unsecure"))
        return False

    def basic(self, connection: HTTPConnection) -> bool:
        scheme, _, encoded = connection.headers.get("authorization", "").partition(" ")
        if scheme.lower() != "basic":
            return False
        try:
            user, password = base64.b64decode(encoded, validate=True).decode("utf-8").split(":", 1)
        except (ValueError, UnicodeError, binascii.Error):
            return False
        return any(hmac.compare_digest(user.encode(), name.encode()) & hmac.compare_digest(password.encode(), secret.encode()) for name, secret in self.credentials)

    async def allowed(self, scope) -> bool:
        if await self.session(scope):
            return True
        # ``--api-auth`` is the credential scripts use, whether or not the interface also has a login.
        if self.api_auth_configured:
            return self.basic(HTTPConnection(scope))
        # Without either, the host guards nothing, so the tab is as open as the rest of WebUI.
        return getattr(self.parent, "auth", None) is None and getattr(self.parent, "auth_dependency", None) is None

    async def __call__(self, scope, receive, send):
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return
        if await self.allowed(scope):
            await self.app(scope, receive, send)
            return
        if scope["type"] == "websocket":
            await send({"type": "websocket.close", "code": 1008})
            return
        # A host with no interface cannot show a login page, so the browser is asked for the credential itself.
        headers = {"WWW-Authenticate": REALM} if self.api_only and self.api_auth_configured else None
        await JSONResponse({"detail": "WebUI login required"}, status_code=401, headers=headers)(scope, receive, send)
