"""
Dispatcher Strategy : choix du périmètre de synchronisation à la clôture d'un assignment.
"""
from typing import Optional

from apps.inventory.models import Inventory
from apps.inventory.utils.counting_layout import uses_location_ecart
from apps.mobile.interfaces.counting_sync_strategy_interface import ICountingSyncStrategy
from apps.mobile.repositories.counting_sync_repository import CountingSyncRepository
from apps.mobile.usecases.counting_sync_strategies import (
    EnVracCountingSyncStrategy,
    FirstSecondCountingSyncStrategy,
    NthCountingSyncStrategy,
)


class CountingSyncDispatcher:
    """
    - MAGASIN à plusieurs comptages (écart par emplacement) -> pas de synchronisation
    - comptage 1 ou 2                                         -> 1er / 2e
    - comptage 3 et plus                                      -> N-ième
    """

    def __init__(self, repository: Optional[CountingSyncRepository] = None):
        repository = repository or CountingSyncRepository()
        self._en_vrac = EnVracCountingSyncStrategy()
        self._first_second = FirstSecondCountingSyncStrategy(repository)
        self._nth = NthCountingSyncStrategy(repository)

    def get_strategy(self, inventory: Inventory, counting_order: int) -> ICountingSyncStrategy:
        if uses_location_ecart(inventory):
            return self._en_vrac
        if counting_order in (1, 2):
            return self._first_second
        return self._nth
