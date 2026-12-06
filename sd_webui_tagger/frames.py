"""Let the WebUI page frame Omokage even when a reverse proxy forbids framing."""


class AllowFrames:
    """Browsers ignore ``X-Frame-Options`` when a response carries a CSP ``frame-ancestors`` directive.

    A separate CSP header only adds restrictions, so any policy the proxy or Omokage sends still applies.
    """

    header = (b"content-security-policy", b"frame-ancestors 'self'")

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_header(message):
            if message["type"] == "http.response.start":
                message = {**message, "headers": [*message.get("headers", []), self.header]}
            await send(message)

        await self.app(scope, receive, send_with_header)
