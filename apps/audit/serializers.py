"""
Audit serializers
"""
from rest_framework import serializers
from apps.audit.models import ActivityLog
from apps.users.serializers import UserSerializer


class ActivityLogSerializer(serializers.ModelSerializer):
    """Serializer for ActivityLog"""
    user = UserSerializer(read_only=True)
    target_type_name = serializers.CharField(source='target_type.model', read_only=True)
    action_display = serializers.CharField(source='get_action_display', read_only=True)
    
    class Meta:
        model = ActivityLog
        fields = [
            'id',
            'user',
            'action',
            'action_display',
            'target_type_name',
            'target_id',
            'description',
            'metadata',
            'ip_address',
            'user_agent',
            'request_path',
            'request_method',
            'timestamp',
        ]
        read_only_fields = fields

