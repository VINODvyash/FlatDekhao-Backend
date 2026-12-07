from rest_framework.throttling import SimpleRateThrottle


class IPRateThrottle(SimpleRateThrottle):
    """Limit requests per client IP, whether or not the caller is logged in."""

    def get_cache_key(self, request, view):
        return self.cache_format % {
            'scope': self.scope,
            'ident': self.get_ident(request),
        }


class RegisterThrottle(IPRateThrottle):
    scope = 'register'


class LoginThrottle(IPRateThrottle):
    scope = 'login'


class InquiryThrottle(IPRateThrottle):
    scope = 'inquiry'


class UploadThrottle(IPRateThrottle):
    scope = 'upload'


class PasswordThrottle(IPRateThrottle):
    scope = 'password'
