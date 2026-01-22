"""
Message serializers
"""
from rest_framework import serializers
from apps.messaging.models import Message
from apps.users.serializers import UserSerializer


class MessageSerializer(serializers.ModelSerializer):
    sender = UserSerializer(read_only=True)
    receiver = UserSerializer(read_only=True, allow_null=True)
    sender_id = serializers.IntegerField(source='sender.id', read_only=True)
    receiver_id = serializers.IntegerField(source='receiver.id', read_only=True, allow_null=True)
    project_id = serializers.IntegerField(source='project.id', read_only=True)
    is_read = serializers.BooleanField(source='read', read_only=True)
    created_at = serializers.DateTimeField(read_only=True)
    # Accepter 'recipient' ou 'receiver' pour compatibilité avec le frontend
    recipient = serializers.IntegerField(write_only=True, required=False, allow_null=True)
    
    class Meta:
        model = Message
        fields = [
            'id', 'project', 'project_id', 'sender', 'sender_id', 
            'receiver', 'receiver_id', 'recipient', 'content', 'read', 'is_read', 
            'created_at'
        ]
        read_only_fields = ['id', 'sender', 'sender_id', 'created_at', 'is_read']
    
    def validate(self, data):
        """
        Valide que le projet est fourni et que l'utilisateur a accès au projet.
        Le receiver sera défini automatiquement dans perform_create si non fourni.
        """
        project = data.get('project')
        if not project:
            raise serializers.ValidationError({'project': 'Le projet est requis'})
        
        # Vérifier que l'utilisateur a accès au projet
        user = self.context['request'].user
        if user != project.client and user != project.commercial and not user.is_admin():
            raise serializers.ValidationError({'project': 'Vous n\'avez pas accès à ce projet'})
        
        # Si 'recipient' est fourni, le convertir en 'receiver'
        if 'recipient' in data and data['recipient'] is not None:
            from apps.users.models import User
            try:
                recipient_user = User.objects.get(id=data['recipient'])
                data['receiver'] = recipient_user
            except User.DoesNotExist:
                raise serializers.ValidationError({'recipient': 'Destinataire introuvable'})
            del data['recipient']
        
        return data
    
    def to_representation(self, instance):
        """Formatage pour compatibilité avec Flutter"""
        data = super().to_representation(instance)
        # Ajouter les champs pour compatibilité
        if 'sender' in data and isinstance(data['sender'], dict):
            data['sender_id'] = data['sender'].get('id')
        if 'receiver' in data and data['receiver'] is not None and isinstance(data['receiver'], dict):
            data['receiver_id'] = data['receiver'].get('id')
        elif 'receiver' in data and data['receiver'] is None:
            data['receiver_id'] = None
        return data


class ConversationSerializer(serializers.Serializer):
    """Serializer pour les conversations"""
    id = serializers.IntegerField()
    project = serializers.IntegerField()
    project_name = serializers.CharField()
    other_user = serializers.DictField(allow_null=True)
    last_message = MessageSerializer(allow_null=True)
    unread_count = serializers.IntegerField()
    updated_at = serializers.DateTimeField(allow_null=True)

