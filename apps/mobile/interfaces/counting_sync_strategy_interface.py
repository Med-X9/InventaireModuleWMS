"""
Interface Strategy : périmètre de la synchronisation des CountingDetail à la clôture d'un assignment.

- En vrac (MAGASIN à plusieurs comptages) : pas de synchronisation
- 1er / 2e comptage : synchronisation quand les deux comptages sont TERMINE
- 3e, 4e, ... N-ième comptage : comparaison avec tous les comptages précédents
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Optional, Set

from apps.inventory.models import Assigment, Counting, Job


@dataclass
class CountingSyncScope:
    """Comptages à synchroniser (et emplacements, pour le N-ième), ou raison de ne rien faire."""

    countings: List[Counting] = field(default_factory=list)
    location_ids: Optional[Set[int]] = None
    skip_reason: Optional[str] = None

    @property
    def should_sync(self) -> bool:
        return self.skip_reason is None

    @classmethod
    def skip(cls, reason: str) -> 'CountingSyncScope':
        return cls(skip_reason=reason)


class ICountingSyncStrategy(ABC):
    """Contrat : détermine quels comptages synchroniser pour l'assignment clôturé."""

    @abstractmethod
    def resolve_scope(self, job: Job, assignment: Assigment) -> CountingSyncScope:
        raise NotImplementedError

    @abstractmethod
    def strategy_key(self) -> str:
        """Identifiant exposé (logs / réponse API)."""
        raise NotImplementedError
