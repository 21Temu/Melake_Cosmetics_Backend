from django.http import JsonResponse
from rest_framework.authtoken.models import Token

from .models import StoreConfiguration


class StoreMaintenanceMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if self._is_exempt(request.path) or not self._is_maintenance_enabled():
            return self.get_response(request)

        if self._is_superuser_request(request):
            return self.get_response(request)

        configuration = StoreConfiguration.objects.get(pk=1)
        return JsonResponse(
            {
                'maintenance_mode': True,
                'message': configuration.maintenance_message,
            },
            status=503,
        )

    @staticmethod
    def _is_exempt(path):
        normalized_path = path.rstrip('/')
        return (
            path.startswith('/admin/')
            or path.startswith('/api/admin/')
            or normalized_path == '/api/system/status'
            or normalized_path == '/api/users/login'
            or normalized_path == '/api/payments/chapa/callback'
        )

    @staticmethod
    def _is_maintenance_enabled():
        configuration, _ = StoreConfiguration.objects.get_or_create(pk=1)
        return configuration.maintenance_mode

    @staticmethod
    def _is_superuser_request(request):
        if request.user.is_authenticated and request.user.is_superuser:
            return True

        scheme, _, key = request.headers.get('Authorization', '').partition(' ')
        if scheme.lower() != 'token' or not key:
            return False

        try:
            token = Token.objects.select_related('user').get(key=key)
        except Token.DoesNotExist:
            return False
        return token.user.is_active and token.user.is_superuser
