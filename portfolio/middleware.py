from django.utils import translation


class AdminLocaleMiddleware:
    """Keep the administrator interface language independent from public cookies."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.startswith('/admin/'):
            language = request.session.get('admin_language')
            if language:
                with translation.override(language):
                    request.LANGUAGE_CODE = language
                    return self.get_response(request)
        return self.get_response(request)
