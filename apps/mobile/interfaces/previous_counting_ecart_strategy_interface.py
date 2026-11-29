"""
Interface Strategy : lignes en écart entre le 1er et le 2e comptage d'un job.

- GENERAL : écart par article + emplacement
- En vrac (MAGASIN à plusieurs comptages) : écart par emplacement (total des quantités)
"""
from abc import ABC, abstractmethod
from typing import Any, Dict, List

from apps.inventory.models import CountingDetail


class IPreviousCountingEcartStrategy(ABC):

    @abstractmethod
    def build_lines(
        self, first: List[CountingDetail], second: List[CountingDetail]
    ) -> List[Dict[str, Any]]:
        """Lignes en écart (quantité du 1er différente du 2e), avec leurs CountingDetail."""
        raise NotImplementedError

    @abstractmethod
    def strategy_key(self) -> str:
        raise NotImplementedError
