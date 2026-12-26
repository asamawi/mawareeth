"""Keep the public API away from the session."""
from django.conf import settings
from django.contrib.auth.models import AnonymousUser


class SessionlessViewMiddleware:
    """Make a `sessionless` view's visitor anonymous without looking at the session.

    Django's LoginRequiredMiddleware asks who the user is before it sees that a view needs no login, and that reads
    the session cookie and queries the database. This must sit between AuthenticationMiddleware and it.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        if getattr(getattr(view_func, 'view_class', None), 'sessionless', False):
            request.user = AnonymousUser()
            # SessionMiddleware deletes a cookie it cannot use, on the way out; it must not see this one.
            request.COOKIES.pop(settings.SESSION_COOKIE_NAME, None)
