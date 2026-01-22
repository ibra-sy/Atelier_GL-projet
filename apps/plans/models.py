"""
Plan models
"""
from django.db import models
from django.conf import settings
from django.utils import timezone


class Plan(models.Model):
    """Plan model"""
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    file = models.FileField(upload_to='plans/')
    version = models.CharField(max_length=50, default='1.0')
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    published = models.BooleanField(default=False)
    project = models.ForeignKey('projects.Project', on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    
    class Meta:
        db_table = 'plans'
        ordering = ['-created_at']
    
    def __str__(self):
        return self.title

