"""
Audit signals - Auto-log important events
"""
from django.db.models.signals import post_save, post_delete, pre_save
from django.dispatch import receiver
from django.contrib.contenttypes.models import ContentType
from apps.audit.models import ActivityLog
from apps.projects.models import Project, Phase, Task
from apps.payments.models import Payment
from apps.materials.models import ProjectMaterial
from apps.messaging.models import Message


@receiver(post_save, sender=Project)
def log_project_changes(sender, instance, created, **kwargs):
    """Log project creation and updates"""
    action = ActivityLog.ACTION_CREATE if created else ActivityLog.ACTION_UPDATE
    description = f"Projet {'créé' if created else 'modifié'}: {instance.name}"
    
    # Check if status changed
    update_fields = kwargs.get('update_fields')
    if not created and update_fields is not None and 'state' in update_fields:
        action = ActivityLog.ACTION_STATUS_CHANGE
        description = f"Statut du projet {instance.name} changé vers {instance.get_state_display()}"
    
    ActivityLog.log(
        user=getattr(instance, '_current_user', None),
        action=action,
        target=instance,
        description=description
    )


@receiver(post_save, sender=Payment)
def log_payment_activity(sender, instance, created, **kwargs):
    """Log payment activities"""
    if created:
        ActivityLog.log(
            user=getattr(instance, '_current_user', None),
            action=ActivityLog.ACTION_PAYMENT,
            target=instance,
            description=f"Paiement créé: {instance.amount} FCFA pour {instance.project.name}"
        )
    else:
        update_fields = kwargs.get('update_fields')
        if instance.status == Payment.STATUS_PAID and update_fields is not None and 'status' in update_fields:
            ActivityLog.log(
                user=getattr(instance, '_current_user', None),
                action=ActivityLog.ACTION_PAYMENT,
                target=instance,
                description=f"Paiement confirmé: {instance.amount} FCFA"
            )


@receiver(post_save, sender=ProjectMaterial)
def log_material_validation(sender, instance, created, **kwargs):
    """Log material validation"""
    update_fields = kwargs.get('update_fields')
    if instance.validated_by_client and update_fields is not None and 'validated_by_client' in update_fields:
        ActivityLog.log(
            user=getattr(instance, '_current_user', None),
            action=ActivityLog.ACTION_VALIDATE,
            target=instance,
            description=f"Matériau {instance.material.name} validé pour {instance.project.name}"
        )


@receiver(post_delete, sender=Project)
def log_project_deletion(sender, instance, **kwargs):
    """Log project deletion"""
    ActivityLog.log(
        user=getattr(instance, '_current_user', None),
        action=ActivityLog.ACTION_DELETE,
        target=instance,
        description=f"Projet supprimé: {instance.name}"
    )

