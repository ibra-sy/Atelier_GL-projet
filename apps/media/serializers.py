"""
Serializers for secure project documents
"""
from rest_framework import serializers

from apps.media.models import ProjectDocument, ProjectDocumentVersion


class ProjectDocumentVersionSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProjectDocumentVersion
        fields = [
            "id",
            "version",
            "file",
            "uploaded_by",
            "uploaded_at",
            "size_bytes",
            "mime_type",
            "is_safe",
        ]
        read_only_fields = [
            "id",
            "version",
            "uploaded_by",
            "uploaded_at",
            "size_bytes",
            "mime_type",
            "is_safe",
        ]


class ProjectDocumentSerializer(serializers.ModelSerializer):
    latest_version = serializers.SerializerMethodField()

    class Meta:
        model = ProjectDocument
        fields = [
            "id",
            "project",
            "type",
            "title",
            "description",
            "is_secure",
            "created_by",
            "created_at",
            "updated_at",
            "latest_version",
        ]
        read_only_fields = [
            "id",
            "created_by",
            "created_at",
            "updated_at",
            "latest_version",
        ]

    def get_latest_version(self, obj: ProjectDocument):
        version = obj.versions.order_by("-version").first()
        if not version:
            return None
        return ProjectDocumentVersionSerializer(version, context=self.context).data

    def create(self, validated_data):
        request = self.context.get("request")
        if request and request.user and request.user.is_authenticated:
            validated_data["created_by"] = request.user
        return super().create(validated_data)


class ProjectDocumentUploadSerializer(serializers.ModelSerializer):
    """
    Used for uploading a new version for an existing document.
    Handles version auto-increment and metadata.
    """

    class Meta:
        model = ProjectDocumentVersion
        fields = ["id", "file"]
        read_only_fields = ["id"]

    def create(self, validated_data):
        request = self.context.get("request")
        document: ProjectDocument = self.context["document"]

        # Access control
        document.check_access(request.user)

        # Determine next version number
        current = document.versions.order_by("-version").first()
        next_version = (current.version + 1) if current else 1

        instance = ProjectDocumentVersion(
            document=document,
            version=next_version,
            file=validated_data["file"],
        )

        if request and request.user and request.user.is_authenticated:
            instance.uploaded_by = request.user

        if hasattr(instance.file, "size"):
            instance.size_bytes = instance.file.size

        # Mime type will be derived later if needed
        instance.full_clean()
        instance.save()
        return instance


