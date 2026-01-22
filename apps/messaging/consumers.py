"""
WebSocket consumers
"""
import json
from django.utils import timezone
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from apps.messaging.models import Message


class ChatConsumer(AsyncWebsocketConsumer):
    """Chat WebSocket consumer"""
    
    async def connect(self):
        self.project_id = self.scope['url_route']['kwargs']['project_id']
        self.room_group_name = f'chat_{self.project_id}'
        
        # Check permissions
        user = self.scope['user']
        if not await self.has_project_access(user, self.project_id):
            await self.close()
            return
        
        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )
        await self.accept()
    
    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(
            self.room_group_name,
            self.channel_name
        )
    
    async def receive(self, text_data):
        data = json.loads(text_data)
        message = data['message']
        user = self.scope['user']
        
        # Save message
        await self.save_message(user, self.project_id, message)
        
        # Broadcast
        await self.channel_layer.group_send(
            self.room_group_name,
            {
                'type': 'chat_message',
                'message': message,
                'user': user.username,
                'timestamp': str(timezone.now())
            }
        )
    
    async def chat_message(self, event):
        await self.send(text_data=json.dumps({
            'message': event['message'],
            'user': event['user'],
            'timestamp': event['timestamp']
        }))
    
    @database_sync_to_async
    def has_project_access(self, user, project_id):
        from apps.projects.models import Project
        try:
            project = Project.objects.get(id=project_id)
            return (user.is_admin() or 
                   project.client == user or 
                   project.commercial == user)
        except:
            return False
    
    @database_sync_to_async
    def save_message(self, user, project_id, content):
        from apps.projects.models import Project
        from django.utils import timezone
        project = Project.objects.get(id=project_id)
        Message.objects.create(
            project=project,
            sender=user,
            content=content
        )

