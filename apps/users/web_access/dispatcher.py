"""
Dispatcher Strategy : politique d'accès web selon le rôle principal de l'utilisateur.
"""
from typing import Dict, Optional

from apps.users.web_access.policies import (
    AdminWebAccessPolicy,
    DirectionWebAccessPolicy,
    IWebAccessPolicy,
    OperateurWebAccessPolicy,
    SuperviseurWebAccessPolicy,
)


class WebAccessPolicyDispatcher:
    _policies: Dict[str, IWebAccessPolicy] = {
        policy.role: policy
        for policy in (
            AdminWebAccessPolicy(),
            SuperviseurWebAccessPolicy(),
            DirectionWebAccessPolicy(),
            OperateurWebAccessPolicy(),
        )
    }

    def get_policy(self, role: Optional[str]) -> Optional[IWebAccessPolicy]:
        """None = aucun rôle : accès complet (comportement historique)."""
        if not role:
            return None
        return self._policies.get(role)
