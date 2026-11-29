"""
Strategy : droits d'accès aux APIs web (/web/api/, /masterdata/api/) selon le rôle.

Chaque politique décide à partir de la méthode HTTP, du nom d'URL Django et du chemin.
"""
from abc import ABC, abstractmethod
from typing import Optional

from apps.users.roles import ROLE_ADMIN, ROLE_DIRECTION, ROLE_OPERATEUR, ROLE_SUPERVISEUR

SAFE_METHODS = frozenset({'GET', 'HEAD', 'OPTIONS'})
MASTERDATA_PREFIX = '/masterdata/api/'


class IWebAccessPolicy(ABC):
    role: str = ''

    @abstractmethod
    def allows(self, method: str, url_name: Optional[str], path: str) -> bool:
        raise NotImplementedError


class AdminWebAccessPolicy(IWebAccessPolicy):
    role = ROLE_ADMIN

    def allows(self, method, url_name, path):
        return True


class SuperviseurWebAccessPolicy(IWebAccessPolicy):
    """Suivi + actions terrain ; pas d'administration."""

    role = ROLE_SUPERVISEUR

    # Administration de l'inventaire, imports, gestion des utilisateurs et référentiel
    DENIED_URL_NAMES = frozenset({
        'inventory-create', 'inventory-duplicate', 'inventory-import', 'inventory-edit',
        'inventory-update', 'inventory-delete', 'inventory-launch', 'inventory-cancel',
        'inventory-close',
        'setting-launch', 'setting-multi-launch', 'setting-cancel-launch', 'setting-termine',
        'setting-multi-termine', 'setting-analyser', 'setting-close',
        'stock-import', 'ecarts-stock-update',
        'inventory-location-job-import', 'inventory-location-job-import-sync',
        'job-delete', 'jobs-cancel',
        'users-import', 'users-import-by-account', 'users-export', 'users-export-by-account',
        'nserie-create', 'nserie-update', 'nserie-delete', 'nserie-update-status',
    })

    def allows(self, method, url_name, path):
        if url_name in self.DENIED_URL_NAMES:
            return False
        # Référentiel (master data) : lecture seule
        if path.startswith(MASTERDATA_PREFIX) and method not in SAFE_METHODS:
            return False
        return True


class DirectionWebAccessPolicy(IWebAccessPolicy):
    """Monitoring et KPIs par inventaire, en lecture seule (+ navigation vers l'inventaire)."""

    role = ROLE_DIRECTION

    ALLOWED_URL_NAMES = frozenset({
        # navigation : liste / détail d'inventaire et ses magasins
        'inventory-list', 'inventory-by-reference', 'inventory-detail',
        'inventory-warehouses-list', 'inventory-warehouses', 'account-warehouses',
        'setting-status-detail',
        # monitoring
        'inventory-warehouse-monitoring', 'inventory-warehouse-global-monitoring',
    })
    ALLOWED_URL_PREFIXES = ('kpi-', 'inv-kpi-')

    def allows(self, method, url_name, path):
        if method not in SAFE_METHODS:
            return False
        if path.startswith(MASTERDATA_PREFIX):
            return True  # référentiel en lecture (comptes, magasins)
        if not url_name:
            return False
        return url_name in self.ALLOWED_URL_NAMES or url_name.startswith(self.ALLOWED_URL_PREFIXES)


class OperateurWebAccessPolicy(IWebAccessPolicy):
    """Application mobile uniquement : seul l'endpoint web utilisé par le PDA reste ouvert."""

    role = ROLE_OPERATEUR

    MOBILE_USED_URL_NAMES = frozenset({'ecart-comptage-update-final-result'})

    def allows(self, method, url_name, path):
        return url_name in self.MOBILE_USED_URL_NAMES
