"""
Service : synchronisation des CountingDetail entre comptages à la clôture d'un assignment.

Orchestration :
    Strategy (périmètre)  -> CountingSyncDispatcher
    Calculs (en mémoire)  -> CountingSyncCalculator
    Résultat final        -> EcartFinalResultDispatcher (règle de consensus existante)
    Accès base            -> CountingSyncRepository
"""
from typing import Any, Dict, List, Optional

from django.utils import timezone

from apps.inventory.models import Assigment, CountingDetail, Inventory, Job
from apps.inventory.usecases.ecart_final_result_dispatcher import EcartFinalResultDispatcher
from apps.mobile.repositories.counting_sync_repository import CountingSyncRepository
from apps.mobile.usecases.counting_sync_calculation import CountingSyncCalculator
from apps.mobile.usecases.counting_sync_dispatcher import CountingSyncDispatcher


class CountingSyncService:

    def __init__(
        self,
        repository: Optional[CountingSyncRepository] = None,
        dispatcher: Optional[CountingSyncDispatcher] = None,
        calculator: Optional[CountingSyncCalculator] = None,
        final_result_dispatcher: Optional[EcartFinalResultDispatcher] = None,
    ):
        self.repository = repository or CountingSyncRepository()
        self.dispatcher = dispatcher or CountingSyncDispatcher(self.repository)
        self.calculator = calculator or CountingSyncCalculator()
        self.final_result_dispatcher = final_result_dispatcher or EcartFinalResultDispatcher()

    def synchronize(self, job: Job, assignment: Assigment) -> Dict[str, Any]:
        """
        Crée à 0 les lignes absentes d'un comptage, puis met à jour séquences et écarts.

        Returns:
            Dictionnaire avec les informations de synchronisation
        """
        strategy = self.dispatcher.get_strategy(job.inventory, assignment.counting.order)
        scope = strategy.resolve_scope(job, assignment)
        if not scope.should_sync:
            return {'synchronized': False, 'reason': scope.skip_reason}

        countings = scope.countings
        details_by_counting = {
            counting.id: self.repository.get_counting_details(job, counting, scope.location_ids)
            for counting in countings
        }
        to_create, missing_by_order = self.calculator.missing_counting_details(
            job, countings, details_by_counting
        )
        self.repository.create_counting_details(to_create)

        all_details = [d for details in details_by_counting.values() for d in details] + to_create
        stats = self._update_ecarts(job.inventory, all_details)

        return {
            'synchronized': True,
            'strategy': strategy.strategy_key(),
            'counting_orders': [c.order for c in countings],
            'counting_order_1': countings[0].order,
            'counting_order_2': countings[-1].order,
            'created_count': len(to_create),
            'missing_by_counting_order': missing_by_order,
            'missing_in_counting_1': missing_by_order.get(1, 0),
            'missing_in_counting_2': missing_by_order.get(2, 0),
            **stats,
        }

    def _update_ecarts(self, inventory: Inventory, details: List[CountingDetail]) -> Dict[str, int]:
        """Séquences et écarts : lectures groupées, calcul en mémoire, écritures en lot."""
        grouped = self.calculator.group_by_ecart_key(details, inventory)
        existing_ids = self.repository.get_existing_ecart_ids(inventory, grouped.keys())
        ecarts_by_id = self.repository.get_ecarts_by_ids(existing_ids.values())

        ecart_by_key = {}
        new_ecarts = []
        for key in grouped:
            ecart = ecarts_by_id.get(existing_ids.get(key))
            if ecart is None:
                ecart = self.calculator.new_ecart(inventory)
                new_ecarts.append(ecart)
            ecart_by_key[key] = ecart
        self.repository.create_ecarts(new_ecarts)

        sequences_by_ecart = self.repository.get_sequences_by_ecart(
            [ecart.id for ecart in ecart_by_key.values()]
        )

        now = timezone.now()
        sequences_to_create, sequences_to_update = [], []
        for key, ecart_details in grouped.items():
            ecart = ecart_by_key[key]
            created, updated, all_sequences = self.calculator.apply_sequences(
                ecart, ecart_details, sequences_by_ecart.get(ecart.id, []), now
            )
            sequences_to_create.extend(created)
            sequences_to_update.extend(updated)

            if len(all_sequences) >= 2:
                ecart.final_result = self.final_result_dispatcher.resolve_final_result(
                    inventory.inventory_type,
                    self.calculator.quantities_in_counting_order(all_sequences),
                    ecart.final_result,
                )
            ecart.total_sequences = len(all_sequences)
            ecart.stopped_sequence = all_sequences[-1].sequence_number if all_sequences else None
            ecart.updated_at = now

        self.repository.create_sequences(sequences_to_create)
        self.repository.update_sequences(sequences_to_update)
        self.repository.update_ecarts(list(ecart_by_key.values()))

        return {
            'sequences_created': len(sequences_to_create),
            'sequences_updated': len(sequences_to_update),
            'ecarts_updated': len(ecart_by_key),
        }
