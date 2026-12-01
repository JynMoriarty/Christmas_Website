class RenderProxyMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Django accepte aussi une chaîne d'en-têtes. Sur Render, seul le
        # marqueur HTTPS exact fourni par le proxy est pris en compte.
        if request.META.get("HTTP_X_FORWARDED_PROTO") != "https":
            request.META.pop("HTTP_X_FORWARDED_PROTO", None)
        return self.get_response(request)
