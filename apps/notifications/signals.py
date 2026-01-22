"""
Notification signals
"""
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.notifications.models import Notification
from apps.messaging.models import Message
from apps.reports.models import Report


def _send_realtime_notification(notification: Notification) -> None:
    """
    Send a notification event on the user WebSocket group.
    Safe to call even if Channels/Redis is not fully configured (fails silently).
    """
    try:
        channel_layer = get_channel_layer()
        if not channel_layer:
            return

        group_name = f"notifications_{notification.user_id}"
        async_to_sync(channel_layer.group_send)(
            group_name,
            {
                "type": "notification_event",
                "id": notification.id,
                "type_name": notification.type,
                "title": notification.title,
                "message": notification.message,
                "project_id": notification.project_id,
                "created_at": notification.created_at.isoformat(),
            },
        )
    except Exception:
        # Ne jamais casser la création d'une notification à cause d'un problème temps réel
        return


@receiver(post_save, sender=Message)
def create_message_notification(sender, instance: Message, created: bool, **kwargs):
    if not created:
        return

    # Notifier le(s) autre(s) participant(s) du projet
    project = instance.project
    recipients = []

    if project.client_id and project.client_id != instance.sender_id:
        recipients.append(project.client)
    if project.commercial_id and project.commercial_id != instance.sender_id:
        recipients.append(project.commercial)

    for recipient in recipients:
        notification = Notification.objects.create(
            user=recipient,
            type=Notification.TYPE_MESSAGE,
            title="Nouveau message",
            message=f"Nouveau message sur le projet {project.name}",
            project=project,
        )
        _send_realtime_notification(notification)


@receiver(post_save, sender=Report)
def create_report_notification(sender, instance: Report, created: bool, **kwargs):
    if not created:
        return

    project = instance.project
    recipients = []

    if project.client_id:
        recipients.append(project.client)
    if project.commercial_id:
        recipients.append(project.commercial)

    for recipient in recipients:
        notification = Notification.objects.create(
            user=recipient,
            type=Notification.TYPE_REPORT,
            title="Nouveau rapport",
            message=f"Nouveau rapport disponible pour le projet {project.name}",
            project=project,
        )
        _send_realtime_notification(notification)

