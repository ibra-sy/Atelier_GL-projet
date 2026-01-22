"""
Views for secure project documents
"""
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.media.models import ProjectDocument, ProjectDocumentVersion
from apps.media.serializers import (
    ProjectDocumentSerializer,
    ProjectDocumentVersionSerializer,
    ProjectDocumentUploadSerializer,
)
from apps.projects.models import Project
from rest_framework.permissions import SAFE_METHODS


class ProjectDocumentViewSet(viewsets.ModelViewSet):
    """
    CRUD sur les documents de projet, avec contrôle d'accès simple :
    - admin : accès complet
    - client/commercial : seulement pour les projets auxquels ils appartiennent
    """

    serializer_class = ProjectDocumentSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        qs = ProjectDocument.objects.select_related("project", "created_by")
        if hasattr(user, "is_admin") and user.is_admin():
            return qs
        # Filtre par appartenance au projet
        return qs.filter(project__client=user) | qs.filter(
            project__commercial=user
        )

    @action(detail=True, methods=["get"], url_path="versions")
    def versions(self, request, pk=None):
        document = self.get_object()
        document.check_access(request.user)
        versions = document.versions.all()
        serializer = ProjectDocumentVersionSerializer(
            versions, many=True, context={"request": request}
        )
        return Response(serializer.data)

    @action(detail=True, methods=["post"], url_path="upload")
    def upload_version(self, request, pk=None):
        document = self.get_object()
        serializer = ProjectDocumentUploadSerializer(
            data=request.data,
            context={"request": request, "document": document},
        )
        serializer.is_valid(raise_exception=True)
        version = serializer.save()
        return Response(
            ProjectDocumentVersionSerializer(
                version, context={"request": request}
            ).data,
            status=status.HTTP_201_CREATED,
        )


class ProjectDocumentVersionViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Lecture seule des versions (liste filtrée par projet/utilisateur).
    Téléchargement géré par la FileField standard (MEDIA_URL).
    """

    serializer_class = ProjectDocumentVersionSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        qs = ProjectDocumentVersion.objects.select_related("document", "document__project")
        if hasattr(user, "is_admin") and user.is_admin():
            return qs
        return qs.filter(
            document__project__client=user
        ) | qs.filter(document__project__commercial=user)


