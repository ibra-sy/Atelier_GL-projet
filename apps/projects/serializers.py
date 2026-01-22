"""
Project serializers
"""
from rest_framework import serializers
from apps.projects.models import Project, Phase, Task, ProjectMedia
from apps.users.serializers import UserSerializer


def create_standard_phases(project):
    """
    Crée automatiquement les phases standardisées pour un projet.
    Timeline standardisée (ordre cohérent avec les vraies étapes de construction) :
    1. Terrassement
    2. Fondation
    3. Clôture
    4. Murs
    5. Électricité
    6. Plomberie
    7. Finition
    8. Mobilier (carrelage et finitions)
    
    LOGIQUE DES ÉTATS (state) :
    - La première phase commence en IN_PROGRESS (en cours - le travail physique peut commencer)
    - Les autres phases commencent en PENDING (en attente - elles seront activées après paiement de la phase précédente)
    - Quand l'admin valide une phase (endpoint complete), elle passe en ON_HOLD (en attente de paiement) et un paiement PENDING est créé
    - Quand le client paie (phase en ON_HOLD), la phase passe en COMPLETED (terminé) et la phase suivante passe automatiquement en IN_PROGRESS
    """
    from django.utils import timezone
    
    standard_phases = [
        {'name': 'Terrassement', 'description': 'Terrassement du terrain', 'order': 1},
        {'name': 'Fondation', 'description': 'Construction des fondations', 'order': 2},
        {'name': 'Clôture', 'description': 'Installation de la clôture', 'order': 3},
        {'name': 'Murs', 'description': 'Construction des murs de la maison', 'order': 4},
        {'name': 'Électricité', 'description': 'Installation électrique', 'order': 5},
        {'name': 'Plomberie', 'description': 'Installation de la plomberie', 'order': 6},
        {'name': 'Finition', 'description': 'Finition des travaux', 'order': 7},
        {'name': 'Mobilier', 'description': 'Carrelage et finitions mobilières', 'order': 8},
    ]
    
    # Créer les phases : la première en IN_PROGRESS (en cours), les autres en PENDING (en attente)
    for phase_data in standard_phases:
        order = phase_data['order']
        Phase.objects.create(
            project=project,
            name=phase_data['name'],
            description=phase_data['description'],
            order=order,
            state=Phase.STATE_IN_PROGRESS if order == 1 else Phase.STATE_PENDING,  # La première phase commence en IN_PROGRESS (en cours), les autres en PENDING
            percent_complete=0.0,
            start_date=timezone.now().date() if order == 1 else None  # La première phase a une date de début immédiatement
        )


class TaskSerializer(serializers.ModelSerializer):
    class Meta:
        model = Task
        fields = ['id', 'name', 'description', 'order', 'state', 'created_at']


class PhaseSerializer(serializers.ModelSerializer):
    tasks = TaskSerializer(many=True, read_only=True)
    
    class Meta:
        model = Phase
        fields = ['id', 'name', 'description', 'order', 'start_date', 'end_date',
                  'state', 'percent_complete', 'tasks', 'created_at']


class ProjectMediaSerializer(serializers.ModelSerializer):
    file_url = serializers.SerializerMethodField()
    uploaded_by_name = serializers.CharField(source='uploaded_by.full_name', read_only=True)
    
    class Meta:
        model = ProjectMedia
        fields = ['id', 'project', 'phase', 'file', 'file_url', 'file_type',
                  'uploaded_by', 'uploaded_by_name', 'created_at']
        read_only_fields = ['id', 'uploaded_by', 'created_at']
    
    def get_file_url(self, obj):
        if obj.file:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.file.url)
        return None


class ProjectSerializer(serializers.ModelSerializer):
    client = UserSerializer(read_only=True)
    commercial = UserSerializer(read_only=True)
    phases = PhaseSerializer(many=True, read_only=True)
    current_phase_id = serializers.IntegerField(source='current_phase.id', read_only=True, allow_null=True)
    current_phase_name = serializers.CharField(source='current_phase.name', read_only=True, allow_null=True)
    client_id = serializers.IntegerField(write_only=True)
    commercial_id = serializers.IntegerField(write_only=True, required=False, allow_null=True)
    budget_formatted = serializers.SerializerMethodField()
    
    class Meta:
        model = Project
        fields = ['id', 'name', 'description', 'client', 'client_id', 'commercial', 'commercial_id',
                  'budget', 'budget_formatted', 'progress', 'date_start', 'date_end', 'state',
                  'payment_schedule', 'phases', 'current_phase_id', 'current_phase_name',
                  'created_at', 'updated_at']
        read_only_fields = ['id', 'progress', 'current_phase_id', 'current_phase_name', 'created_at', 'updated_at']
    
    def get_budget_formatted(self, obj):
        from core.utils import format_currency
        return format_currency(obj.budget)
    
    def create(self, validated_data):
        client_id = validated_data.pop('client_id')
        commercial_id = validated_data.pop('commercial_id', None)
        from apps.users.models import User
        
        validated_data['client'] = User.objects.get(id=client_id)
        if commercial_id:
            validated_data['commercial'] = User.objects.get(id=commercial_id)
        
        # Créer le projet
        project = super().create(validated_data)
        
        # Créer automatiquement les phases standardisées
        # Le signal post_save de Phase mettra à jour current_phase automatiquement
        create_standard_phases(project)
        
        # Mettre à jour current_phase après création des phases
        project.refresh_from_db()
        project.update_current_phase()
        
        return project

