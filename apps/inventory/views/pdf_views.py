"""
Vue pour la generation de PDF des jobs d'inventaire.

La logique d'enqueue / exécution asynchrone est dans
apps.inventory.services.pdf_task_service (pas de logique métier ici).
"""
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.http import HttpResponse
from django.core.exceptions import ValidationError as DjangoValidationError
from ..serializers.job_serializer import InventoryJobsPdfRequestSerializer
from ..usecases.inventory_jobs_pdf import InventoryJobsPdfUseCase
from ..usecases.job_assignment_pdf import JobAssignmentPdfUseCase
from ..models import PdfTask
from ..exceptions.pdf_exceptions import (
    PDFGenerationError,
    PDFValidationError,
    PDFNotFoundError,
    PDFEmptyContentError,
    PDFServiceError,
    PDFRepositoryError,
)
from ..services.pdf_task_service import (
    PdfTaskService,
    enqueue_job_assignment_pdf_task,
    enqueue_inventory_jobs_pdf_task,
    normalize_output_subpath as _normalize_output_subpath,
)
from ..services.assignment_service import AssignmentService
from ..constants import AssignmentStatus
import logging

logger = logging.getLogger(__name__)

# Rétrocompatibilité pour les imports historiques depuis cette vue
_pdf_task_service = PdfTaskService()
_run_inventory_jobs_pdf_task = PdfTaskService.run_inventory_jobs_pdf_task
_run_job_assignment_pdf_task = PdfTaskService.run_job_assignment_pdf_task


def _parse_job_ids_from_request_data(data):
    """
    Récupère et normalise le paramètre optionnel job / job[].
    Retourne une liste d'entiers ou None.
    Lève ValueError si le format est invalide.
    """
    job_ids = data.get("job", None) or data.get("job[]", None)
    if not job_ids:
        return None
    if isinstance(job_ids, list):
        return [int(job_id) for job_id in job_ids]
    if isinstance(job_ids, str):
        return [int(job_id.strip()) for job_id in job_ids.split(",") if job_id.strip()]
    return [int(job_ids)]


# Tous les statuts d'assignment : la page « Transfert des comptages » exporte tout sauf TERMINE
_EXPORTABLE_ASSIGNMENT_STATUSES = {
    "EN ATTENTE", "AFFECTE", "PRET", "TRANSFERT", "ENTAME", "BLOQUE", "DEBLOQUE", "TERMINE",
}


def _as_list(value):
    if value is None:
        return None
    if isinstance(value, str):
        return [v.strip() for v in value.split(",") if v.strip()]
    return list(value)


def _parse_pdf_export_options(data):
    """
    Options facultatives de l'export PDF asynchrone des jobs.

    Returns:
        (counting_order | None, assignment_statuses | None, job_statuses | None)
    Raises:
        ValueError si une valeur est invalide.
    """
    raw_order = data.get("counting_order", None)
    counting_order = None
    if raw_order not in (None, ""):
        counting_order = int(raw_order)
        if counting_order < 1:
            raise ValueError("counting_order doit être un entier >= 1")

    assignment_statuses = _as_list(data.get("assignment_statuses", None))
    if assignment_statuses is not None:
        invalid = [s for s in assignment_statuses if s not in _EXPORTABLE_ASSIGNMENT_STATUSES]
        if invalid or not assignment_statuses:
            raise ValueError(
                "assignment_statuses invalide : valeurs autorisées "
                + ", ".join(sorted(_EXPORTABLE_ASSIGNMENT_STATUSES))
            )

    job_statuses = _as_list(data.get("job_statuses", None))
    return counting_order, assignment_statuses, job_statuses


def _parse_counting_orders(data):
    """
    `counting_orders` : liste d'ordres de comptage (ex. [1, 2] pour l'export des 1er et 2e
    comptages transférés). None si absent. ValueError si une valeur est invalide.
    """
    raw = _as_list(data.get("counting_orders", None))
    if raw is None:
        return None
    orders = sorted({int(x) for x in raw if x not in (None, "")})
    if not orders or any(o < 1 for o in orders):
        raise ValueError("counting_orders doit être une liste d'entiers >= 1")
    return orders


class InventoryJobsPdfView(APIView):
    """Vue pour generer le PDF des jobs d'inventaire"""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.pdf_task_service = PdfTaskService()
    
    def post(self, request, inventory_id):
        """
        Genere un PDF des jobs d'un inventaire
        
        URL params:
            inventory_id: ID de l'inventaire
        
        Body params (optionnel):
            job: Liste des IDs de jobs à exporter (si fourni, exporte uniquement ces jobs avec assignments PRET ou TRANSFERT)
        
        Returns:
            PDF file
        """
        # Pas de counting_id - on génère pour tous les comptages
        counting_id = None
        
        # Récupérer le paramètre optionnel job[] depuis le body
        # Supporte 'job' et 'job[]' comme noms de paramètre
        try:
            job_ids = _parse_job_ids_from_request_data(request.data)
        except (ValueError, TypeError) as e:
            logger.error(f"Erreur lors de la conversion des job IDs: {str(e)}")
            return Response(
                {"success": False, "message": "job doit être une liste d'entiers ou un entier"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        
        # Valider l'inventory_id
        if not inventory_id:
            return Response({
                'success': False,
                'message': 'inventory_id est requis'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            logger.info(f"Début de la génération du PDF pour l'inventaire {inventory_id}")
            if job_ids:
                logger.info(f"Filtrage par job IDs: {job_ids}")
            else:
                logger.info("Export de tous les jobs avec assignments PRET ou TRANSFERT")
            
            # Executer le use case
            use_case = InventoryJobsPdfUseCase()
            result = use_case.execute(inventory_id, counting_id, job_ids=job_ids)
            
            if result['success']:
                # Retourner le PDF
                pdf_buffer = result['pdf_buffer']
                
                # Vérifier que le buffer contient des données
                pdf_content = pdf_buffer.getvalue()
                pdf_size = len(pdf_content)
                
                logger.info(f"PDF généré avec succès. Taille: {pdf_size} bytes")
                
                if pdf_size == 0:
                    logger.error(f"Le PDF généré est vide pour l'inventaire {inventory_id}")
                    return Response({
                        'success': False,
                        'message': 'Le PDF généré est vide. Vérifiez qu\'il y a des jobs avec des données pour cet inventaire.'
                    }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
                
                # Vérifier que c'est bien un PDF (commence par %PDF)
                if not pdf_content.startswith(b'%PDF'):
                    logger.error(f"Le contenu généré n'est pas un PDF valide pour l'inventaire {inventory_id}")
                    return Response({
                        'success': False,
                        'message': 'Le contenu généré n\'est pas un PDF valide'
                    }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
                
                # Récupérer la référence de l'inventaire pour le nom du fichier
                inventory_ref = self.pdf_task_service.get_inventory_reference_for_filename(
                    inventory_id
                )
                
                # Definir le nom du fichier au format "Job inventaire (ref d'inventaire)"
                filename = f"Job inventaire ({inventory_ref}).pdf"
                
                # Creer la reponse HTTP avec le PDF
                response = HttpResponse(
                    pdf_content,
                    content_type='application/pdf'
                )
                response['Content-Disposition'] = f'attachment; filename="{filename}"'
                response['Content-Length'] = str(pdf_size)
                
                logger.info(f"PDF retourné avec succès. Nom: {filename}, Taille: {pdf_size} bytes")
                
                return response
            else:
                logger.error(f"Le use case a retourné success=False pour l'inventaire {inventory_id}")
                return Response({
                    'success': False,
                    'message': 'Erreur lors de la generation du PDF'
                }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
                
        except (ValueError, PDFValidationError) as e:
            logger.error(f"Erreur de validation: {str(e)}")
            return Response({
                'success': False,
                'message': str(e),
                'error_type': 'validation_error'
            }, status=status.HTTP_400_BAD_REQUEST)
            
        except PDFNotFoundError as e:
            logger.warning(f"Ressource non trouvée: {str(e)}")
            return Response({
                'success': False,
                'message': str(e),
                'error_type': 'not_found'
            }, status=status.HTTP_404_NOT_FOUND)
            
        except PDFEmptyContentError as e:
            logger.warning(f"Aucun contenu à générer: {str(e)}")
            return Response({
                'success': False,
                'message': str(e),
                'error_type': 'empty_content'
            }, status=status.HTTP_404_NOT_FOUND)
            
        except (PDFServiceError, PDFRepositoryError) as e:
            logger.error(f"Erreur de service/repository: {str(e)}", exc_info=True)
            return Response({
                'success': False,
                'message': f"Erreur lors de la génération du PDF: {str(e)}",
                'error_type': 'service_error'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
            
        except PDFGenerationError as e:
            logger.error(f"Erreur de génération PDF: {str(e)}", exc_info=True)
            return Response({
                'success': False,
                'message': str(e),
                'error_type': 'generation_error'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
            
        except DjangoValidationError as e:
            logger.error(f"Erreur de validation Django: {str(e)}")
            error_message = str(e)
            if hasattr(e, 'message_dict'):
                error_message = ', '.join([f"{k}: {v}" for k, v in e.message_dict.items()])
            return Response({
                'success': False,
                'message': f"Erreur de validation: {error_message}",
                'error_type': 'validation_error'
            }, status=status.HTTP_400_BAD_REQUEST)
            
        except Exception as e:
            logger.error(f"Erreur inattendue lors de la generation du PDF: {str(e)}", exc_info=True)
            return Response({
                'success': False,
                'message': 'Une erreur inattendue s\'est produite lors de la génération du PDF',
                'error_type': 'internal_error'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class InventoryJobsPdfAsyncStartView(APIView):
    """
    Lance une génération PDF asynchrone et retourne un task_id.
    """

    def post(self, request, inventory_id):
        if not inventory_id:
            return Response(
                {"success": False, "message": "inventory_id est requis"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            job_ids = _parse_job_ids_from_request_data(request.data)
        except (ValueError, TypeError) as e:
            logger.error(f"Erreur lors de la conversion des job IDs: {str(e)}")
            return Response(
                {"success": False, "message": "job doit être une liste d'entiers ou un entier"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Options d'export (toutes facultatives) :
        #   counting_order     : transfert du Ne comptage (assignments de cet ordre uniquement)
        #   assignment_statuses: ex. ["PRET", "TRANSFERT"] (fiches à remplir, défaut)
        #                        ou ["TERMINE"] (fiches remplies)
        #   job_statuses       : [] = ne pas filtrer le statut du job (utile pour TERMINE)
        try:
            counting_order, assignment_statuses, job_statuses = _parse_pdf_export_options(request.data)
            counting_orders = _parse_counting_orders(request.data)
        except (ValueError, TypeError) as e:
            return Response(
                {"success": False, "message": str(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        task = enqueue_inventory_jobs_pdf_task(
            inventory_id=int(inventory_id),
            job_ids=job_ids,
            counting_order=counting_order,
            counting_orders=counting_orders,
            assignment_statuses=assignment_statuses,
            job_statuses=job_statuses,
        )

        return Response(
            {"success": True, "task_id": str(task.id), "status": task.status},
            status=status.HTTP_202_ACCEPTED,
        )


class InventoryWarehouseFinishedAssignmentsPdfAsyncStartView(APIView):
    """
    Lance une génération PDF asynchrone pour les jobs d'un inventaire/entrepôt
    dont les assignments sont TERMINE et non imprimés.
    """

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.pdf_task_service = PdfTaskService()

    def post(self, request, inventory_id, warehouse_id):
        if not inventory_id or not warehouse_id:
            return Response(
                {"success": False, "message": "inventory_id et warehouse_id sont requis"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            assignments = self.pdf_task_service.get_finished_unprinted_assignments(
                inventory_id, warehouse_id
            )

            if not assignments.exists():
                return Response(
                    {
                        "success": False,
                        "message": (
                            "Aucun assignment TERMINE non imprimé trouvé "
                            "pour cet inventaire et entrepôt"
                        ),
                    },
                    status=status.HTTP_404_NOT_FOUND,
                )

            assignment_ids = list(assignments.values_list("id", flat=True))
            job_ids = list(assignments.values_list("job_id", flat=True).distinct())

            task = enqueue_inventory_jobs_pdf_task(
                inventory_id=int(inventory_id),
                job_ids=job_ids,
                assignment_statuses=[AssignmentStatus.TERMINE],
                job_statuses=[],
                assignment_ids_to_mark=assignment_ids,
            )

            return Response(
                {
                    "success": True,
                    "task_id": str(task.id),
                    "status": task.status,
                    "jobs_count": len(job_ids),
                    "assignments_count": len(assignment_ids),
                },
                status=status.HTTP_202_ACCEPTED,
            )
        except Exception as e:
            logger.error(
                "Erreur finished-assignments PDF async inv=%s wh=%s: %s",
                inventory_id,
                warehouse_id,
                str(e),
                exc_info=True,
            )
            return Response(
                {
                    "success": False,
                    "message": (
                        "Erreur lors du lancement de la génération PDF "
                        "des assignments terminés"
                    ),
                    "error": str(e),
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )



class JobAssignmentPdfAsyncStartView(APIView):
    """
    Lance une génération PDF job/assignment en asynchrone et retourne un task_id.
    """

    def post(self, request, job_id, assignment_id):
        if not job_id or not assignment_id:
            return Response(
                {"success": False, "message": "job_id et assignment_id sont requis"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        equipe_id = request.data.get("equipe_id", None)
        if equipe_id not in ("", None):
            try:
                equipe_id = int(equipe_id)
            except (ValueError, TypeError):
                return Response(
                    {"success": False, "message": "equipe_id doit etre un nombre entier"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        task = enqueue_job_assignment_pdf_task(
            job_id=job_id,
            assignment_id=assignment_id,
            equipe_id=equipe_id,
        )

        return Response(
            {"success": True, "task_id": str(task.id), "status": task.status},
            status=status.HTTP_202_ACCEPTED,
        )


class PdfTaskStatusView(APIView):
    """
    Retourne le statut d'une tâche PDF et l'URL de téléchargement si prête.
    """

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.pdf_task_service = PdfTaskService()

    def get(self, request, task_id):
        task = self.pdf_task_service.get_pdf_task_by_id(task_id)
        if not task:
            return Response(
                {"success": False, "message": "Tâche PDF introuvable"},
                status=status.HTTP_404_NOT_FOUND,
            )

        data = {
            "success": True,
            "task_id": str(task.id),
            "task_type": task.task_type,
            "status": task.status,
            "error_message": task.error_message,
        }

        if task.status == PdfTask.STATUS_SUCCESS and task.result_file:
            data["download_url"] = request.build_absolute_uri(task.result_file.url)

        return Response(data, status=status.HTTP_200_OK)


class AssignmentGeneratedPdfListView(APIView):
    """
    Liste les PDFs générés pour les assignments terminés, triés par référence job.
    """

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.pdf_task_service = PdfTaskService()
        self.assignment_service = AssignmentService()

    def get(self, request):
        tasks = self.pdf_task_service.get_job_assignment_pdf_tasks()

        assignment_ids = set()
        task_assignment_map = {}
        for task in tasks:
            assignment_id = task.params.get("assignment_id")
            try:
                assignment_id = int(assignment_id)
            except (TypeError, ValueError):
                assignment_id = None
            task_assignment_map[task.id] = assignment_id
            if assignment_id is not None:
                assignment_ids.add(assignment_id)

        assignments = self.assignment_service.get_assignments_by_ids_and_status(
            list(assignment_ids),
            AssignmentStatus.TERMINE,
        )
        assignments_map = {assignment.id: assignment for assignment in assignments}

        grouped = {}
        for task in tasks:
            assignment_id = task_assignment_map.get(task.id)
            if assignment_id is None:
                continue

            assignment = assignments_map.get(assignment_id)
            if not assignment:
                continue

            job_key = assignment.job_id
            if job_key not in grouped:
                grouped[job_key] = {
                    "job": {
                        "id": assignment.job_id,
                        "reference": assignment.job.reference,
                        "status": assignment.job.status,
                    },
                    "pdfs": [],
                }

            item = {
                "task_id": str(task.id),
                "task_status": task.status,
                "task_type": task.task_type,
                "created_at": task.created_at,
                "updated_at": task.updated_at,
                "error_message": task.error_message,
                "assignment": {
                    "id": assignment.id,
                    "reference": assignment.reference,
                    "status": assignment.status,
                    "counting_order": assignment.counting.order if assignment.counting else None,
                },
                "pdf_path": task.result_file.name if task.result_file else None,
                "download_url": None,
            }

            if task.status == PdfTask.STATUS_SUCCESS and task.result_file:
                item["download_url"] = request.build_absolute_uri(task.result_file.url)

            grouped[job_key]["pdfs"].append(item)

        results = list(grouped.values())
        for group in results:
            group["pdfs"].sort(key=lambda x: (x["assignment"]["counting_order"] or 0, x["created_at"] or ""))

        results.sort(key=lambda x: (x["job"]["reference"] or ""))

        return Response(
            {
                "success": True,
                "count_jobs": len(results),
                "count_pdfs": sum(len(group["pdfs"]) for group in results),
                "results": results,
            },
            status=status.HTTP_200_OK,
        )


class JobAssignmentPdfView(APIView):
    """Vue pour generer le PDF d'un job/assignment/equipe"""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.pdf_task_service = PdfTaskService()
    
    def post(self, request, job_id, assignment_id):
        """
        Genere un PDF pour un job/assignment/equipe specifique
        
        URL params:
            job_id: ID du job
            assignment_id: ID de l'assignment
        
        Body params (optionnel):
            equipe_id: ID de l'equipe (personne ou personne_two)
        
        Returns:
            PDF file
        """
        # Recuperer equipe_id depuis le body si fourni
        equipe_id = request.data.get('equipe_id', None)
        if equipe_id:
            try:
                equipe_id = int(equipe_id)
            except (ValueError, TypeError):
                return Response({
                    'success': False,
                    'message': 'equipe_id doit etre un nombre entier'
                }, status=status.HTTP_400_BAD_REQUEST)
        
        # Valider les parametres
        if not job_id:
            return Response({
                'success': False,
                'message': 'job_id est requis'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        if not assignment_id:
            return Response({
                'success': False,
                'message': 'assignment_id est requis'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            # Executer le use case
            use_case = JobAssignmentPdfUseCase()
            result = use_case.execute(job_id, assignment_id, equipe_id)
            
            if result['success']:
                # Retourner le PDF
                pdf_buffer = result['pdf_buffer']
                
                # Récupérer le job pour obtenir sa référence (pour le titre)
                job_reference = self.pdf_task_service.get_job_reference_for_filename(job_id)
                
                # Definir le nom du fichier avec le titre "FICHE DE COMPTAGE : {job_reference}"
                filename = f"FICHE DE COMPTAGE : {job_reference}.pdf"
                
                # Creer la reponse HTTP avec le PDF
                response = HttpResponse(
                    pdf_buffer.getvalue(),
                    content_type='application/pdf'
                )
                response['Content-Disposition'] = f'attachment; filename="{filename}"'
                
                return response
            else:
                return Response({
                    'success': False,
                    'message': 'Erreur lors de la generation du PDF'
                }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
                
        except ValueError as e:
            logger.error(f"Erreur de validation: {str(e)}")
            return Response({
                'success': False,
                'message': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)
            
        except Exception as e:
            logger.error(f"Erreur lors de la generation du PDF: {str(e)}", exc_info=True)
            return Response({
                'success': False,
                'message': f'Erreur interne : {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
