"""
Audit admin
"""
from django.contrib import admin
from apps.audit.models import ActivityLog


@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    list_display = ['id', 'user', 'action', 'target_type', 'target_id', 'ip_address', 'timestamp']
    list_filter = ['action', 'timestamp', 'target_type']
    search_fields = ['user__username', 'user__email', 'description', 'ip_address']
    readonly_fields = ['user', 'action', 'target_type', 'target_id', 'description', 'metadata', 
                      'ip_address', 'user_agent', 'request_path', 'request_method', 'timestamp']
    date_hierarchy = 'timestamp'
    
    def has_add_permission(self, request):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False

