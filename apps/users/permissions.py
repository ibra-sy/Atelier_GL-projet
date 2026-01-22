"""
User permissions
"""
from rest_framework import permissions


class IsAdminOrSelf(permissions.BasePermission):
    """Allow admin or self"""
    
    def has_object_permission(self, request, view, obj):
        return request.user.is_admin() or obj == request.user

