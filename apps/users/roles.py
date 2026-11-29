"""
Rôles applicatifs, portés par les groupes Django de l'utilisateur.

- admin       : tout
- superviseur : suivi + actions terrain (affectation, lancement de comptage, ...),
                sans administration (création / suppression d'inventaire, imports, utilisateurs)
- direction   : monitoring et KPIs par inventaire, en lecture seule
- operateur   : application mobile uniquement (pas d'accès web)

Un utilisateur sans aucun de ces groupes garde l'accès complet (comportement historique),
pour ne bloquer personne tant que les rôles ne sont pas attribués.
"""
from typing import List

ROLE_ADMIN = 'admin'
ROLE_SUPERVISEUR = 'superviseur'
ROLE_DIRECTION = 'direction'
ROLE_OPERATEUR = 'operateur'

ALL_ROLES = (ROLE_ADMIN, ROLE_SUPERVISEUR, ROLE_DIRECTION, ROLE_OPERATEUR)

# Du plus permissif au moins permissif : un utilisateur à plusieurs rôles a les droits du premier
ROLE_PRIORITY = ALL_ROLES


def get_user_roles(user) -> List[str]:
    """Rôles connus de l'utilisateur, triés par priorité. Superuser = admin."""
    if not user or not getattr(user, 'is_authenticated', False):
        return []
    if getattr(user, 'is_superuser', False):
        return [ROLE_ADMIN]
    try:
        names = {g.name.strip().lower() for g in user.groups.all()}
    except Exception:
        return []
    return [role for role in ROLE_PRIORITY if role in names]


def get_primary_role(user) -> str | None:
    """Rôle qui détermine les droits (le plus permissif), ou None si aucun rôle."""
    roles = get_user_roles(user)
    return roles[0] if roles else None
