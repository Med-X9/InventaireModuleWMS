"""
Exceptions pour la gestion des jobs dans l'application mobile.
"""


class JobException(Exception):
    """Exception de base pour les jobs (contexte mobile)."""
    pass


class JobFilterValidationException(JobException):
    """Exception levée lorsque les paramètres de filtrage des jobs sont invalides."""
    pass


class LocationAlreadyAssignedException(JobException):
    """Exception levée lorsque l'emplacement est déjà affecté à un autre job de l'inventaire."""

    def __init__(self, message, job_reference=None):
        super().__init__(message)
        self.job_reference = job_reference


class JobLocationNotAllowedException(JobException):
    """Exception levée lorsque l'ajout d'un emplacement au job n'est pas possible."""
    pass


class WarehouseNotFoundException(JobException):
    """Exception levée lorsque l'entrepôt demandé n'existe pas."""
    pass
