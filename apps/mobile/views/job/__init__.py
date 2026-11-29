# Import des vues job
from .jobs_completed_countings_view import (
    JobsWithBothCountingsTerminatedView,
    JobResultsView,
)
from .previous_countings_view import PreviousCountingEcartsView

__all__ = [
    'JobsWithBothCountingsTerminatedView',
    'JobResultsView',
    'PreviousCountingEcartsView',
]
