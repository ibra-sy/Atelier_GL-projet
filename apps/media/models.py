"""
Secure media/document models
"""
from __future__ import annotations

from django.conf import settings
from django.core.exceptions import ValidationError, PermissionDenied
from django.db import models
from django.utils import timezone

from apps.projects.models import Project


def project_document_upload_to(instance: "ProjectDocument", filename: str) -> str:
    """
    Store documents under project-specific directory.
    Example: project_12/documents/2025/03/filename.pdf
    """
    return f"projects/{instance.project_id}/documents/{timezone.now():%Y/%m}/{filename}"


class ProjectDocument(models.Model):
    """
    High-level document attached to a project (plan, contrat, rapport, etc.).
    Content is stored via versions for basic versioning.
    """

    TYPE_PLAN = "plan"
    TYPE_CONTRACT = "contract"
    TYPE_REPORT = "report"
    TYPE_OTHER = "other"

    TYPE_CHOICES = [
        (TYPE_PLAN, "Plan"),
        (TYPE_CONTRACT, "Contrat"),
        (TYPE_REPORT, "Rapport"),
        (TYPE_OTHER, "Autre"),
    ]

    project = models.ForeignKey(
        Project, on_delete=models.CASCADE, related_name="documents"
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_documents",
    )
    type = models.CharField(max_length=50, choices=TYPE_CHOICES, default=TYPE_OTHER)
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    is_secure = models.BooleanField(
        default=True,
        help_text="Empêche le téléchargement si l'utilisateur n'est pas lié au projet.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "project_documents"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["project", "type"]),
        ]

    def __str__(self) -> str:  # pragma: no cover - trivial
        return f"{self.project_id} - {self.title}"

    def check_access(self, user) -> None:
        """
        Basic access control:
        - admin: always allowed
        - client/commercial: must be linked to the project
        """
        from apps.projects.models import Project  # local import to avoid cycles

        if not self.is_secure:
            return

        if not user or not user.is_authenticated:
            raise PermissionDenied("Authentification requise.")

        if getattr(user, "is_admin", None) and user.is_admin():
            return

        try:
            project: Project = self.project
        except Project.DoesNotExist:  # pragma: no cover - safety
            raise PermissionDenied("Projet introuvable.")

        if project.client_id != user.id and project.commercial_id != user.id:
            raise PermissionDenied("Accès refusé à ce document.")


class ProjectDocumentVersion(models.Model):
    """
    Physical file + metadata for a project document.
    Each update creates a new version.
    Antivirus scan is expected to run before marking as safe.
    """

    document = models.ForeignKey(
        ProjectDocument, on_delete=models.CASCADE, related_name="versions"
    )
    file = models.FileField(upload_to=project_document_upload_to)
    version = models.PositiveIntegerField(default=1)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="uploaded_document_versions",
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)
    size_bytes = models.PositiveBigIntegerField(default=0)
    mime_type = models.CharField(max_length=100, blank=True)
    is_safe = models.BooleanField(
        default=False,
        help_text="Deviendra True uniquement après validation antivirus.",
    )
    antivirus_checked_at = models.DateTimeField(null=True, blank=True)
    antivirus_engine = models.CharField(max_length=100, blank=True)
    antivirus_signature = models.CharField(max_length=255, blank=True)

    class Meta:
        db_table = "project_document_versions"
        ordering = ["-uploaded_at"]
        unique_together = ("document", "version")

    def __str__(self) -> str:  # pragma: no cover - trivial
        return f"{self.document_id} v{self.version}"

    def clean(self) -> None:
        # Basic size and type validation using global settings
        from django.conf import settings as dj_settings

        if self.file and hasattr(self.file, "size"):
            max_size = getattr(dj_settings, "FILE_UPLOAD_MAX_MEMORY_SIZE", 10 * 1024 * 1024)
            if self.file.size > max_size:
                raise ValidationError("Fichier trop volumineux.")

    def mark_as_safe(
        self,
        engine: str | None = None,
        signature: str | None = None,
        commit: bool = True,
    ) -> None:
        """Called by antivirus service after scan."""
        self.is_safe = True
        self.antivirus_checked_at = timezone.now()
        if engine:
            self.antivirus_engine = engine
        if signature:
            self.antivirus_signature = signature
        if commit:
            self.save(update_fields=["is_safe", "antivirus_checked_at", "antivirus_engine", "antivirus_signature"])


