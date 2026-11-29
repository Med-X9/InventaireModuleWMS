"""
Service : pour chaque job affecté à la session au N-ième comptage (3e, 4e, ...), les
CountingDetail du 1er et du 2e comptage, limités aux lignes en écart et aux emplacements
à recompter (JobDetail du comptage N).
"""
from collections import defaultdict
from typing import Any, Dict, Optional

from apps.mobile.exceptions import InventoryNotFoundException, JobFilterValidationException
from apps.mobile.repositories.previous_counting_repository import PreviousCountingRepository
from apps.mobile.usecases.previous_counting_ecart_strategies import PreviousCountingEcartDispatcher


class PreviousCountingService:

    def __init__(self, repository: Optional[PreviousCountingRepository] = None,
                 dispatcher: Optional[PreviousCountingEcartDispatcher] = None):
        self.repository = repository or PreviousCountingRepository()
        self.dispatcher = dispatcher or PreviousCountingEcartDispatcher()

    @staticmethod
    def parse_counting_order(value) -> Optional[int]:
        if value in (None, ''):
            return None
        try:
            order = int(value)
        except (TypeError, ValueError):
            raise JobFilterValidationException("counting_order doit être un entier.")
        if order < 3:
            raise JobFilterValidationException(
                "counting_order doit être supérieur ou égal à 3 (N-ième comptage)."
            )
        return order

    def get_previous_counting_ecarts(
        self, session_id: int, inventory_id: int, counting_order: Optional[int] = None
    ) -> Dict[str, Any]:
        inventory = self.repository.get_inventory(inventory_id)
        if inventory is None:
            raise InventoryNotFoundException(f"Inventaire avec l'ID {inventory_id} non trouvé.")

        strategy = self.dispatcher.get_strategy(inventory)
        assignments = self.repository.get_nth_assignments(session_id, inventory_id, counting_order)
        locations = self.repository.get_location_ids_by_assignment(assignments)

        details_by_job = defaultdict(lambda: {1: [], 2: []})
        for detail in self.repository.get_first_second_counting_details({a.job_id for a in assignments}):
            details_by_job[detail.job_id][detail.counting.order].append(detail)

        jobs = []
        for assignment in assignments:
            location_ids = locations.get((assignment.job_id, assignment.counting_id), set())
            by_order = details_by_job[assignment.job_id]
            first = [d for d in by_order[1] if d.location_id in location_ids]
            second = [d for d in by_order[2] if d.location_id in location_ids]
            lines = strategy.build_lines(first, second)
            jobs.append({
                'job_id': assignment.job_id,
                'job_reference': assignment.job.reference,
                'assignment_id': assignment.id,
                'assignment_status': assignment.status,
                'counting_order': assignment.counting.order,
                'lines': lines,
                'lines_count': len(lines),
            })

        return {
            'inventory_id': inventory.id,
            'ecart_mode': strategy.strategy_key(),
            'jobs': jobs,
            'count': len(jobs),
        }
