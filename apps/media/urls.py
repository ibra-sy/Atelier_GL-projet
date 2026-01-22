from django.urls import path, include
from rest_framework.routers import DefaultRouter

from apps.media.views import ProjectDocumentViewSet, ProjectDocumentVersionViewSet

router = DefaultRouter()
router.register(r"documents", ProjectDocumentViewSet, basename="project-document")
router.register(r"document-versions", ProjectDocumentVersionViewSet, basename="project-document-version")

urlpatterns = [
    path("", include(router.urls)),
]


