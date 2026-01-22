"""
Messaging models
"""
from django.db import models
from django.conf import settings
from django.utils import timezone


class Message(models.Model):
    """Message model"""
    project = models.ForeignKey('projects.Project', on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='sent_messages')
    receiver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='received_messages'
    )
    content = models.TextField()
    read = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)
    
    class Meta:
        db_table = 'messages'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['project']),
            models.Index(fields=['sender']),
        ]
    
    def __str__(self):
        return f"{self.project.name} - {self.sender.username}"

