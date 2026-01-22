"""
Materials models
"""
from django.db import models
from django.conf import settings
from django.utils import timezone


class MaterialCategory(models.Model):
    """Material category"""
    name = models.CharField(max_length=100, unique=True)
    created_at = models.DateTimeField(default=timezone.now)
    
    class Meta:
        db_table = 'material_categories'
        verbose_name_plural = 'Material Categories'
        ordering = ['name']
    
    def __str__(self):
        return self.name


class MaterialLocation(models.Model):
    """Material location (e.g., Douche, Salon, etc.)"""
    category = models.ForeignKey(MaterialCategory, on_delete=models.CASCADE, related_name='locations')
    name = models.CharField(max_length=100)
    created_at = models.DateTimeField(default=timezone.now)
    
    class Meta:
        db_table = 'material_locations'
        unique_together = ['category', 'name']
        ordering = ['category', 'name']
    
    def __str__(self):
        return f"{self.category.name} - {self.name}"


class Material(models.Model):
    """Material model"""
    category = models.ForeignKey(MaterialCategory, on_delete=models.CASCADE, related_name='materials')
    location = models.ForeignKey(MaterialLocation, on_delete=models.CASCADE, related_name='materials')
    name = models.CharField(max_length=255)
    price = models.CharField(max_length=50)  # e.g., "16 375 FCFA/m²"
    image = models.ImageField(upload_to='materials/', blank=True, null=True)
    available = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'materials'
        ordering = ['category', 'location', 'name']
        indexes = [
            models.Index(fields=['category']),
            models.Index(fields=['available']),
        ]
    
    def __str__(self):
        return f"{self.category.name} - {self.location.name} - {self.name}"


class ProjectMaterial(models.Model):
    """Selected materials for a project"""
    project = models.ForeignKey('projects.Project', on_delete=models.CASCADE, related_name='selected_materials')
    material = models.ForeignKey(Material, on_delete=models.CASCADE)
    validated_by_client = models.BooleanField(default=False)
    validated_at = models.DateTimeField(null=True, blank=True)
    proposed_by_commercial = models.BooleanField(default=False)
    proposed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    
    class Meta:
        db_table = 'project_materials'
        unique_together = ['project', 'material']
    
    def __str__(self):
        return f"{self.project.name} - {self.material.name}"

