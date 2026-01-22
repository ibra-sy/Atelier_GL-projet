"""
Project signals - Auto-update project state based on phase changes
"""
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from .models import Phase


@receiver(post_save, sender=Phase)
def update_project_current_phase(sender, instance, created, **kwargs):
    """
    Met à jour automatiquement current_phase du projet quand une phase change d'état.
    Cela garantit que current_phase reste toujours synchronisé avec les phases réelles.
    """
    # Vérifier si l'état de la phase a changé
    # Si created=True, c'est une nouvelle phase, on doit mettre à jour current_phase
    # Si update_fields est None, tous les champs ont été mis à jour (incluant state)
    # Si update_fields contient 'state', l'état a changé
    update_fields = kwargs.get('update_fields')
    if update_fields is not None and not created and 'state' not in update_fields:
        # Si state n'est pas dans update_fields et ce n'est pas une création, 
        # la phase n'a probablement pas changé d'état
        return
    
    # Mettre à jour current_phase du projet
    if instance.project_id:
        try:
            # Recharger le projet depuis la DB pour éviter les problèmes de cache
            # Utiliser select_for_update() pourrait causer des deadlocks, on utilise get() normal
            project = instance.project.__class__.objects.get(pk=instance.project_id)
            project.update_current_phase()
        except Exception:
            # En cas d'erreur, on ignore pour ne pas bloquer le processus de sauvegarde
            import logging
            logger = logging.getLogger(__name__)
            logger.warning(f"Erreur lors de la mise à jour de current_phase pour le projet {instance.project_id}", exc_info=True)


@receiver(post_delete, sender=Phase)
def update_project_current_phase_on_delete(sender, instance, **kwargs):
    """
    Met à jour current_phase quand une phase est supprimée.
    """
    if instance.project_id:
        project = instance.project.__class__.objects.get(pk=instance.project_id)
        project.update_current_phase()
