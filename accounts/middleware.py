from ipaddress import ip_address
from time import time

from django.conf import settings
from django.core.cache import cache
from django.http import HttpResponse
from django.utils.crypto import salted_hmac


WINDOW_SECONDS = 300
# Nom du champ d'identifiant, puis quotas par identifiant, adresse et service.
LIMITS = {
    "register": ("email", 6, 36, 120),
    "login": ("username", 8, 80, 240),
    "admin:login": ("username", 5, 30, 90),
}


def client_ip(request):
    peer = request.META.get("REMOTE_ADDR", "")
    # Le proxy public de Render écrase ce champ. En local et en cas de
    # valeur absente ou invalide, utiliser l'adresse du pair réseau.
    forwarded = request.META.get("HTTP_CF_CONNECTING_IP") if settings.RENDER_PROXY else None
    for value in (forwarded, peer):
        if value:
            try:
                return str(ip_address(value))
            except ValueError:
                continue
    return "unknown"


class AuthenticationRateLimitMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view, args, kwargs):
        route = request.resolver_match.view_name
        if request.method != "POST" or route not in LIMITS:
            return None

        field, account_limit, address_limit, total_limit = LIMITS[route]
        account = request.POST.get(field, "").strip().lower()[:254]
        account_key = salted_hmac("authentication-rate-limit", account).hexdigest()
        tick = int(time())
        window, elapsed = divmod(tick, WINDOW_SECONDS)
        prefix = f"auth-limit:{route}:{window}"
        quotas = (
            (f"{prefix}:service", total_limit),
            (f"{prefix}:ip:{client_ip(request)}", address_limit),
            (f"{prefix}:account:{account_key}", account_limit),
        )
        if any(cache.get(key, 0) >= limit for key, limit in quotas):
            return self.too_many_requests(WINDOW_SECONDS - elapsed)

        for key, limit in quotas:
            if not cache.add(key, 1, timeout=WINDOW_SECONDS + 1) and cache.incr(key) > limit:
                return self.too_many_requests(WINDOW_SECONDS - elapsed)
        return None

    @staticmethod
    def too_many_requests(retry_after):
        return HttpResponse(
            "Trop de tentatives. Réessaie dans quelques minutes.",
            status=429,
            content_type="text/plain; charset=utf-8",
            headers={"Retry-After": str(retry_after), "Cache-Control": "no-store"},
        )
