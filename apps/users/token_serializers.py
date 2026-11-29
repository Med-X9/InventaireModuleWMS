"""
Connexion web (JWT) : le jeton porte les rôles de l'utilisateur (claim `roles`).

Un utilisateur dont le seul rôle est operateur ne peut pas se connecter au web
(il utilise l'application mobile, qui a son propre endpoint de connexion).
"""
from rest_framework import exceptions
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.views import TokenObtainPairView

from apps.users.roles import ROLE_OPERATEUR, get_user_roles


class RoleTokenObtainPairSerializer(TokenObtainPairSerializer):

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token['roles'] = get_user_roles(user)
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        roles = get_user_roles(self.user)
        if roles == [ROLE_OPERATEUR]:
            raise exceptions.PermissionDenied(
                "Le rôle opérateur utilise uniquement l'application mobile."
            )
        data['roles'] = roles
        return data


class RoleTokenObtainPairView(TokenObtainPairView):
    serializer_class = RoleTokenObtainPairSerializer
