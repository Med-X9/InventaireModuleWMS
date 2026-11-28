"""
Strategies : périmètre de la synchronisation des CountingDetail à la clôture d'un assignment.
"""
from typing import Optional

from apps.inventory.models import Assigment, Job
from apps.mobile.interfaces.counting_sync_strategy_interface import (
    CountingSyncScope,
    ICountingSyncStrategy,
)
from apps.mobile.repositories.counting_sync_repository import CountingSyncRepository


class EnVracCountingSyncStrategy(ICountingSyncStrategy):
    """
    MAGASIN à plusieurs comptages (écart par emplacement) : les comptages n'ont pas les mêmes
    lignes (par article / par emplacement) -> aucune ligne à zéro à créer.
    """

    def resolve_scope(self, job: Job, assignment: Assigment) -> CountingSyncScope:
        return CountingSyncScope.skip("Écart par emplacement : synchronisation par produit non applicable")

    def strategy_key(self) -> str:
        return 'en_vrac'


class FirstSecondCountingSyncStrategy(ICountingSyncStrategy):
    """1er / 2e comptage : synchronisation quand les deux comptages sont TERMINE."""

    def __init__(self, repository: Optional[CountingSyncRepository] = None):
        self.repository = repository or CountingSyncRepository()

    def resolve_scope(self, job: Job, assignment: Assigment) -> CountingSyncScope:
        other_order = 2 if assignment.counting.order == 1 else 1
        other_assignment = self.repository.get_assignment_for_counting_order(job, other_order)
        if other_assignment is None:
            return CountingSyncScope.skip(
                f'Assignment avec counting order {other_order} non trouvé pour ce job'
            )
        if other_assignment.status != 'TERMINE':
            return CountingSyncScope.skip(
                f"Assignment avec counting order {other_order} n'est pas encore TERMINE"
            )
        countings = sorted([assignment.counting, other_assignment.counting], key=lambda c: c.order)
        return CountingSyncScope(countings=countings)

    def strategy_key(self) -> str:
        return 'first_second'


class NthCountingSyncStrategy(ICountingSyncStrategy):
    """
    3e, 4e, ... N-ième comptage : comparé à tous les comptages précédents du job,
    limité aux emplacements du comptage N.
    """

    def __init__(self, repository: Optional[CountingSyncRepository] = None):
        self.repository = repository or CountingSyncRepository()

    def resolve_scope(self, job: Job, assignment: Assigment) -> CountingSyncScope:
        order = assignment.counting.order
        previous = self.repository.get_previous_countings(job, order)
        if not previous:
            return CountingSyncScope.skip(f'Aucun comptage précédent pour le counting order {order}')
        return CountingSyncScope(
            countings=sorted(previous + [assignment.counting], key=lambda c: c.order),
            location_ids=self.repository.get_location_ids_for_counting(job, assignment.counting),
        )

    def strategy_key(self) -> str:
        return 'nth'
