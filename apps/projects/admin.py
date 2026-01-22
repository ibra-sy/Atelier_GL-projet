"""
Project admin
"""
from django.contrib import admin
from apps.projects.models import Project, Phase, Task, ProjectMedia


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ['name', 'client', 'commercial', 'budget', 'progress', 'state']
    list_filter = ['state', 'payment_schedule']
    search_fields = ['name', 'description']


@admin.register(Phase)
class PhaseAdmin(admin.ModelAdmin):
    list_display = ['name', 'project', 'order', 'state', 'percent_complete']
    list_filter = ['state']


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ['name', 'phase', 'order', 'state']


@admin.register(ProjectMedia)
class ProjectMediaAdmin(admin.ModelAdmin):
    list_display = ['project', 'file_type', 'uploaded_by', 'created_at']

