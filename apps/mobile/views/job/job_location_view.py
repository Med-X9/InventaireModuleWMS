"""
Vue API pour ajouter un emplacement à un job pendant le comptage.
"""
import logging

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.mobile.exceptions import (
    AssignmentNotFoundException,
    JobLocationNotAllowedException,
    JobNotFoundException,
    LocationAlreadyAssignedException,
    UserNotAssignedException,
)
from apps.mobile.permissions import MobileGroupPermission
from apps.mobile.repositories.sync_repository import SyncRepository
from apps.mobile.serializers import AddJobLocationSerializer
from apps.mobile.services.job_location_service import JobLocationService
from apps.mobile.utils import error_response, success_response

logger = logging.getLogger(__name__)


class JobLocationView(APIView):
    """
    Ajoute au job un emplacement inconnu, ou existant mais non affecté à un autre job.

    URL: POST /mobile/api/job/<job_id>/locations/
    Body: {"location_reference": "A-01-02", "assignment_id": 12}
    """

    permission_classes = [IsAuthenticated, MobileGroupPermission]

    # Exception métier -> (statut HTTP, error_type)
    ERRORS = {
        JobNotFoundException: (status.HTTP_404_NOT_FOUND, 'JOB_NOT_FOUND'),
        AssignmentNotFoundException: (status.HTTP_404_NOT_FOUND, 'ASSIGNMENT_NOT_FOUND'),
        UserNotAssignedException: (status.HTTP_403_FORBIDDEN, 'USER_NOT_ASSIGNED'),
        LocationAlreadyAssignedException: (status.HTTP_409_CONFLICT, 'LOCATION_ALREADY_ASSIGNED'),
        JobLocationNotAllowedException: (status.HTTP_409_CONFLICT, 'JOB_LOCATION_NOT_ALLOWED'),
    }

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.job_location_service = JobLocationService()

    def post(self, request, job_id: int):
        serializer = AddJobLocationSerializer(data=request.data)
        if not serializer.is_valid():
            errors = [str(e) for field in serializer.errors.values() for e in field]
            return error_response(
                message="Données invalides",
                errors=errors,
                status_code=status.HTTP_400_BAD_REQUEST,
                error_type='VALIDATION_ERROR',
            )

        try:
            result = self.job_location_service.add_location(
                job_id=job_id, user_id=request.user.id, **serializer.validated_data
            )
        except tuple(self.ERRORS) as e:
            status_code, error_type = self.ERRORS[type(e)]
            extra = {}
            if isinstance(e, LocationAlreadyAssignedException):
                extra['job_reference'] = e.job_reference
            return error_response(
                message=str(e), status_code=status_code, error_type=error_type, **extra
            )
        except Exception as e:
            logger.exception("JobLocationView: erreur inattendue %s", e)
            return error_response(
                message="Une erreur inattendue s'est produite lors de l'ajout de l'emplacement.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                error_type='INTERNAL_ERROR',
            )
        return self._format_success(result)

    def _format_success(self, result):
        """Même format de job_detail que la synchronisation, pour une insertion directe sur le PDA."""
        job, job_detail = result['job'], result['job_detail']
        reference = job_detail.location.location_reference
        if not result['added']:
            message = f"L'emplacement {reference} est déjà dans le job {job.reference}"
        elif result['location_created']:
            message = f"Emplacement {reference} créé et ajouté au job {job.reference}"
        else:
            message = f"Emplacement {reference} ajouté au job {job.reference}"
        return success_response(
            data={
                **SyncRepository().format_job_detail_data(job_detail),
                'job_web_id': job.id,
                'location_created': result['location_created'],
                'added': result['added'],
            },
            message=message,
            status_code=status.HTTP_201_CREATED if result['added'] else status.HTTP_200_OK,
        )
