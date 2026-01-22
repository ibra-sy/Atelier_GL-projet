"""
Advanced Celery tasks for media/documents housekeeping
"""
from __future__ import annotations

import os
from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.utils import timezone

from apps.media.models import ProjectDocumentVersion


@shared_task
def cleanup_orphan_files():
    """
    Delete files on disk that no longer have a corresponding DB entry.
    This is defensive: in normal operation, Django deletes files with the model.
    """
    media_root = getattr(settings, "MEDIA_ROOT", None)
    if not media_root:
        return

    # Collect all known paths from DB
    known_paths = set(
        ProjectDocumentVersion.objects.exclude(file="").values_list(
            "file", flat=True
        )
    )
    known_full_paths = {os.path.join(media_root, p) for p in known_paths}

    for root, _dirs, files in os.walk(os.path.join(media_root, "projects")):
        for name in files:
            full_path = os.path.join(root, name)
            if full_path not in known_full_paths:
                try:
                    os.remove(full_path)
                except OSError:
                    continue


@shared_task
def archive_old_versions(days: int = 180):
    """
    Flag old document versions as archived (could be extended to move to cold storage).
    """
    threshold = timezone.now() - timedelta(days=days)
    qs = ProjectDocumentVersion.objects.filter(
        uploaded_at__lt=threshold, is_safe=True
    )
    # For now, we just log/count – could add an `archived` field if needed.
    return qs.count()


