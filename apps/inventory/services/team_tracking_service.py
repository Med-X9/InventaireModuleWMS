"""
Suivi par équipe : jobs (affectations par comptage) de chaque équipe mobile avec leur statut.
"""
from collections import defaultdict
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from django.utils import timezone

from ..constants import AssignmentStatus
from ..models import Assigment

# Statuts de suivi affichés ; les statuts intermédiaires sont ramenés à l'un des quatre.
STATUS_EN_ATTENTE = 'EN ATTENTE'
STATUS_ENTAME = 'ENTAME'
STATUS_TERMINE = 'TERMINE'
STATUS_BLOQUE = 'BLOQUE'

_STATUS_BUCKET = {
    AssignmentStatus.EN_ATTENTE: STATUS_EN_ATTENTE,
    AssignmentStatus.AFFECTE: STATUS_EN_ATTENTE,
    AssignmentStatus.PRET: STATUS_EN_ATTENTE,
    AssignmentStatus.TRANSFERT: STATUS_EN_ATTENTE,
    AssignmentStatus.ENTAME: STATUS_ENTAME,
    AssignmentStatus.DEBLOQUE: STATUS_ENTAME,
    AssignmentStatus.TERMINE: STATUS_TERMINE,
    AssignmentStatus.BLOQUE: STATUS_BLOQUE,
}


def job_duration(assignment, now: Optional[datetime] = None) -> Tuple[Optional[int], bool]:
    """
    Temps passé sur le job entre l'entame et la fin du comptage, en secondes.

    Returns:
        (secondes, en_cours) : en_cours = True pour un job entamé non terminé (temps écoulé
        jusqu'à maintenant) ; (None, False) si le job n'a pas été entamé.
    """
    start = assignment.entame_date
    if start is None:
        return None, False
    end = assignment.termine_date or assignment.termine_manuelle_date
    if end is not None:
        return max(0, int((end - start).total_seconds())), False
    if assignment.status == AssignmentStatus.TERMINE:
        return None, False  # terminé sans date de fin : durée inconnue
    now = now or timezone.now()
    return max(0, int((now - start).total_seconds())), True


class TeamTrackingService:
    def get_team_tracking(self, inventory_id: int, warehouse_id: int) -> List[Dict[str, Any]]:
        assignments = (
            Assigment.objects.filter(
                job__inventory_id=inventory_id,
                job__warehouse_id=warehouse_id,
                session__isnull=False,
            )
            .select_related('job', 'counting', 'session')
            .order_by('session__username', 'job__reference', 'counting__order')
        )

        now = timezone.now()
        teams: Dict[int, Dict[str, Any]] = {}
        for a in assignments:
            team = teams.get(a.session_id)
            if team is None:
                full_name = ' '.join(p for p in (a.session.prenom, a.session.nom) if p)
                team = teams[a.session_id] = {
                    'session_id': a.session_id,
                    'team': a.session.username,
                    'team_name': full_name or None,
                    'jobs': [],
                    'counts': defaultdict(int),
                    'durations': [],
                }
            bucket = _STATUS_BUCKET.get(a.status, STATUS_EN_ATTENTE)
            team['counts'][bucket] += 1
            duration, in_progress = job_duration(a, now)
            if duration is not None and not in_progress:
                team['durations'].append(duration)
            end = a.termine_date or a.termine_manuelle_date
            team['jobs'].append({
                'job_id': a.job_id,
                'job_reference': a.job.reference,
                'counting_order': a.counting.order if a.counting else None,
                'status': bucket,
                'entame_date': a.entame_date.isoformat() if a.entame_date else None,
                'termine_date': end.isoformat() if end else None,
                'duration_seconds': duration,
                'duration_in_progress': in_progress,
            })

        result = []
        for team in teams.values():
            counts = team.pop('counts')
            durations = team.pop('durations')
            team.update({
                # Jobs terminés : temps total et moyen entre entame et fin
                'total_duration_seconds': sum(durations) if durations else None,
                'average_duration_seconds': int(sum(durations) / len(durations)) if durations else None,
                'jobs_en_attente': counts[STATUS_EN_ATTENTE],
                'jobs_entame': counts[STATUS_ENTAME],
                'jobs_termine': counts[STATUS_TERMINE],
                'jobs_bloque': counts[STATUS_BLOQUE],
                'jobs_total': len(team['jobs']),
            })
            result.append(team)
        return result
