"""
Middleware : applique la politique d'accès web du rôle sur /web/api/ et /masterdata/api/.

L'authentification JWT des vues DRF a lieu après les middlewares : le jeton est donc
validé ici pour connaître l'utilisateur. Requête non authentifiée : laissée aux vues (401).
"""
import logging

from django.http import JsonResponse
from django.urls import Resolver404, resolve

from apps.users.roles import get_primary_role
from apps.users.web_access.dispatcher import WebAccessPolicyDispatcher

logger = logging.getLogger(__name__)

PROTECTED_PREFIXES = ('/web/api/', '/masterdata/api/', '/api/auth/')

# Session / jeton : toujours autorisés, quel que soit le rôle
ALWAYS_ALLOWED_URL_NAMES = frozenset({
    'token_obtain_pair', 'token_refresh', 'auth_logout', 'token_verify', 'csrf_token', 'csrf_token_simple',
})


class WebRoleAccessMiddleware:

    def __init__(self, get_response):
        self.get_response = get_response
        self.dispatcher = WebAccessPolicyDispatcher()

    def __call__(self, request):
        path = request.path_info or ''
        if path.startswith(PROTECTED_PREFIXES):
            denied = self._check(request, path)
            if denied is not None:
                return denied
        return self.get_response(request)

    def _authenticated_user(self, request):
        from rest_framework_simplejwt.authentication import JWTAuthentication
        from rest_framework_simplejwt.exceptions import InvalidToken, TokenError

        try:
            result = JWTAuthentication().authenticate(request)
        except (InvalidToken, TokenError, Exception):
            return None
        return result[0] if result else None

    def _check(self, request, path):
        user = self._authenticated_user(request)
        if user is None:
            return None
        policy = self.dispatcher.get_policy(get_primary_role(user))
        if policy is None:
            return None
        try:
            url_name = resolve(path).url_name
        except Resolver404:
            url_name = None
        if url_name in ALWAYS_ALLOWED_URL_NAMES or policy.allows(request.method.upper(), url_name, path):
            return None
        logger.info("Accès refusé : rôle=%s url=%s méthode=%s", policy.role, url_name, request.method)
        return JsonResponse(
            {'success': False, 'message': "Accès refusé pour votre rôle.", 'role': policy.role},
            status=403,
        )
