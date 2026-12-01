"""
API web : saisie manuelle d'un comptage (import Excel exporté par le PDA, emplacements, clôture).

  GET  inventory/<id>/manual-counting/jobs/?warehouse_id=
  GET  inventory/<id>/manual-counting/assignments/<aid>/
  POST inventory/<id>/manual-counting/assignments/<aid>/import/          (multipart : file)
  POST inventory/<id>/manual-counting/assignments/<aid>/terminate-locations/  ({job_detail_ids} ou {all: true})
  POST inventory/<id>/manual-counting/assignments/<aid>/close/           ({personnes_ids: [1, 2]})
  GET  manual-counting/personnes/
"""
import logging

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from ..services.manual_counting_service import ManualCountingError, ManualCountingNotFound, ManualCountingService
from ..utils.response_utils import error_response, success_response

logger = logging.getLogger(__name__)


class _ManualCountingView(APIView):
    permission_classes = [IsAuthenticated]

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.service = ManualCountingService()

    def handle_service(self, func, message):
        try:
            return success_response(data=func(), message=message)
        except ManualCountingNotFound as exc:
            return error_response(message=str(exc), status_code=status.HTTP_404_NOT_FOUND)
        except ManualCountingError as exc:
            return error_response(message=str(exc), status_code=status.HTTP_400_BAD_REQUEST)
        except Exception as exc:
            logger.exception("Saisie manuelle du comptage : %s", exc)
            return error_response(message="Erreur inattendue.", status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)


class ManualCountingJobsView(_ManualCountingView):
    def get(self, request, inventory_id):
        warehouse_id = request.query_params.get('warehouse_id')
        warehouse_id = int(warehouse_id) if warehouse_id and warehouse_id.isdigit() else None
        return self.handle_service(lambda: self.service.list_jobs(inventory_id, warehouse_id), "Jobs")


class ManualCountingAssignmentView(_ManualCountingView):
    def get(self, request, inventory_id, assignment_id):
        return self.handle_service(lambda: self.service.get_context(inventory_id, assignment_id), "Comptage")


class ManualCountingImportView(_ManualCountingView):
    def post(self, request, inventory_id, assignment_id):
        file_obj = request.FILES.get('file')
        if file_obj is None:
            return error_response(message='Aucun fichier fourni (champ "file").')
        if not file_obj.name.lower().endswith(('.xlsx', '.xlsm')):
            return error_response(message='Le fichier doit être au format Excel (.xlsx).')
        try:
            result = self.service.import_file(inventory_id, assignment_id, file_obj)
        except ManualCountingNotFound as exc:
            return error_response(message=str(exc), status_code=status.HTTP_404_NOT_FOUND)
        except ManualCountingError as exc:
            return error_response(message=str(exc))
        except Exception as exc:
            logger.exception("Import du fichier PDA : %s", exc)
            return error_response(message="Erreur inattendue pendant l'import.",
                                  status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)
        if not result['success']:
            return error_response(message="Import refusé : corrigez les lignes en erreur.",
                                  errors=result['errors'], data=result)
        return success_response(data=result, message=f"{result['created']} créée(s), {result['updated']} mise(s) à jour")


class ManualCountingTerminateLocationsView(_ManualCountingView):
    def post(self, request, inventory_id, assignment_id):
        ids = request.data.get('job_detail_ids')
        if not request.data.get('all') and not ids:
            return error_response(message="Indiquez job_detail_ids ou all: true.")
        job_detail_ids = None if request.data.get('all') else [int(i) for i in ids]
        return self.handle_service(
            lambda: {'updated': self.service.mark_terminated(inventory_id, assignment_id, job_detail_ids)},
            "Emplacements marqués terminés",
        )


class ManualCountingCloseView(_ManualCountingView):
    def post(self, request, inventory_id, assignment_id):
        personnes_ids = [int(i) for i in (request.data.get('personnes_ids') or [])]

        def run():
            result = self.service.close(inventory_id, assignment_id, personnes_ids)
            return {'job_closed': bool(result.get('job_closed')) if isinstance(result, dict) else False}

        return self.handle_service(run, "Comptage clôturé")


class ManualCountingPersonnesView(_ManualCountingView):
    def get(self, request):
        return self.handle_service(self.service.list_personnes, "Personnes")
