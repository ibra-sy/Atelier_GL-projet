"""
Notification tasks (Celery)
"""
from celery import shared_task
from django.utils import timezone
from datetime import timedelta

from apps.notifications.models import Notification
from apps.projects.models import Project
from core.utils import get_next_payment_date
from django.conf import settings


@shared_task
def send_payment_reminders():
    """Send payment reminder notifications"""
    today = timezone.now().date()
    
    for project in Project.objects.filter(state=Project.STATE_ACTIVE):
        next_date = get_next_payment_date(project)
        if not next_date:
            continue
        
        delay_days = settings.NOTIFICATION_DELAYS.get(project.payment_schedule, 3)
        reminder_date = next_date - timedelta(days=delay_days)
        
        if reminder_date <= today <= next_date:
            # Check if notification already sent
            if not Notification.objects.filter(
                user=project.client,
                type=Notification.TYPE_PAYMENT_REMINDER,
                project=project,
                created_at__date=today
            ).exists():
                Notification.objects.create(
                    user=project.client,
                    type=Notification.TYPE_PAYMENT_REMINDER,
                    title="Paiement à venir",
                    message=f"Votre prochain paiement de {project.budget:,.0f} FCFA est prévu le {next_date.strftime('%d/%m/%Y')}",
                    project=project
                )


@shared_task
def purge_old_notifications(days: int = 365):
    """
    Supprime les anciennes notifications pour garder la base propre.
    """
    threshold = timezone.now() - timedelta(days=days)
    Notification.objects.filter(created_at__lt=threshold).delete()


