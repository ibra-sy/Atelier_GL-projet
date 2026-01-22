"""
Projects URLs
"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from apps.projects import views

router = DefaultRouter()
router.register(r'', views.ProjectViewSet, basename='project')
router.register(r'phases', views.PhaseViewSet, basename='phase')

urlpatterns = [
    # Route explicite pour l'action complete des phases (doit être avant le router)
    path('phases/<int:pk>/complete/', views.PhaseViewSet.as_view({'post': 'complete'}), name='phase-complete'),
    path('', include(router.urls)),
    path('<int:project_id>/phases/', views.PhaseListView.as_view({'get': 'list'}), name='project-phases'),
    path('<int:project_id>/media/', views.ProjectMediaView.as_view({'get': 'list', 'post': 'create'}), name='project-media'),
    path('<int:project_id>/materials/', views.ProjectMaterialsView.as_view({'get': 'list'}), name='project-materials'),
    path('<int:project_id>/materials/validate/', views.ValidateMaterialsView.as_view({'post': 'create'}), name='validate-materials'),
    path('<int:project_id>/materials/validated/', views.ValidateMaterialsView.as_view({'get': 'validated'}), name='validated-materials'),
    path('<int:project_id>/materials/proposed/', views.ValidateMaterialsView.as_view({'get': 'proposed'}), name='proposed-materials'),
    path('<int:project_id>/materials/accept-or-reject/', views.ValidateMaterialsView.as_view({'post': 'accept_or_reject'}), name='accept-or-reject-materials'),
    path('<int:project_id>/materials/propose/', views.ProposeMaterialsView.as_view({'post': 'create'}), name='propose-materials'),
    path('<int:project_id>/payments/', views.ProjectPaymentsView.as_view({'get': 'list'}), name='project-payments'),
    path('<int:project_id>/payments/materials/', views.CreateMaterialPaymentView.as_view({'post': 'create'}), name='create-material-payment'),
    path('<int:project_id>/reports/', views.ProjectReportsView.as_view({'get': 'list', 'post': 'create'}), name='project-reports'),
    path('<int:project_id>/next-payment-date/', views.NextPaymentDateView.as_view({'get': 'retrieve'}), name='next-payment-date'),
]

