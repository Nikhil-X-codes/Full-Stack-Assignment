import time
from django.core.cache import cache
from rest_framework.throttling import BaseThrottle

class SensitiveThrottle(BaseThrottle):
    """Atomic fixed-window counters shared by Gunicorn workers through Redis."""
    wait_seconds = 60
    def allow_request(self, request, view):
        scope = getattr(view, 'throttle_scope', '')
        limits = {'auth':20, 'booking':20, 'upload':10, 'write':60}
        if scope not in limits:
            return True
        ident = str(request.user.pk) if request.user.is_authenticated else request.META.get('HTTP_X_REAL_IP', request.META.get('REMOTE_ADDR','unknown'))
        now = int(time.time())
        self.wait_seconds = 60 - now % 60
        key = f'limit:{scope}:{ident}:{now//60}'
        if cache.add(key, 1, timeout=61):
            count = 1
        else:
            count = cache.incr(key)
        return count <= limits[scope]
    def wait(self):
        return self.wait_seconds
