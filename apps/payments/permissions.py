"""
Payment permissions
"""
from rest_framework import permissions


class IsPaymentOwner(permissions.BasePermission):
    """Check if user owns the payment"""
    
    def has_object_permission(self, request, view, obj):
        if request.user.is_admin():
            return True
        return obj.project.client == request.user or obj.project.commercial == request.user

