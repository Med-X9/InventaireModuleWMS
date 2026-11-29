"""
Vue API : comptages précédents (1er / 2e) en écart, pour les jobs de la session au N-ième comptage.
"""
import logging

from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.mobile.exceptions import InventoryNotFoundException, JobFilterValidationException
from apps.mobile.permissions import MobileGroupPermission
from apps.mobile.services.previous_counting_service import PreviousCountingService
from apps.mobile.utils import error_response, success_response

logger = logging.getLogger(__name__)


class PreviousCountingEcartsView(APIView):
    """
    GET /mobile/api/inventory/<inventory_id>/previous-countings-ecarts/?counting_order=3

    Pour chaque job affecté à l'utilisateur connecté (session) au 3e comptage ou plus :
    CountingDetail du 1er et du 2e comptage, uniquement pour les lignes en écart
    (GENERAL : article + emplacement ; en vrac : emplacement) et les emplacements à recompter.
    """

    permission_classes = [IsAuthenticated, MobileGroupPermission]

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.service = PreviousCountingService()

    @swagger_auto_schema(
        operation_summary="Comptages 1er / 2e en écart pour le N-ième comptage",
        manual_parameters=[
            openapi.Parameter(
                'counting_order', openapi.IN_QUERY, type=openapi.TYPE_INTEGER, required=False,
                description="Ordre du comptage (>= 3). Absent : tous les comptages >= 3.",
            ),
        ],
        tags=['Mobile - Jobs'],
        security=[{'Bearer': []}],
    )
    def get(self, request, inventory_id: int):
        try:
            counting_order = self.service.parse_counting_order(request.query_params.get('counting_order'))
            data = self.service.get_previous_counting_ecarts(
                session_id=request.user.id,
                inventory_id=inventory_id,
                counting_order=counting_order,
            )
            return success_response(data=data, message="Comptages précédents en écart récupérés")
        except JobFilterValidationException as e:
            return error_response(message=str(e), status_code=status.HTTP_400_BAD_REQUEST,
                                  error_type='VALIDATION_ERROR')
        except InventoryNotFoundException as e:
            return error_response(message=str(e), status_code=status.HTTP_404_NOT_FOUND,
                                  error_type='INVENTORY_NOT_FOUND')
        except Exception as e:
            logger.exception("PreviousCountingEcartsView: erreur inattendue %s", e)
            return error_response(
                message="Erreur lors de la récupération des comptages précédents.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                error_type='INTERNAL_ERROR',
            )
