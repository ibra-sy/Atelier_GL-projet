"""
Plan serializers
"""
from rest_framework import serializers
from apps.plans.models import Plan
from apps.users.serializers import UserSerializer


class PlanSerializer(serializers.ModelSerializer):
    uploaded_by = UserSerializer(read_only=True)
    file_url = serializers.SerializerMethodField()
    
    class Meta:
        model = Plan
        fields = ['id', 'title', 'description', 'file', 'file_url', 'version', 'uploaded_by',
                  'published', 'project', 'created_at']
        read_only_fields = ['id', 'uploaded_by', 'created_at']
    
    def get_file_url(self, obj):
        if obj.file:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.file.url)
        return None

