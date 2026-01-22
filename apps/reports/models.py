"""
Report models
"""
from django.db import models
from django.conf import settings
from django.utils import timezone


class Report(models.Model):
    """Report model"""
    project = models.ForeignKey('projects.Project', on_delete=models.CASCADE, related_name='reports')
    comment = models.TextField()
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(default=timezone.now)
    
    class Meta:
        db_table = 'reports'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.project.name} - {self.created_at.strftime('%d/%m/%Y')}"


class ReportFile(models.Model):
    """Report file attachment"""
    
    FILE_TYPE_IMAGE = 'image'
    FILE_TYPE_DOCUMENT = 'document'
    FILE_TYPE_PDF = 'pdf'
    FILE_TYPE_VIDEO = 'video'
    
    FILE_TYPE_CHOICES = [
        (FILE_TYPE_IMAGE, 'Image'),
        (FILE_TYPE_DOCUMENT, 'Document'),
        (FILE_TYPE_PDF, 'PDF'),
        (FILE_TYPE_VIDEO, 'Vidéo'),
    ]
    
    report = models.ForeignKey(Report, on_delete=models.CASCADE, related_name='files')
    file = models.FileField(upload_to='reports/')
    file_type = models.CharField(max_length=20, choices=FILE_TYPE_CHOICES, default=FILE_TYPE_DOCUMENT)
    created_at = models.DateTimeField(default=timezone.now)
    
    class Meta:
        db_table = 'report_files'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.report.project.name} - {self.get_file_type_display()}"

