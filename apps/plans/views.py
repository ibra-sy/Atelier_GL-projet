"""
Plans views
"""
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated
from apps.plans.models import Plan
from apps.plans.serializers import PlanSerializer


class PlanViewSet(viewsets.ModelViewSet):
    """Plan CRUD"""
    queryset = Plan.objects.select_related('uploaded_by')
    serializer_class = PlanSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ['published', 'project']
    search_fields = ['title', 'description']
    
    def get_queryset(self):
        queryset = Plan.objects.select_related('uploaded_by')
        # Clients see only published plans
        if self.request.user.is_client():
            return queryset.filter(published=True)
        return queryset
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context
    
    def perform_create(self, serializer):
        serializer.save(uploaded_by=self.request.user)

