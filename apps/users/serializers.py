"""
User serializers
"""
from django.db import models
from rest_framework import serializers
from apps.users.models import User


class UserSerializer(serializers.ModelSerializer):
    full_name = serializers.ReadOnlyField()
    decrypted_phone = serializers.SerializerMethodField()
    
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name', 'full_name',
                  'phone', 'decrypted_phone', 'avatar', 'role', 'date_joined']
        read_only_fields = ['id', 'date_joined']
    
    def get_decrypted_phone(self, obj):
        return obj.decrypted_phone


class UserDetailSerializer(UserSerializer):
    """User with related data"""
    commercial = UserSerializer(read_only=True)
    clients = UserSerializer(many=True, read_only=True)
    client_projects = serializers.SerializerMethodField()
    commercial_projects = serializers.SerializerMethodField()
    total_revenue = serializers.SerializerMethodField()
    
    class Meta(UserSerializer.Meta):
        fields = UserSerializer.Meta.fields + ['commercial', 'clients', 'client_projects', 
                                               'commercial_projects', 'total_revenue']
    
    def get_client_projects(self, obj):
        """Import différé pour éviter l'importation circulaire"""
        from apps.projects.serializers import ProjectSerializer
        projects = obj.client_projects.all()
        return ProjectSerializer(projects, many=True).data
    
    def get_commercial_projects(self, obj):
        """Import différé pour éviter l'importation circulaire"""
        from apps.projects.serializers import ProjectSerializer
        projects = obj.commercial_projects.all()
        return ProjectSerializer(projects, many=True).data
    
    def get_total_revenue(self, obj):
        if obj.is_commercial():
            from apps.payments.models import Payment
            return Payment.objects.filter(
                project__commercial=obj,
                status='paid'
            ).aggregate(total=models.Sum('amount'))['total'] or 0
        return None

