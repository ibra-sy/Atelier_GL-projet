"""
Reports views
"""
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated
from apps.reports.models import Report
from apps.reports.serializers import ReportSerializer
from apps.projects.permissions import IsAdminOrProjectMember


class ReportViewSet(viewsets.ModelViewSet):
    """Report CRUD"""
    serializer_class = ReportSerializer
    permission_classes = [IsAuthenticated, IsAdminOrProjectMember]
    filterset_fields = ['project']
    
    def get_queryset(self):
        project_id = self.request.query_params.get('project_id')
        queryset = Report.objects.select_related('project', 'created_by').prefetch_related('files')
        if project_id:
            queryset = queryset.filter(project_id=project_id)
        return queryset.order_by('-created_at')
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context
    
    def perform_create(self, serializer):
        """
        Crée un rapport avec les fichiers associés.
        Les fichiers peuvent être des images, documents ou PDF.
        """
        serializer.save(created_by=self.request.user)

