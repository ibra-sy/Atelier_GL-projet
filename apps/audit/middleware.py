"""
Audit middleware to automatically log requests
"""
from django.utils.deprecation import MiddlewareMixin
from apps.audit.models import ActivityLog


class AuditMiddleware(MiddlewareMixin):
    """Middleware to log authenticated requests"""
    
    # Paths to exclude from logging
    EXCLUDED_PATHS = [
        '/api/auth/refresh/',
        '/health/',
        '/api/schema/',
        '/__debug__/',
        '/api/notifications/',
    ]
    
    # Methods to log
    LOGGED_METHODS = ['POST', 'PUT', 'PATCH', 'DELETE']
    
    def process_response(self, request, response):
        """Log request after processing"""
        # Skip if path is excluded
        if any(request.path.startswith(path) for path in self.EXCLUDED_PATHS):
            return response
        
        # Skip if method is not logged
        if request.method not in self.LOGGED_METHODS:
            return response
        
        # Skip if user is not authenticated
        if not hasattr(request, 'user') or not request.user.is_authenticated:
            return response
        
        # Skip if response is an error (4xx, 5xx)
        if response.status_code >= 400:
            return response
        
        # Determine action based on method
        action_map = {
            'POST': ActivityLog.ACTION_CREATE,
            'PUT': ActivityLog.ACTION_UPDATE,
            'PATCH': ActivityLog.ACTION_UPDATE,
            'DELETE': ActivityLog.ACTION_DELETE,
        }
        
        action = action_map.get(request.method)
        if not action:
            return response
        
        description = f"{request.method} {request.path}"
        
        # Log the activity
        try:
            ActivityLog.log(
                user=request.user,
                action=action,
                description=description,
                request=request
            )
        except Exception:
            # Don't break the request if logging fails
            pass
        
        return response

