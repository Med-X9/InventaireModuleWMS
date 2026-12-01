from django.urls import include, path

from .views.inventory_views import (
    InventoryListView,
    InventoryCreateView,
    InventoryDuplicateView,
    InventoryDetailView,
    InventoryDetailByReferenceView,
    InventoryUpdateView,
    InventoryDeleteView,
    InventoryLaunchView,
    InventoryCancelView,
    InventoryCompleteView,
    InventoryCloseView,
    InventoryTeamView,
    InventoryWarehouseStatsView,
    InventoryResultByWarehouseView,
    InventoryResultExportExcelView,
    InventoryImportView,
    StockImportView,
    StockImportLatestView,
    InventoryOrderingTestView,
    InventoryBasicInfoView,
    InventoryAccountView,
    InventoryWarehousesDetailView,
    InventoryCountingsView,
    InventoryTeamDetailView,
    InventoryResourcesDetailView,
)
from .views.monitoring_views import (
    ZoneMonitoringByInventoryAndWarehouseView,
    GlobalMonitoringByInventoryAndWarehouseView,
)
from apps.inventory.views import InventoryWarehousesView, AccountWarehousesView
from .views.setting_views import (
    SettingLaunchView,
    SettingMultiLaunchView,
    SettingCancelLaunchView,
    SettingCloseView,
    SettingTermineView,
    SettingMultiTermineView,
    SettingAnalyserView,
    SettingStatusDetailView,
)
from .views.stock_gap_views import StockGapListView
from .views.ecart_stock_theorique_views import (
    EcartStockTheoriqueSyncView,
    EcartStockTheoriqueListView,
    EcartStockTheoriqueUpdateView,
    EcartStockTheoriqueValiderView,
    EcartStockTheoriqueValiderSelectionView,
)
from .views.ecart_analyse_export_views import (
    EcartAnalyseExcelExportView,
    EcartAnalysePdfExportView,
)


from .views.job_views import JobCreateAPIView, PendingJobsReferencesView, JobRemoveEmplacementsView, JobAddEmplacementsView, JobDeleteView, JobValidateView, JobAutoValidateView, JobListWithLocationsView, WarehouseJobsView, JobReadyView, JobSetReadyView, JobAutoSetReadyView, JobFullDetailListView, JobPendingListView, JobResetAssignmentsView, JobReassignmentView, JobTransferView, JobTransferAllView, JobManualEntryView, JobCancelView, JobProgressByCountingView, InventoryProgressByCountingView, JobsWithAssignmentsByWarehouseAndCountingView, JobDetailsByJobAndCountingView
from .views.magasin_jobs_force_complete_views import MagasinJobsForceCompleteView
from .views.inventory_location_job_import_views import InventoryLocationJobImportView, InventoryLocationJobImportSyncView, InventoryLocationJobImportStatusView
from .views.job_discrepancy_views import JobDiscrepancyView, JobLocationStatusPivotView
from .views.team_tracking_views import TeamTrackingView
from .views.job_unresolved_discrepancy_views import (
    JobsWithUnresolvedDiscrepanciesByCountingView,
)
from .views.ecart_comptage_views import EcartComptageUpdateFinalResultView, EcartComptageResolveView, EcartComptageBulkResolveView
from .views.assignment_views import (
    AssignJobsToCountingView,
    AssignResourcesToInventoryView,
    InventoryResourcesView,
    SessionAssignmentsView,
    AssignJobsToBothCountingsView,
    AutoAssignJobsFromInventoryLocationJobView,
    AssignmentReopenView,
    AssignmentReopenWithLocationsView,
)
from .views.resource_assignment_views import AssignResourcesToJobsView, JobResourcesView, RemoveResourcesFromJobView
from .views.counting_tracking_views import InventoryCountingTrackingView, JobDetailTrackingView
from .views.counting_views import CountingLaunchView
from .views.manual_counting_views import (
    ManualCountingAssignmentView, ManualCountingCloseView, ManualCountingImportView,
    ManualCountingJobsView, ManualCountingPersonnesView, ManualCountingTerminateLocationsView,
)
from .views.pdf_views import (
    InventoryJobsPdfView,
    JobAssignmentPdfView,
    InventoryJobsPdfAsyncStartView,
    JobAssignmentPdfAsyncStartView,
    InventoryWarehouseFinishedAssignmentsPdfAsyncStartView,
    PdfTaskStatusView,
    AssignmentGeneratedPdfListView,
)
from .views.excel_export_views import ConsolidatedArticleExcelExportView
from .views.job_export_view import JobExportView
from .views.kpis_views import (
    KpiEquipesMultiEcartsView,
    KpiJobsAvecEcartParEquipeView,
    KpiNombreEcartsOuvertsView,
    KpiNombreEcartsView,
    KpiNombreEmplacementsAvecEcartView,
    KpiNombreEmplacementsCouvertsView,
    KpiNombreEquipesView,
    KpiNombreJobsAffectesView,
    KpiNombreJobsAvecEcartView,
    KpiNombreJobsTotalView,
    KpiRepartition1erComptageParEquipeView,
    KpiRepartition2eComptageParEquipeView,
    KpiRepartitionAssignments1erComptageView,
    KpiRepartitionAssignments2eComptageView,
    KpiRepartitionAssignments3eComptageView,
    KpiRepartitionAssignmentsNiemeComptageView,
    KpiTauxJobsTermines1erComptageView,
    KpiTauxJobsTermines2eComptageView,
    KpiTauxTermine1erComptageParEquipeView,
    KpiTauxTermine2eComptageParEquipeView,
    InventoryKpiNombreJobsTotalView,
    InventoryKpiNombreJobsAffectesView,
    InventoryKpiNombreEmplacementsCouvertsView,
    InventoryKpiTauxJobsTermines1erComptageView,
    InventoryKpiTauxJobsTermines2eComptageView,
    InventoryKpiRepartitionAssignments1erComptageView,
    InventoryKpiRepartitionAssignments2eComptageView,
    InventoryKpiRepartitionAssignments3eComptageView,
    InventoryKpiRepartitionAssignmentsNiemeComptageView,
    InventoryKpiNombreEcartsView,
    InventoryKpiNombreJobsAvecEcartView,
    InventoryKpiNombreEmplacementsAvecEcartView,
    InventoryKpiNombreEcartsOuvertsView,
    InventoryKpiNombreEquipesView,
    InventoryKpiTauxTermine1erComptageParEquipeView,
    InventoryKpiTauxTermine2eComptageParEquipeView,
    InventoryKpiRepartition1erComptageParEquipeView,
    InventoryKpiRepartition2eComptageParEquipeView,
    InventoryKpiEquipesMultiEcartsView,
    InventoryKpiJobsAvecEcartParEquipeView,
    InventoryKpiNombreMagasinsView,
    InventoryKpiRepartitionMagasinsParStatutView,
    InventoryKpiNombreEcartsStockView,
    InventoryKpiNombreEcartsStockValidesView,
)

urlpatterns = [
    # ========================================
    # CONNECTIVITÉ PDA (heartbeat mobile → PostgreSQL)
    # ========================================
    path('devices/', include('apps.devices.urls_web')),

    # ========================================
    # URLs POUR LES INVENTAIRES
    # ========================================
    
    # Gestion des inventaires
    path('inventory/', InventoryListView.as_view(), name='inventory-list'),
    path('inventory/test-ordering/', InventoryOrderingTestView.as_view(), name='inventory-test-ordering'),
    path('inventory/create/', InventoryCreateView.as_view(), name='inventory-create'),
    path('inventory/<int:pk>/duplicate/', InventoryDuplicateView.as_view(), name='inventory-duplicate'),
    path('inventory/import/', InventoryImportView.as_view(), name='inventory-import'),
    path('inventory/<int:pk>/edit/', InventoryDetailView.as_view(), name='inventory-edit'),
    path('inventory/by-reference/<str:reference>/', InventoryDetailByReferenceView.as_view(), name='inventory-by-reference'),
    path('inventory/<int:pk>/update/', InventoryUpdateView.as_view(), name='inventory-update'),
    path('inventory/<int:pk>/delete/', InventoryDeleteView.as_view(), name='inventory-delete'),
    path('inventory/<int:pk>/launch/', InventoryLaunchView.as_view(), name='inventory-launch'),
    path('inventory/<int:pk>/cancel/', InventoryCancelView.as_view(), name='inventory-cancel'),
    path('inventory/<int:pk>/complete/', InventoryCompleteView.as_view(), name='inventory-complete'),
    path('inventory/<int:pk>/close/', InventoryCloseView.as_view(), name='inventory-close'),
    path('inventory/<int:pk>/detail/', InventoryTeamView.as_view(), name='inventory-detail'),
    
    # Endpoints séparés pour les détails d'inventaire
    path('inventory/<int:pk>/basic/', InventoryBasicInfoView.as_view(), name='inventory-basic'),
    path('inventory/<int:pk>/account/', InventoryAccountView.as_view(), name='inventory-account'),
    path('inventory/<int:pk>/warehouses/', InventoryWarehousesDetailView.as_view(), name='inventory-warehouses-list'),
    path('inventory/<int:pk>/countings/', InventoryCountingsView.as_view(), name='inventory-countings'),
    path('inventory/<int:pk>/team/', InventoryTeamDetailView.as_view(), name='inventory-team-detail'),
    path('inventory/<int:pk>/resources/', InventoryResourcesDetailView.as_view(), name='inventory-resources-detail'),
    
    # Statistiques et données des inventaires
    path('inventory/<int:inventory_id>/warehouse-stats/', InventoryWarehouseStatsView.as_view(), name='inventory-warehouse-stats'),
    path('inventory/<int:inventory_id>/warehouses/<int:warehouse_id>/results/', InventoryResultByWarehouseView.as_view(), name='inventory-warehouse-results'),
    path('inventory/<int:inventory_id>/warehouses/<int:warehouse_id>/results/export/', InventoryResultExportExcelView.as_view(), name='inventory-warehouse-results-export'),
    path('inventory/<int:inventory_id>/warehouses/<int:warehouse_id>/monitoring/', ZoneMonitoringByInventoryAndWarehouseView.as_view(), name='inventory-warehouse-monitoring'),
    path('inventory/<int:inventory_id>/warehouses/<int:warehouse_id>/global-monitoring/', GlobalMonitoringByInventoryAndWarehouseView.as_view(), name='inventory-warehouse-global-monitoring'),

    # ========================================
    # URLs KPI MAGASIN (catalogue)
    # Préfixe : inventory/<inventory_id>/warehouses/<warehouse_id>/kpis/
    # ========================================

    # KPI — Volume magasin (A01–A03)
    path(
        'inventory/<int:inventory_id>/warehouses/<int:warehouse_id>/kpis/nombre-jobs-total/',
        KpiNombreJobsTotalView.as_view(),
        name='kpi-nombre-jobs-total',
    ),
    path(
        'inventory/<int:inventory_id>/warehouses/<int:warehouse_id>/kpis/nombre-jobs-affectes/',
        KpiNombreJobsAffectesView.as_view(),
        name='kpi-nombre-jobs-affectes',
    ),
    path(
        'inventory/<int:inventory_id>/warehouses/<int:warehouse_id>/kpis/nombre-emplacements-couverts/',
        KpiNombreEmplacementsCouvertsView.as_view(),
        name='kpi-nombre-emplacements-couverts',
    ),

    # KPI — Taux jobs terminés par comptage (B01–B02)
    path(
        'inventory/<int:inventory_id>/warehouses/<int:warehouse_id>/kpis/taux-jobs-termines-1er-comptage/',
        KpiTauxJobsTermines1erComptageView.as_view(),
        name='kpi-taux-jobs-termines-1er-comptage',
    ),
    path(
        'inventory/<int:inventory_id>/warehouses/<int:warehouse_id>/kpis/taux-jobs-termines-2e-comptage/',
        KpiTauxJobsTermines2eComptageView.as_view(),
        name='kpi-taux-jobs-termines-2e-comptage',
    ),

    # KPI — Répartition assignments par ordre de comptage (C01–C04)
    path(
        'inventory/<int:inventory_id>/warehouses/<int:warehouse_id>/kpis/repartition-assignments-1er-comptage/',
        KpiRepartitionAssignments1erComptageView.as_view(),
        name='kpi-repartition-assignments-1er-comptage',
    ),
    path(
        'inventory/<int:inventory_id>/warehouses/<int:warehouse_id>/kpis/repartition-assignments-2e-comptage/',
        KpiRepartitionAssignments2eComptageView.as_view(),
        name='kpi-repartition-assignments-2e-comptage',
    ),
    path(
        'inventory/<int:inventory_id>/warehouses/<int:warehouse_id>/kpis/repartition-assignments-3e-comptage/',
        KpiRepartitionAssignments3eComptageView.as_view(),
        name='kpi-repartition-assignments-3e-comptage',
    ),
    path(
        'inventory/<int:inventory_id>/warehouses/<int:warehouse_id>/kpis/repartition-assignments-nieme-comptage/',
        KpiRepartitionAssignmentsNiemeComptageView.as_view(),
        name='kpi-repartition-assignments-nieme-comptage',
    ),

    # KPI — Écarts (D01–D04)
    path(
        'inventory/<int:inventory_id>/warehouses/<int:warehouse_id>/kpis/nombre-ecarts/',
        KpiNombreEcartsView.as_view(),
        name='kpi-nombre-ecarts',
    ),
    path(
        'inventory/<int:inventory_id>/warehouses/<int:warehouse_id>/kpis/nombre-jobs-avec-ecart/',
        KpiNombreJobsAvecEcartView.as_view(),
        name='kpi-nombre-jobs-avec-ecart',
    ),
    path(
        'inventory/<int:inventory_id>/warehouses/<int:warehouse_id>/kpis/nombre-emplacements-avec-ecart/',
        KpiNombreEmplacementsAvecEcartView.as_view(),
        name='kpi-nombre-emplacements-avec-ecart',
    ),
    path(
        'inventory/<int:inventory_id>/warehouses/<int:warehouse_id>/kpis/nombre-ecarts-ouverts/',
        KpiNombreEcartsOuvertsView.as_view(),
        name='kpi-nombre-ecarts-ouverts',
    ),

    # KPI — Équipes (T01–T07)
    path(
        'inventory/<int:inventory_id>/warehouses/<int:warehouse_id>/kpis/nombre-equipes/',
        KpiNombreEquipesView.as_view(),
        name='kpi-nombre-equipes',
    ),
    path(
        'inventory/<int:inventory_id>/warehouses/<int:warehouse_id>/kpis/taux-termine-1er-comptage-par-equipe/',
        KpiTauxTermine1erComptageParEquipeView.as_view(),
        name='kpi-taux-termine-1er-comptage-par-equipe',
    ),
    path(
        'inventory/<int:inventory_id>/warehouses/<int:warehouse_id>/kpis/taux-termine-2e-comptage-par-equipe/',
        KpiTauxTermine2eComptageParEquipeView.as_view(),
        name='kpi-taux-termine-2e-comptage-par-equipe',
    ),
    path(
        'inventory/<int:inventory_id>/warehouses/<int:warehouse_id>/kpis/repartition-1er-comptage-par-equipe/',
        KpiRepartition1erComptageParEquipeView.as_view(),
        name='kpi-repartition-1er-comptage-par-equipe',
    ),
    path(
        'inventory/<int:inventory_id>/warehouses/<int:warehouse_id>/kpis/repartition-2e-comptage-par-equipe/',
        KpiRepartition2eComptageParEquipeView.as_view(),
        name='kpi-repartition-2e-comptage-par-equipe',
    ),
    path(
        'inventory/<int:inventory_id>/warehouses/<int:warehouse_id>/kpis/equipes-multi-ecarts/',
        KpiEquipesMultiEcartsView.as_view(),
        name='kpi-equipes-multi-ecarts',
    ),
    path(
        'inventory/<int:inventory_id>/warehouses/<int:warehouse_id>/kpis/jobs-avec-ecart-par-equipe/',
        KpiJobsAvecEcartParEquipeView.as_view(),
        name='kpi-jobs-avec-ecart-par-equipe',
    ),

    # ========================================
    # URLs KPI INVENTAIRE (tous magasins)
    # Préfixe : inventory/<inventory_id>/kpis/
    # ========================================
    path(
        'inventory/<int:inventory_id>/kpis/nombre-jobs-total/',
        InventoryKpiNombreJobsTotalView.as_view(),
        name='inv-kpi-nombre-jobs-total',
    ),
    path(
        'inventory/<int:inventory_id>/kpis/nombre-jobs-affectes/',
        InventoryKpiNombreJobsAffectesView.as_view(),
        name='inv-kpi-nombre-jobs-affectes',
    ),
    path(
        'inventory/<int:inventory_id>/kpis/nombre-emplacements-couverts/',
        InventoryKpiNombreEmplacementsCouvertsView.as_view(),
        name='inv-kpi-nombre-emplacements-couverts',
    ),
    path(
        'inventory/<int:inventory_id>/kpis/taux-jobs-termines-1er-comptage/',
        InventoryKpiTauxJobsTermines1erComptageView.as_view(),
        name='inv-kpi-taux-jobs-termines-1er-comptage',
    ),
    path(
        'inventory/<int:inventory_id>/kpis/taux-jobs-termines-2e-comptage/',
        InventoryKpiTauxJobsTermines2eComptageView.as_view(),
        name='inv-kpi-taux-jobs-termines-2e-comptage',
    ),
    path(
        'inventory/<int:inventory_id>/kpis/repartition-assignments-1er-comptage/',
        InventoryKpiRepartitionAssignments1erComptageView.as_view(),
        name='inv-kpi-repartition-assignments-1er-comptage',
    ),
    path(
        'inventory/<int:inventory_id>/kpis/repartition-assignments-2e-comptage/',
        InventoryKpiRepartitionAssignments2eComptageView.as_view(),
        name='inv-kpi-repartition-assignments-2e-comptage',
    ),
    path(
        'inventory/<int:inventory_id>/kpis/repartition-assignments-3e-comptage/',
        InventoryKpiRepartitionAssignments3eComptageView.as_view(),
        name='inv-kpi-repartition-assignments-3e-comptage',
    ),
    path(
        'inventory/<int:inventory_id>/kpis/repartition-assignments-nieme-comptage/',
        InventoryKpiRepartitionAssignmentsNiemeComptageView.as_view(),
        name='inv-kpi-repartition-assignments-nieme-comptage',
    ),
    path(
        'inventory/<int:inventory_id>/kpis/nombre-ecarts/',
        InventoryKpiNombreEcartsView.as_view(),
        name='inv-kpi-nombre-ecarts',
    ),
    path(
        'inventory/<int:inventory_id>/kpis/nombre-jobs-avec-ecart/',
        InventoryKpiNombreJobsAvecEcartView.as_view(),
        name='inv-kpi-nombre-jobs-avec-ecart',
    ),
    path(
        'inventory/<int:inventory_id>/kpis/nombre-emplacements-avec-ecart/',
        InventoryKpiNombreEmplacementsAvecEcartView.as_view(),
        name='inv-kpi-nombre-emplacements-avec-ecart',
    ),
    path(
        'inventory/<int:inventory_id>/kpis/nombre-ecarts-ouverts/',
        InventoryKpiNombreEcartsOuvertsView.as_view(),
        name='inv-kpi-nombre-ecarts-ouverts',
    ),
    path(
        'inventory/<int:inventory_id>/kpis/nombre-equipes/',
        InventoryKpiNombreEquipesView.as_view(),
        name='inv-kpi-nombre-equipes',
    ),
    path(
        'inventory/<int:inventory_id>/kpis/taux-termine-1er-comptage-par-equipe/',
        InventoryKpiTauxTermine1erComptageParEquipeView.as_view(),
        name='inv-kpi-taux-termine-1er-comptage-par-equipe',
    ),
    path(
        'inventory/<int:inventory_id>/kpis/taux-termine-2e-comptage-par-equipe/',
        InventoryKpiTauxTermine2eComptageParEquipeView.as_view(),
        name='inv-kpi-taux-termine-2e-comptage-par-equipe',
    ),
    path(
        'inventory/<int:inventory_id>/kpis/repartition-1er-comptage-par-equipe/',
        InventoryKpiRepartition1erComptageParEquipeView.as_view(),
        name='inv-kpi-repartition-1er-comptage-par-equipe',
    ),
    path(
        'inventory/<int:inventory_id>/kpis/repartition-2e-comptage-par-equipe/',
        InventoryKpiRepartition2eComptageParEquipeView.as_view(),
        name='inv-kpi-repartition-2e-comptage-par-equipe',
    ),
    path(
        'inventory/<int:inventory_id>/kpis/equipes-multi-ecarts/',
        InventoryKpiEquipesMultiEcartsView.as_view(),
        name='inv-kpi-equipes-multi-ecarts',
    ),
    path(
        'inventory/<int:inventory_id>/kpis/jobs-avec-ecart-par-equipe/',
        InventoryKpiJobsAvecEcartParEquipeView.as_view(),
        name='inv-kpi-jobs-avec-ecart-par-equipe',
    ),
    path(
        'inventory/<int:inventory_id>/kpis/nombre-magasins/',
        InventoryKpiNombreMagasinsView.as_view(),
        name='inv-kpi-nombre-magasins',
    ),
    path(
        'inventory/<int:inventory_id>/kpis/repartition-magasins-par-statut/',
        InventoryKpiRepartitionMagasinsParStatutView.as_view(),
        name='inv-kpi-repartition-magasins-par-statut',
    ),
    path(
        'inventory/<int:inventory_id>/kpis/nombre-ecarts-stock/',
        InventoryKpiNombreEcartsStockView.as_view(),
        name='inv-kpi-nombre-ecarts-stock',
    ),
    path(
        'inventory/<int:inventory_id>/kpis/nombre-ecarts-stock-valides/',
        InventoryKpiNombreEcartsStockValidesView.as_view(),
        name='inv-kpi-nombre-ecarts-stock-valides',
    ),



    # ========================================

    path('inventory/<int:inventory_id>/warehouses/<int:warehouse_id>/stocks/import/', StockImportView.as_view(), name='stock-import'),
    # Saisie manuelle d'un comptage (fichier Excel exporté par le PDA)
    path('inventory/<int:inventory_id>/manual-counting/jobs/', ManualCountingJobsView.as_view(), name='manual-counting-jobs'),
    path('inventory/<int:inventory_id>/manual-counting/assignments/<int:assignment_id>/', ManualCountingAssignmentView.as_view(), name='manual-counting-assignment'),
    path('inventory/<int:inventory_id>/manual-counting/assignments/<int:assignment_id>/import/', ManualCountingImportView.as_view(), name='manual-counting-import'),
    path('inventory/<int:inventory_id>/manual-counting/assignments/<int:assignment_id>/terminate-locations/', ManualCountingTerminateLocationsView.as_view(), name='manual-counting-terminate-locations'),
    path('inventory/<int:inventory_id>/manual-counting/assignments/<int:assignment_id>/close/', ManualCountingCloseView.as_view(), name='manual-counting-close'),
    path('manual-counting/personnes/', ManualCountingPersonnesView.as_view(), name='manual-counting-personnes'),
    path(
        'inventory/<int:inventory_id>/warehouses/<int:warehouse_id>/stocks/import/latest/',
        StockImportLatestView.as_view(),
        name='stock-import-latest',
    ),
    path(
        'inventory/<int:inventory_id>/warehouses/<int:warehouse_id>/stock-gaps/',
        StockGapListView.as_view(),
        name='stock-gaps',
    ),
    path(
        'inventory/<int:inventory_id>/warehouses/<int:warehouse_id>/ecarts-stock/sync/',
        EcartStockTheoriqueSyncView.as_view(),
        name='ecarts-stock-sync',
    ),
    path(
        'inventory/<int:inventory_id>/warehouses/<int:warehouse_id>/ecarts-stock/',
        EcartStockTheoriqueListView.as_view(),
        name='ecarts-stock-list',
    ),
    path(
        'inventory/<int:inventory_id>/warehouse/<int:warehouse_id>/analyse/export/excel/',
        EcartAnalyseExcelExportView.as_view(),
        name='ecart-analyse-export-excel',
    ),
    path(
        'inventory/<int:inventory_id>/warehouse/<int:warehouse_id>/analyse/export/pdf/',
        EcartAnalysePdfExportView.as_view(),
        name='ecart-analyse-export-pdf',
    ),
    path(
        'ecarts-stock/<int:ecart_id>/',
        EcartStockTheoriqueUpdateView.as_view(),
        name='ecarts-stock-update',
    ),
    path(
        'ecarts-stock/valider/',
        EcartStockTheoriqueValiderSelectionView.as_view(),
        name='ecarts-stock-valider-selection',
    ),
    path(
        'ecarts-stock/<int:ecart_id>/valider/',
        EcartStockTheoriqueValiderView.as_view(),
        name='ecarts-stock-valider',
    ),
    path('inventory/<int:inventory_id>/location-jobs/import/', InventoryLocationJobImportView.as_view(), name='inventory-location-job-import'),
    path('inventory/<int:inventory_id>/location-jobs/import-async/', InventoryLocationJobImportSyncView.as_view(), name='inventory-location-job-import-sync'),
    path('inventory/location-jobs/import/<int:inventaire_id>/status/', InventoryLocationJobImportStatusView.as_view(), name='inventory-location-job-import-status'),
    path('inventory/planning/<int:inventory_id>/warehouses/', InventoryWarehousesView.as_view(), name='inventory-warehouses'),
    path('inventory/account/<int:account_id>/warehouses/', AccountWarehousesView.as_view(), name='account-warehouses'),
    
    # ========================================
    # URLs POUR LE LANCEMENT DE WAREHOUSE (SETTING)
    # ========================================
    
    path(
        'inventory/<int:inventory_id>/warehouse/<int:warehouse_id>/setting-status/',
        SettingStatusDetailView.as_view(),
        name='setting-status-detail',
    ),
    path('inventory/<int:inventory_id>/warehouse/<int:warehouse_id>/launch/', SettingLaunchView.as_view(), name='setting-launch'),
    path(
        'inventory/<int:inventory_id>/warehouses/launch/',
        SettingMultiLaunchView.as_view(),
        name='setting-multi-launch',
    ),
    path('inventory/<int:inventory_id>/warehouse/<int:warehouse_id>/cancel-launch/', SettingCancelLaunchView.as_view(), name='setting-cancel-launch'),
    path(
        'inventory/<int:inventory_id>/warehouse/<int:warehouse_id>/termine/',
        SettingTermineView.as_view(),
        name='setting-termine',
    ),
    path(
        'inventory/<int:inventory_id>/warehouses/termine/',
        SettingMultiTermineView.as_view(),
        name='setting-multi-termine',
    ),
    path(
        'inventory/<int:inventory_id>/warehouse/<int:warehouse_id>/analyser/',
        SettingAnalyserView.as_view(),
        name='setting-analyser',
    ),
    path('inventory/<int:inventory_id>/warehouse/<int:warehouse_id>/close/', SettingCloseView.as_view(), name='setting-close'),
    
    # ========================================
    # URLs POUR LES JOBS
    # ========================================
    
    # Création et gestion des jobs
    path('inventory/planning/<int:inventory_id>/warehouse/<int:warehouse_id>/jobs/create/', JobCreateAPIView.as_view(), name='inventory-jobs-create'),
    path('inventory/<int:warehouse_id>/pending-jobs/', PendingJobsReferencesView.as_view(), name='pending-jobs-references'),
    path('inventory/<int:inventory_id>/warehouse/<int:warehouse_id>/jobs/', WarehouseJobsView.as_view(), name='warehouse-jobs'),
    
    # Actions sur les jobs
    path('jobs/validate/', JobValidateView.as_view(), name='jobs-validate'),
    path('jobs/delete/', JobDeleteView.as_view(), name='job-delete'),
    path('jobs/ready/', JobReadyView.as_view(), name='jobs-ready'),
    path('inventory/<int:inventory_id>/warehouse/<int:warehouse_id>/jobs/validate-all/', JobAutoValidateView.as_view(), name='jobs-validate-all'),
    path('inventory/<int:inventory_id>/warehouse/<int:warehouse_id>/jobs/set-ready/', JobAutoSetReadyView.as_view(), name='jobs-auto-set-ready'),
    path('jobs/cancel/', JobCancelView.as_view(), name='jobs-cancel'),
    path(
        'jobs/magasin/force-complete/',
        MagasinJobsForceCompleteView.as_view(),
        name='jobs-magasin-force-complete',
    ),
    path('jobs/reset-assignments/', JobResetAssignmentsView.as_view(), name='job-reset-assignments'),
    path('jobs/launch-counting/', CountingLaunchView.as_view(), name='job-launch-counting'),
    
    # Gestion des emplacements des jobs
    path('jobs/<int:job_id>/remove-emplacements/', JobRemoveEmplacementsView.as_view(), name='job-remove-emplacements'),
    path('jobs/<int:job_id>/add-emplacements/', JobAddEmplacementsView.as_view(), name='job-add-emplacements'),
    
    # Consultation des jobs
    path('jobs/list/', JobListWithLocationsView.as_view(), name='jobs-list-with-locations'),
    path('jobs/valid/warehouse/<int:warehouse_id>/inventory/<int:inventory_id>/', JobFullDetailListView.as_view(), name='valid-jobs-by-warehouse-inventory'),
    path('jobs/pending/', JobPendingListView.as_view(), name='jobs-pending'),
    path('warehouse/<int:warehouse_id>/counting/<int:counting_order>/jobs/', JobsWithAssignmentsByWarehouseAndCountingView.as_view(), name='jobs-with-assignments-by-warehouse-counting'),
    path('jobs/<int:job_id>/counting/<int:counting_order>/details/', JobDetailsByJobAndCountingView.as_view(), name='job-details-by-job-and-counting'),
    # Récupération des jobs avec écarts entre 1er et 2ème comptage (suivi agrégé)
    path(
        'inventory/<int:inventory_id>/warehouse/<int:warehouse_id>/jobs/discrepancies/',
        JobDiscrepancyView.as_view(),
        name='job-discrepancies',
    ),
    path(
        'inventory/<int:inventory_id>/warehouse/<int:warehouse_id>/teams-tracking/',
        TeamTrackingView.as_view(),
        name='team-tracking',
    ),
    path(
        'inventory/<int:inventory_id>/warehouse/<int:warehouse_id>/jobs/locations-pivot/',
        JobLocationStatusPivotView.as_view(),
        name='job-locations-pivot',
    ),
    # Récupération des jobs avec écarts de comptage non résolus, groupés par comptage
    path(
        'inventory/<int:inventory_id>/warehouse/<int:warehouse_id>/jobs/discrepancies-by-counting/',
        JobsWithUnresolvedDiscrepanciesByCountingView.as_view(),
        name='jobs-discrepancies-by-counting',
    ),
    # Export des jobs prêts
    path('inventory/<int:inventory_id>/warehouse/<int:warehouse_id>/jobs/export/', JobExportView.as_view(), name='job-export'),
    
    # ========================================
    # URLs POUR L'AFFECTATION DES JOBS
    # ========================================
    
    path('inventory/<int:inventory_id>/assign-jobs/', AssignJobsToCountingView.as_view(), name='assign-jobs-to-counting'),
    path('inventory/<int:inventory_id>/auto-assign-jobs-from-location-jobs/', AutoAssignJobsFromInventoryLocationJobView.as_view(), name='auto-assign-jobs-from-location-jobs'),
    path('inventory/session/<int:session_id>/assignments/', SessionAssignmentsView.as_view(), name='session-assignments'),
    path('inventory/assign-jobs-both-countings/', AssignJobsToBothCountingsView.as_view(), name='assign-jobs-both-countings'),
    # URL pour remettre un assignment en statut ENTAME
    path('inventory/assignments/<int:assignment_id>/reopen/', AssignmentReopenView.as_view(), name='assignment-reopen'),
    # URL pour remettre un assignment en ENTAME et des emplacements en EN ATTENTE
    path('inventory/assignments/<int:assignment_id>/reopen-with-locations/', AssignmentReopenWithLocationsView.as_view(), name='assignment-reopen-with-locations'),
    path('inventory/assign-jobs-manual/', JobReassignmentView.as_view(), name='assign-jobs-manual'),
    # URL pour transférer les jobs par comptage
    path('jobs/transfer/', JobTransferView.as_view(), name='job-transfer'),
    # URL pour transférer tous les jobs d'un inventaire et entrepôt spécifiques
    path('inventory/<int:inventory_id>/warehouse/<int:warehouse_id>/jobs/transfer-all/', JobTransferAllView.as_view(), name='job-transfer-all'),
    # URL pour mettre les jobs en saisie manuelle
    path('jobs/manual-entry/', JobManualEntryView.as_view(), name='job-manual-entry'),
    
    # URLs pour l'avancement des emplacements par job et par counting
    path('jobs/<int:job_id>/progress-by-counting/', JobProgressByCountingView.as_view(), name='job-progress-by-counting'),
    path('inventory/<int:inventory_id>/progress-by-counting/', InventoryProgressByCountingView.as_view(), name='inventory-progress-by-counting'),
    
    # ========================================
    # URL POUR LE SUIVI DES COMPTAGES
    # ========================================
    
    # API pour le suivi d'un inventaire regroupé par comptages avec jobs et emplacements
    path('inventory/<int:inventory_id>/counting-tracking/', InventoryCountingTrackingView.as_view(), name='inventory-counting-tracking'),
    # API DataTable pour récupérer les JobDetail avec Assignment (filtres: warehouse_id, inventory_id, counting_order)
    path('job-details/tracking/', JobDetailTrackingView.as_view(), name='job-detail-tracking'),
    
    # ========================================
    # URL POUR LA GENERATION DE PDF
    # ========================================
    
    # API pour generer le PDF des jobs d'inventaire (tous les comptages)
    path('inventory/<int:inventory_id>/jobs/pdf/', InventoryJobsPdfView.as_view(), name='inventory-jobs-pdf'),
    # API pour lancer la génération PDF en asynchrone (sans Celery)
    path('inventory/<int:inventory_id>/jobs/pdf/async/', InventoryJobsPdfAsyncStartView.as_view(), name='inventory-jobs-pdf-async'),
    # API pour générer en asynchrone les PDFs des jobs TERMINE non imprimés par inventaire/entrepôt
    path('inventory/<int:inventory_id>/warehouse/<int:warehouse_id>/jobs/pdf/finished-assignments/async/', InventoryWarehouseFinishedAssignmentsPdfAsyncStartView.as_view(), name='inventory-warehouse-finished-assignments-pdf-async'),
    # API pour generer le PDF d'un job/assignment/equipe specifique
    path('jobs/<int:job_id>/assignments/<int:assignment_id>/pdf/', JobAssignmentPdfView.as_view(), name='job-assignment-pdf'),
    # API pour lancer la génération PDF job/assignment en asynchrone (sans Celery)
    path('jobs/<int:job_id>/assignments/<int:assignment_id>/pdf/async/', JobAssignmentPdfAsyncStartView.as_view(), name='job-assignment-pdf-async'),
    # API pour suivre le statut et récupérer l'URL du PDF généré
    path('pdf-tasks/<uuid:task_id>/', PdfTaskStatusView.as_view(), name='pdf-task-status'),
    # API pour lister les PDFs générés après clôture d'assignments
    path('assignments/pdfs/generated/', AssignmentGeneratedPdfListView.as_view(), name='assignment-generated-pdf-list'),
    
    # ======================================== 
    # URL POUR L'EXPORT EXCEL CONSOLIDE
    # ========================================
    
    # API pour exporter un fichier Excel consolidé par article et par magasin
    path(
        'inventory/<int:inventory_id>/warehouse/<int:warehouse_id>/'
        'articles-consolides/export/',
        ConsolidatedArticleExcelExportView.as_view(),
        name='inventory-articles-consolides-export',
    ),
    
    # ========================================
    # URLs POUR L'AFFECTATION DES RESSOURCES AUX JOBS
    # ========================================
    
    path('inventory/assign-resources/', AssignResourcesToJobsView.as_view(), name='assign-resources-to-jobs'),
    path('jobs/<int:job_id>/resources/', JobResourcesView.as_view(), name='get-job-resources'),
    path('jobs/<int:job_id>/remove-resources/', RemoveResourcesFromJobView.as_view(), name='remove-resources-from-job'),
    
    # ========================================
    # URLs POUR L'AFFECTATION DES RESSOURCES AUX INVENTAIRES
    # ========================================
    
    path('inventory/<int:inventory_id>/assign-resources-inventory/', AssignResourcesToInventoryView.as_view(), name='assign-resources-to-inventory'),
    path('inventory/<int:inventory_id>/resources/', InventoryResourcesView.as_view(), name='get-inventory-resources'),
    
    # ========================================
    # URLs POUR LES ECARTS DE COMPTAGE
    # ========================================

    # API pour modifier le résultat final d'un EcartComptage (nécessite au moins 2 séquences)
    path(
        'ecarts-comptage/<int:ecart_id>/final-result/',
        EcartComptageUpdateFinalResultView.as_view(),
        name='ecart-comptage-update-final-result',
    ),
    # API pour marquer un EcartComptage comme résolu (nécessite au moins 2 séquences et un résultat final)
    path(
        'ecarts-comptage/<int:ecart_id>/resolve/',
        EcartComptageResolveView.as_view(),
        name='ecart-comptage-resolve',
    ),
    # API pour marquer comme résolus les EcartComptage d'un inventaire qui ont un final_result
    path(
        'ecarts-comptage/bulk-resolve/<int:inventory_id>/warehouse/<int:warehouse_id>/',
        EcartComptageBulkResolveView.as_view(),
        name='ecart-comptage-bulk-resolve',
    ),
]
