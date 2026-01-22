"""
Project permissions
"""
from rest_framework import permissions


class IsProjectClient(permissions.BasePermission):
    """Check if user is project client"""
    
    def has_object_permission(self, request, view, obj):
        if hasattr(obj, 'client'):
            return obj.client == request.user
        return False


class IsProjectCommercial(permissions.BasePermission):
    """Check if user is project commercial"""
    
    def has_object_permission(self, request, view, obj):
        if hasattr(obj, 'commercial'):
            return obj.commercial == request.user
        return False


class IsAdminOrProjectMember(permissions.BasePermission):
    """Admin or project member (client/commercial)"""
    
    def has_permission(self, request, view):
        return request.user.is_authenticated
    
    def has_object_permission(self, request, view, obj):
        if request.user.is_admin():
            return True
        if hasattr(obj, 'client') and obj.client == request.user:
            return True
        if hasattr(obj, 'commercial') and obj.commercial == request.user:
            return True
        return False

