import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from .models import Message
from .serializers import MessageSerializer

User = get_user_model()

class ChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.user = self.scope.get("user")
        
        print(f"🔌 WebSocket connect attempt: user={self.user}")
        
        if not self.user or isinstance(self.user, AnonymousUser) or self.user.is_anonymous:
            print("❌ WebSocket connection rejected: User not authenticated")
            await self.close()
            return
        
        print(f"✅ WebSocket connected: user_id={self.user.id}, username={self.user.username}")
        
        # 🔧 UNIFIED GROUP NAME: Matches broadcast_project_update in views.py
        self.group_name = f"user_{self.user.id}"
        
        await self.channel_layer.group_add(
            self.group_name,
            self.channel_name
        )
        
        await self.accept()

    async def disconnect(self, close_code):
        print(f"🔌 WebSocket disconnected: user_id={getattr(self.user, 'id', 'unknown')}, code={close_code}")
        if hasattr(self, 'group_name') and self.channel_layer is not None:
            await self.channel_layer.group_discard(
                self.group_name,
                self.channel_name
            )

    async def receive(self, text_data):
        print(f"📨 Received WebSocket message: {text_data}")
        
        try:
            data = json.loads(text_data)
        except json.JSONDecodeError:
            print("❌ Invalid JSON received")
            await self.send(text_data=json.dumps({'type': 'error', 'message': 'Invalid JSON'}))
            return
        
        message_type = data.get('type')
        
        if message_type == 'send_message':
            receiver_id = data.get('receiver_id')
            content = data.get('content', '').strip()
            
            if not receiver_id or not content:
                await self.send(text_data=json.dumps({'type': 'error', 'message': 'receiver_id and content are required'}))
                return
            
            message = await self.save_message(receiver_id, content)
            if not message:
                await self.send(text_data=json.dumps({'type': 'error', 'message': 'Failed to save message'}))
                return
            
            message_data = await self.serialize_message(message)
            if not message_data:
                await self.send(text_data=json.dumps({'type': 'error', 'message': 'Failed to serialize message'}))
                return
            
            # Send confirmation to sender
            await self.send(text_data=json.dumps({
                'type': 'message_sent',
                'message': message_data
            }))
            
            # 🔧 UPDATED: Send message to receiver using the unified group name
            receiver_room = f"user_{receiver_id}"
            await self.channel_layer.group_send(
                receiver_room,
                {
                    'type': 'new_message',
                    'message': message_data
                }
            )
            print(f"✅ Sent new_message event to receiver (room={receiver_room})")

    async def new_message(self, event):
        await self.send(text_data=json.dumps({
            'type': 'new_message',
            'message': event['message']
        }))

    # 🔧 NEW: Handle project status updates on this SAME connection!
    async def project_status_updated(self, event):
        print(f"📢 Broadcasting project update to user: {event['project']}")
        await self.send(text_data=json.dumps({
            "type": "project_status_updated",
            "project": event["project"]
        }))

    @database_sync_to_async
    def save_message(self, receiver_id, content):
        try:
            receiver = User.objects.get(id=receiver_id)
            message = Message.objects.create(sender=self.user, receiver=receiver, content=content)
            return message
        except Exception as e:
            print(f"❌ Error saving message: {e}")
            return None

    @database_sync_to_async
    def serialize_message(self, message):
        try:
            return MessageSerializer(message).data if message else None
        except Exception as e:
            print(f"❌ Error serializing message: {e}")
            return None