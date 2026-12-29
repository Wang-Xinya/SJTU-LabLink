"""Security response headers for production hardening."""

from django.http import HttpResponse
from django.utils.deprecation import MiddlewareMixin


class UploadLimitMiddleware(MiddlewareMixin):
    """Bound multipart bodies before CSRF middleware parses POST and FILES."""

    def process_view(self, request, view_func, view_args, view_kwargs):
        if request.content_type == "multipart/form-data":
            applying = request.resolver_match.url_name == "apply_to_opportunity"
            limit = (2304 if applying else 128) * 1024
            try:
                length = int(request.META.get("CONTENT_LENGTH") or 0)
            except ValueError:
                return HttpResponse("无效的请求长度。", status=400)
            if length > limit:
                return HttpResponse("请求内容过大。申请表中的 PDF 附件不能超过 2 MiB。", status=413)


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
