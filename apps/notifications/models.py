"""
Notification models
"""
from django.db import models
from django.conf import settings
from django.utils import timezone


class Notification(models.Model):
    """Notification model"""
    
    TYPE_PAYMENT_REMINDER = 'payment_reminder'
    TYPE_MESSAGE = 'message'
    TYPE_REPORT = 'report'
    TYPE_PROJECT_UPDATE = 'project_update'
    
    TYPE_CHOICES = [
        (TYPE_PAYMENT_REMINDER, 'Rappel de paiement'),
        (TYPE_MESSAGE, 'Message'),
        (TYPE_REPORT, 'Rapport'),
        (TYPE_PROJECT_UPDATE, 'Mise à jour projet'),
    ]
    
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notifications')
    type = models.CharField(max_length=50, choices=TYPE_CHOICES)
    title = models.CharField(max_length=255)
    message = models.TextField()
    project = models.ForeignKey('projects.Project', on_delete=models.CASCADE, null=True, blank=True)
    read = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)
    
    class Meta:
        db_table = 'notifications'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'read']),
        ]
    
    def __str__(self):
        return f"{self.user.username} - {self.title}"

