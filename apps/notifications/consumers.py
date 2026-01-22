"""
WebSocket consumer for real-time user notifications
"""
import json

from channels.generic.websocket import AsyncJsonWebsocketConsumer
from channels.db import database_sync_to_async

from apps.notifications.models import Notification


class NotificationConsumer(AsyncJsonWebsocketConsumer):
    """
    Generic notification channel:
    - URL: /ws/notifications/{user_id}/
    - Only the user (or admin) can subscribe to their own notifications.
    """

    async def connect(self):
        user = self.scope["user"]
        path_user_id = int(self.scope["url_route"]["kwargs"]["user_id"])

        if not user.is_authenticated:
            await self.close()
            return

        # Only owner or admin can connect to this stream
        if user.id != path_user_id and not getattr(user, "is_admin", lambda: False)():
            await self.close()
            return

        self.user_id = path_user_id
        self.group_name = f"notifications_{self.user_id}"

        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(
                self.group_name, self.channel_name
            )

    async def receive_json(self, content, **kwargs):
        """
        Optionally allow client to mark all as read via WebSocket.
        """
        command = content.get("command")
        if command == "mark_all_read":
            await self._mark_all_read()

    @database_sync_to_async
    def _mark_all_read(self):
        Notification.objects.filter(user_id=self.user_id, read=False).update(
            read=True
        )

    async def notification_event(self, event):
        """
        Called by channel_layer.group_send when a new notification is created.
        """
        await self.send_json(
            {
                "id": event["id"],
                "type": event["type"],
                "title": event["title"],
                "message": event["message"],
                "project_id": event.get("project_id"),
                "created_at": event["created_at"],
            }
        )


