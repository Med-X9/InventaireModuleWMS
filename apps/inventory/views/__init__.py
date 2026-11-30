from .inventory_views import (
    InventoryListView,
    InventoryCreateView,
    InventoryDetailView,
    InventoryUpdateView,
    InventoryDeleteView,
    InventoryCancelView,
    InventoryImportView,
    StockImportView,
    StockImportLatestView,
    InventoryImportView
)
from .warehouse_views import InventoryWarehousesView, AccountWarehousesView
from .job_views import JobCreateAPIView, PendingJobsReferencesView, JobRemoveEmplacementsView, JobAddEmplacementsView, JobDeleteView, JobValidateView, JobAutoValidateView, JobAutoSetReadyView
from .pdf_views import InventoryJobsPdfView
# from .pda_views import InventoryPDAListView

__all__ = [
    'InventoryListView',
    'InventoryCreateView',
    'InventoryDetailView',
    'InventoryUpdateView',
    'InventoryDeleteView',
    'InventoryCancelView',
    'InventoryImportView',
    'StockImportView',
    'StockImportLatestView',
    'InventoryWarehousesView',
    'AccountWarehousesView',
    'JobCreateAPIView',
    'PendingJobsReferencesView',
    'JobRemoveEmplacementsView',
    'JobAddEmplacementsView',
    'JobDeleteView',
    'JobValidateView',
    'JobAutoValidateView',
    'JobAutoSetReadyView',
    "InventoryImportView"
    # 'InventoryPDAListView'
]

# from .account_views import AccountListView
# from .api_views import InventoryViewSet 