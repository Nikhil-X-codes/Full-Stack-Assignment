from django.conf import settings
from rest_framework.authentication import CSRFCheck
from rest_framework.exceptions import PermissionDenied
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import AuthenticationFailed, InvalidToken

def enforce_csrf(request):
    check = CSRFCheck(lambda r: None)
    check.process_request(request)
    if check.process_view(request, None, (), {}):
        raise PermissionDenied('CSRF verification failed. Refresh the page and try again.')

class CookieJWTAuthentication(JWTAuthentication):
    def authenticate(self, request):
        raw = request.COOKIES.get('access')
        if not raw:
            return None
        try:
            token = self.get_validated_token(raw)
            user = self.get_user(token)
        except (InvalidToken, AuthenticationFailed):
            # Treat a stale cookie as signed out: public pages keep working, while
            # protected views still answer 401, which triggers the client refresh.
            return None
        if request.method not in ('GET','HEAD','OPTIONS'):
            enforce_csrf(request)
        return user, token

def set_tokens(response, refresh):
    response.set_cookie('access', str(refresh.access_token), max_age=900, httponly=True,
                        secure=settings.COOKIE_SECURE, samesite='Lax', path='/api/')
    response.set_cookie('refresh', str(refresh), max_age=604800, httponly=True,
                        secure=settings.COOKIE_SECURE, samesite='Lax', path='/api/auth/')
    response['Cache-Control'] = 'no-store'
    return response
