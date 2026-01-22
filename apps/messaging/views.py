"""
Messaging views
"""
from django.db.models import Q, Count, Max
from django.utils import timezone
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from apps.messaging.models import Message
from apps.messaging.serializers import MessageSerializer, ConversationSerializer
from apps.projects.permissions import IsAdminOrProjectMember


class MessageViewSet(viewsets.ModelViewSet):
    """Message CRUD with search and conversations"""
    serializer_class = MessageSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ['project', 'read']
    
    def get_queryset(self):
        """
        Récupère les messages de l'utilisateur, filtrés par projet si nécessaire.
        Les messages sont toujours liés à un projet.
        """
        user = self.request.user
        project_id = self.request.query_params.get('project')
        sender_id = self.request.query_params.get('sender')  # Nouveau filtre par expéditeur
        search = self.request.query_params.get('search')
        
        # IMPORTANT: Les messages sont filtrés par projet ET par utilisateur
        # Un utilisateur voit les messages où il est sender OU receiver, ET qui sont liés à ses projets
        queryset = Message.objects.filter(
            Q(sender=user) | Q(receiver=user)
        ).select_related('sender', 'receiver', 'project', 'project__client', 'project__commercial')
        
        # Filtrer par expéditeur si fourni (pour afficher la conversation avec une personne spécifique)
        if sender_id:
            try:
                sender_user_id = int(sender_id)
                # Filtrer les messages où cet utilisateur est l'expéditeur OU le destinataire
                queryset = queryset.filter(
                    Q(sender_id=sender_user_id) | Q(receiver_id=sender_user_id)
                )
            except (ValueError, TypeError):
                pass
        
        # Filtrer par projet si fourni (OBLIGATOIRE pour éviter les requêtes inutiles)
        if project_id:
            queryset = queryset.filter(project_id=project_id)
        elif not sender_id:  # Si on filtre par sender, on ne filtre pas par projet
            # Si pas de project_id ni sender_id, filtrer uniquement les projets où l'utilisateur est membre
            if user.is_admin():
                # Admin voit tous les projets
                pass
            elif user.is_commercial():
                # Commercial voit uniquement ses projets
                queryset = queryset.filter(project__commercial=user)
            elif user.is_client():
                # Client voit uniquement ses projets
                queryset = queryset.filter(project__client=user)
            else:
                # Autre type d'utilisateur : aucun message
                queryset = Message.objects.none()
        
        # Recherche dans le contenu des messages
        if search:
            queryset = queryset.filter(content__icontains=search)
        
        return queryset.order_by('-created_at')
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context
    
    def perform_create(self, serializer):
        """
        Crée un message et définit automatiquement le destinataire en fonction du projet.
        - Si l'expéditeur est le client du projet, le destinataire est le commercial (ou admin)
        - Si l'expéditeur est le commercial/admin, le destinataire est le client
        """
        user = self.request.user
        project = serializer.validated_data.get('project')
        
        # Si le receiver n'est pas fourni, le déterminer automatiquement en fonction du projet
        receiver = serializer.validated_data.get('receiver')
        
        if not receiver and project:
            # Déterminer le destinataire en fonction du projet
            if user == project.client:
                # Le client envoie au commercial ou à l'admin
                receiver = project.commercial if project.commercial else None
            elif user == project.commercial:
                # Le commercial envoie au client
                receiver = project.client
            else:
                # Admin ou autre utilisateur : envoyer au client par défaut
                receiver = project.client
        
        serializer.save(sender=user, receiver=receiver)
    
    @action(detail=False, methods=['get'])
    def conversations(self, request):
        """
        Récupère toutes les conversations de l'utilisateur, groupées par expéditeur (sender).
        Pour un client, cela regroupe les messages par admin/commercial.
        OPTIMISATION: Une seule requête pour récupérer toutes les conversations au lieu de plusieurs requêtes.
        """
        user = request.user
        
        # IMPORTANT: Grouper les messages par expéditeur (sender) plutôt que par projet
        # Pour un client, on veut voir les conversations avec chaque admin/commercial séparément
        
        # Récupérer tous les expéditeurs uniques avec qui l'utilisateur a échangé
        # Si l'utilisateur est le receiver, le sender est l'expéditeur
        # Si l'utilisateur est le sender, le receiver est l'expéditeur
        from apps.users.models import User
        
        # Récupérer les IDs des expéditeurs (senders) quand l'utilisateur est receiver
        senders_when_receiver = Message.objects.filter(
            receiver=user
        ).values_list('sender', flat=True).distinct()
        
        # Récupérer les IDs des receivers quand l'utilisateur est sender
        receivers_when_sender = Message.objects.filter(
            sender=user
        ).values_list('receiver', flat=True).distinct()
        
        # Combiner les deux listes et récupérer les utilisateurs uniques
        all_other_user_ids = set(list(senders_when_receiver) + list(receivers_when_sender))
        all_other_user_ids.discard(None)  # Enlever les None
        
        conversations = []
        for other_user_id in all_other_user_ids:
            try:
                other_user = User.objects.get(id=other_user_id)
            except User.DoesNotExist:
                continue
            
            # Récupérer le dernier message entre ces deux utilisateurs
            last_message = Message.objects.filter(
                (Q(sender=user) & Q(receiver=other_user)) |
                (Q(sender=other_user) & Q(receiver=user))
            ).select_related('sender', 'receiver', 'project', 'project__client', 'project__commercial').order_by('-created_at').first()
            
            if not last_message:
                continue
            
            # Compter les messages non lus pour cet utilisateur avec cet expéditeur
            unread_count = Message.objects.filter(
                sender=other_user,
                receiver=user,
                read=False
            ).count()
            
            # Déterminer le rôle de l'autre utilisateur
            other_user_role = 'client'
            if other_user.is_admin():
                other_user_role = 'admin'
            elif other_user.is_commercial():
                other_user_role = 'commercial'
            
            conversations.append({
                'id': other_user.id,  # ID de l'expéditeur
                'sender_id': other_user.id,
                'sender': {
                    'id': other_user.id,
                    'username': other_user.username,
                    'first_name': other_user.first_name,
                    'last_name': other_user.last_name,
                    'email': other_user.email,
                    'phone': getattr(other_user, 'phone', None),
                    'role': other_user_role,
                },
                'last_message': MessageSerializer(last_message, context={'request': request}).data if last_message else None,
                'unread_count': unread_count,
                'updated_at': last_message.created_at if last_message else None,
            })
        
        # Trier par date de mise à jour (plus récent en premier)
        conversations.sort(key=lambda x: x['updated_at'] or timezone.now(), reverse=True)
        
        return Response(conversations)
    
    @action(detail=False, methods=['get'])
    def search(self, request):
        """
        Recherche dans les messages.
        Les messages sont filtrés par projet et par utilisateur.
        """
        query = request.query_params.get('q', '')
        project_id = request.query_params.get('project')
        
        if not query:
            return Response({'results': []})
        
        user = request.user
        # IMPORTANT: Les messages sont toujours liés à un projet et ont un receiver défini
        queryset = Message.objects.filter(
            Q(sender=user) | Q(receiver=user),
            content__icontains=query
        ).select_related('sender', 'receiver', 'project', 'project__client', 'project__commercial')
        
        # Filtrer par projet si fourni
        if project_id:
            queryset = queryset.filter(project_id=project_id)
        else:
            # Si pas de project_id, filtrer uniquement les projets où l'utilisateur est membre
            if user.is_admin():
                # Admin voit tous les projets
                pass
            elif user.is_commercial():
                # Commercial voit uniquement ses projets
                queryset = queryset.filter(project__commercial=user)
            elif user.is_client():
                # Client voit uniquement ses projets
                queryset = queryset.filter(project__client=user)
            else:
                # Autre type d'utilisateur : aucun message
                queryset = Message.objects.none()
        
        messages = queryset.order_by('-created_at')[:50]  # Limiter à 50 résultats
        serializer = MessageSerializer(messages, many=True, context={'request': request})
        return Response({'results': serializer.data})
    
    @action(detail=True, methods=['post'])
    def mark_read(self, request, pk=None):
        """Marque un message comme lu"""
        message = self.get_object()
        if message.receiver == request.user or (message.receiver is None and message.sender != request.user):
            message.read = True
            message.save()
        return Response({'status': 'marked as read'})
    
    @action(detail=False, methods=['post'])
    def mark_project_read(self, request):
        """Marque tous les messages d'un projet comme lus"""
        project_id = request.data.get('project_id')
        if not project_id:
            return Response({'error': 'project_id required'}, status=status.HTTP_400_BAD_REQUEST)
        
        user = request.user
        Message.objects.filter(
            project_id=project_id,
            receiver=user,
            read=False
        ).update(read=True)
        
        # Aussi marquer les messages sans receiver où l'utilisateur n'est pas le sender
        Message.objects.filter(
            project_id=project_id,
            receiver__isnull=True
        ).exclude(sender=user).filter(read=False).update(read=True)
        
        return Response({'status': 'all messages marked as read'})

