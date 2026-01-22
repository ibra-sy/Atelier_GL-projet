"""
Project models
"""
from django.db import models
from django.conf import settings
from django.utils import timezone
from core.utils import calculate_project_progress


class Project(models.Model):
    """Project model"""
    
    STATE_DRAFT = 'draft'
    STATE_ACTIVE = 'active'
    STATE_ON_HOLD = 'on_hold'
    STATE_COMPLETED = 'completed'
    STATE_ARCHIVED = 'archived'
    
    STATE_CHOICES = [
        (STATE_DRAFT, 'Brouillon'),
        (STATE_ACTIVE, 'En cours'),
        (STATE_ON_HOLD, 'En attente'),
        (STATE_COMPLETED, 'Terminé'),
        (STATE_ARCHIVED, 'Archivé'),
    ]
    
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    client = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='client_projects',
        limit_choices_to={'role': 'client'}
    )
    commercial = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='commercial_projects',
        limit_choices_to={'role': 'commercial'}
    )
    budget = models.DecimalField(max_digits=15, decimal_places=2)
    progress = models.FloatField(default=0.0)
    date_start = models.DateField(null=True, blank=True)
    date_end = models.DateField(null=True, blank=True)
    state = models.CharField(max_length=20, choices=STATE_CHOICES, default=STATE_DRAFT)
    payment_schedule = models.CharField(
        max_length=20,
        choices=settings.PAYMENT_SCHEDULE_CHOICES,
        default=settings.PAYMENT_SCHEDULE_MONTHLY
    )
    # Phase actuelle du projet (la phase en cours ou la prochaine phase à traiter)
    current_phase = models.ForeignKey(
        'Phase',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='current_projects',
        help_text='Phase actuelle du projet (en cours ou prochaine à traiter)'
    )
    last_report = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'projects'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['client']),
            models.Index(fields=['commercial']),
            models.Index(fields=['state']),
        ]
    
    def __str__(self):
        return self.name
    
    def save(self, *args, **kwargs):
        # Auto-calculate progress
        if self.pk:
            self.progress = calculate_project_progress(self)
        super().save(*args, **kwargs)
    
    def update_current_phase(self):
        """
        Met à jour le champ current_phase avec la phase actuelle du projet.
        La phase actuelle est la première phase qui n'est pas encore complétée.
        
        Cette méthode est appelée automatiquement par les signaux Django
        quand une phase change d'état, garantissant la cohérence de current_phase.
        """
        if not self.pk:
            return  # Ne pas mettre à jour si le projet n'est pas encore sauvegardé
        
        # Chercher la première phase qui n'est pas complétée (PENDING, IN_PROGRESS ou ON_HOLD)
        current_phase = self.phases.filter(
            state__in=[Phase.STATE_PENDING, Phase.STATE_IN_PROGRESS, Phase.STATE_ON_HOLD]
        ).order_by('order').first()
        
        # Si toutes les phases sont complétées, prendre la dernière phase complétée
        if not current_phase:
            current_phase = self.phases.filter(
                state=Phase.STATE_COMPLETED
            ).order_by('-order').first()
        
        # Mettre à jour le champ seulement si différent
        if self.current_phase != current_phase:
            # Utiliser update() pour éviter la récursion dans save()
            Project.objects.filter(pk=self.pk).update(current_phase=current_phase)
            # Mettre à jour l'instance en mémoire
            self.current_phase = current_phase


class Phase(models.Model):
    """Phase model"""
    
    STATE_PENDING = 'pending'
    STATE_IN_PROGRESS = 'in_progress'
    STATE_ON_HOLD = 'on_hold'  # En attente de paiement
    STATE_COMPLETED = 'completed'
    
    STATE_CHOICES = [
        (STATE_PENDING, 'En attente'),
        (STATE_IN_PROGRESS, 'En cours'),
        (STATE_ON_HOLD, 'En attente de paiement'),
        (STATE_COMPLETED, 'Terminé'),
    ]
    
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='phases')
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    order = models.IntegerField()
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    state = models.CharField(max_length=20, choices=STATE_CHOICES, default=STATE_PENDING)
    percent_complete = models.FloatField(default=0.0)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'phases'
        ordering = ['order']
        unique_together = ['project', 'order']
    
    def __str__(self):
        return f"{self.project.name} - {self.name}"


class Task(models.Model):
    """Task model"""
    
    STATE_TODO = 'todo'
    STATE_IN_PROGRESS = 'in_progress'
    STATE_DONE = 'done'
    STATE_BLOCKED = 'blocked'
    
    STATE_CHOICES = [
        (STATE_TODO, 'À faire'),
        (STATE_IN_PROGRESS, 'En cours'),
        (STATE_DONE, 'Terminé'),
        (STATE_BLOCKED, 'Bloqué'),
    ]
    
    phase = models.ForeignKey(Phase, on_delete=models.CASCADE, related_name='tasks')
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    order = models.IntegerField()
    state = models.CharField(max_length=20, choices=STATE_CHOICES, default=STATE_TODO)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'tasks'
        ordering = ['order']
    
    def __str__(self):
        return self.name


class ProjectMedia(models.Model):
    """Project media (photos, videos)"""
    
    FILE_TYPE_IMAGE = 'image'
    FILE_TYPE_VIDEO = 'video'
    FILE_TYPE_DOCUMENT = 'document'
    
    FILE_TYPE_CHOICES = [
        (FILE_TYPE_IMAGE, 'Image'),
        (FILE_TYPE_VIDEO, 'Vidéo'),
        (FILE_TYPE_DOCUMENT, 'Document'),
    ]
    
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='media')
    phase = models.ForeignKey(Phase, on_delete=models.SET_NULL, null=True, blank=True)
    file = models.FileField(upload_to='projects/media/')
    file_type = models.CharField(max_length=20, choices=FILE_TYPE_CHOICES)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(default=timezone.now)
    
    class Meta:
        db_table = 'project_media'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.project.name} - {self.file_type}"

