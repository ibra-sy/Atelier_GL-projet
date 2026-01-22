"""
Audit Log models - Track all important actions
"""
from django.db import models
from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.contrib.contenttypes.fields import GenericForeignKey
from django.utils import timezone


class ActivityLog(models.Model):
    """Audit log for all important actions"""
    
    ACTION_LOGIN = 'login'
    ACTION_LOGOUT = 'logout'
    ACTION_CREATE = 'create'
    ACTION_UPDATE = 'update'
    ACTION_DELETE = 'delete'
    ACTION_VIEW = 'view'
    ACTION_PAYMENT = 'payment'
    ACTION_UPLOAD = 'upload'
    ACTION_DOWNLOAD = 'download'
    ACTION_STATUS_CHANGE = 'status_change'
    ACTION_PERMISSION_CHANGE = 'permission_change'
    ACTION_VALIDATE = 'validate'
    ACTION_REJECT = 'reject'
    
    ACTION_CHOICES = [
        (ACTION_LOGIN, 'Connexion'),
        (ACTION_LOGOUT, 'Déconnexion'),
        (ACTION_CREATE, 'Création'),
        (ACTION_UPDATE, 'Modification'),
        (ACTION_DELETE, 'Suppression'),
        (ACTION_VIEW, 'Consultation'),
        (ACTION_PAYMENT, 'Paiement'),
        (ACTION_UPLOAD, 'Upload'),
        (ACTION_DOWNLOAD, 'Téléchargement'),
        (ACTION_STATUS_CHANGE, 'Changement de statut'),
        (ACTION_PERMISSION_CHANGE, 'Changement de permission'),
        (ACTION_VALIDATE, 'Validation'),
        (ACTION_REJECT, 'Rejet'),
    ]
    
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='activity_logs'
    )
    action = models.CharField(max_length=50, choices=ACTION_CHOICES, db_index=True)
    target_type = models.ForeignKey(ContentType, on_delete=models.SET_NULL, null=True, blank=True)
    target_id = models.PositiveIntegerField(null=True, blank=True)
    target = GenericForeignKey('target_type', 'target_id')
    
    # Additional context
    description = models.TextField(blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    
    # Request info
    ip_address = models.GenericIPAddressField(null=True, blank=True, db_index=True)
    user_agent = models.TextField(blank=True)
    request_path = models.CharField(max_length=500, blank=True)
    request_method = models.CharField(max_length=10, blank=True)
    
    # Timestamp
    timestamp = models.DateTimeField(default=timezone.now, db_index=True)
    
    class Meta:
        db_table = 'activity_logs'
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['user', 'timestamp']),
            models.Index(fields=['action', 'timestamp']),
            models.Index(fields=['target_type', 'target_id']),
            models.Index(fields=['ip_address', 'timestamp']),
            models.Index(fields=['-timestamp']),  # For recent queries
        ]
        verbose_name = 'Activity Log'
        verbose_name_plural = 'Activity Logs'
    
    def __str__(self):
        target_str = f"{self.target_type.model if self.target_type else 'Unknown'}#{self.target_id}" if self.target_id else "N/A"
        user_str = self.user.username if self.user else "Anonymous"
        return f"{user_str} - {self.get_action_display()} - {target_str} - {self.timestamp}"
    
    @classmethod
    def log(cls, user, action, target=None, description='', metadata=None, request=None):
        """Helper method to create activity log"""
        log_data = {
            'user': user if user and user.is_authenticated else None,
            'action': action,
            'description': description,
            'metadata': metadata or {},
        }
        
        if target:
            log_data['target_type'] = ContentType.objects.get_for_model(target)
            log_data['target_id'] = target.pk
        
        if request:
            log_data['ip_address'] = cls._get_client_ip(request)
            log_data['user_agent'] = request.META.get('HTTP_USER_AGENT', '')
            log_data['request_path'] = request.path
            log_data['request_method'] = request.method
        
        return cls.objects.create(**log_data)
    
    @staticmethod
    def _get_client_ip(request):
        """Extract client IP from request"""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0].strip()
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip

