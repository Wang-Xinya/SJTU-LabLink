"""Security response headers for production hardening."""

CSP_POLICY = "; ".join([
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self'",
    "img-src 'self' data:",
    "font-src 'self'",
    "object-src 'none'",
    "base-uri 'self'",
    "frame-ancestors 'none'",
    "form-action 'self'",
])


class SecurityHeadersMiddleware:
    """Set a strict Content-Security-Policy and neutralize the Server banner.

    The site only loads same-origin static assets (site.css and
    advisor-registration.js) and has no inline scripts/styles, so a strict
    self-only CSP does not affect functionality.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response.setdefault("Content-Security-Policy", CSP_POLICY)
        # Hide the WSGI server/Python version banner; real production should
        # also disable server_tokens at the reverse proxy.
        response["Server"] = "LabLink"
        return response
