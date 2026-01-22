"""
Materials views
"""
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework.decorators import action
from rest_framework.response import Response
from apps.materials.models import MaterialCategory, MaterialLocation, Material
from apps.materials.serializers import MaterialCategorySerializer, MaterialLocationSerializer, MaterialSerializer


class MaterialCategoryViewSet(viewsets.ModelViewSet):
    """Material category CRUD (admin only)"""
    queryset = MaterialCategory.objects.prefetch_related('locations', 'materials')
    serializer_class = MaterialCategorySerializer
    permission_classes = [IsAuthenticated, IsAdminUser]
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context


class MaterialLocationViewSet(viewsets.ModelViewSet):
    """Material location CRUD (admin only)"""
    queryset = MaterialLocation.objects.select_related('category')
    serializer_class = MaterialLocationSerializer
    permission_classes = [IsAuthenticated, IsAdminUser]
    filterset_fields = ['category']
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context


class MaterialViewSet(viewsets.ModelViewSet):
    """Material CRUD"""
    queryset = Material.objects.select_related('category', 'location')
    serializer_class = MaterialSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ['category', 'location', 'available']
    search_fields = ['name']
    
    def get_permissions(self):
        if self.action in ['create', 'update', 'destroy', 'partial_update']:
            return [IsAuthenticated(), IsAdminUser()]
        return [IsAuthenticated()]
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context
    
    @action(detail=True, methods=['patch'])
    def toggle(self, request, pk=None):
        """Toggle material availability"""
        material = self.get_object()
        material.available = not material.available
        material.save()
        return Response(MaterialSerializer(material, context={'request': request}).data)

