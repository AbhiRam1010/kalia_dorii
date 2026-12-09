from django.utils import translation


class LanguagePreferenceMiddleware:
    """Activates English ('en') or Odia ('or') from session or user preference."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        lang = request.session.get("kd_language")
        if not lang and getattr(request, "user", None) and request.user.is_authenticated:
            lang = getattr(request.user, "preferred_language", "en")
        if lang not in {"en", "or"}:
            lang = "en"
        request.kd_language = lang
        translation.activate(lang)
        response = self.get_response(request)
        return response
