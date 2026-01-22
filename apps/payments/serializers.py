"""
Payment serializers
"""
from rest_framework import serializers
from apps.payments.models import Payment
from apps.projects.serializers import ProjectSerializer, PhaseSerializer
from apps.materials.serializers import ProjectMaterialSerializer


class PaymentSerializer(serializers.ModelSerializer):
    project_id = serializers.IntegerField(source='project.id', read_only=True)
    project_name = serializers.CharField(source='project.name', read_only=True)
    phase_id = serializers.IntegerField(source='phase.id', read_only=True, allow_null=True)
    phase_name = serializers.CharField(source='phase.name', read_only=True, allow_null=True)
    materials = ProjectMaterialSerializer(many=True, read_only=True)
    materials_count = serializers.SerializerMethodField()
    payment_type = serializers.SerializerMethodField()
    invoice_url = serializers.SerializerMethodField()
    amount = serializers.DecimalField(max_digits=15, decimal_places=2, coerce_to_string=False)
    
    class Meta:
        model = Payment
        fields = ['id', 'project', 'project_id', 'project_name', 'phase', 'phase_id', 'phase_name',
                  'materials', 'materials_count', 'payment_type', 'amount', 'description', 'status', 
                  'method', 'invoice_file', 'invoice_url', 'due_date', 'paid_at', 'created_at']
        read_only_fields = ['id', 'invoice_file', 'paid_at', 'created_at']
    
    def get_materials_count(self, obj):
        try:
            return obj.materials.count()
        except Exception:
            # Si la table payments_materials n'existe pas encore
            return 0
    
    def get_payment_type(self, obj):
        """Retourne 'phase' ou 'materials' selon le type de paiement"""
        if obj.phase:
            return 'phase'
        try:
            if obj.materials.exists():
                return 'materials'
        except Exception:
            # Si la table payments_materials n'existe pas encore
            pass
        return 'other'
    
    def get_invoice_url(self, obj):
        if obj.invoice_file:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.invoice_file.url)
        return None
    
    def to_representation(self, instance):
        """S'assurer que le montant est toujours sérialisé comme un nombre (float)"""
        # Gérer le cas où la table payments_materials n'existe pas encore
        try:
            representation = super().to_representation(instance)
        except Exception as e:
            # Si l'erreur vient de l'accès aux matériaux, créer une représentation sans materials
            from rest_framework import serializers as drf_serializers
            representation = {}
            representation['id'] = instance.id
            representation['project_id'] = instance.project.id
            representation['project_name'] = instance.project.name
            representation['phase_id'] = instance.phase.id if instance.phase else None
            representation['phase_name'] = instance.phase.name if instance.phase else None
            representation['amount'] = float(instance.amount)
            representation['description'] = instance.description
            representation['status'] = instance.status
            representation['method'] = instance.method
            representation['invoice_file'] = instance.invoice_file.url if instance.invoice_file else None
            representation['invoice_url'] = self.get_invoice_url(instance)
            representation['due_date'] = instance.due_date.isoformat() if instance.due_date else None
            representation['paid_at'] = instance.paid_at.isoformat() if instance.paid_at else None
            representation['created_at'] = instance.created_at.isoformat()
            representation['materials'] = []
            representation['materials_count'] = 0
            representation['payment_type'] = 'phase' if instance.phase else 'other'
        
        # Convertir le montant Decimal en float pour garantir la compatibilité JSON
        if 'amount' in representation and representation['amount'] is not None:
            if isinstance(representation['amount'], str):
                representation['amount'] = float(representation['amount'])
            elif hasattr(representation['amount'], '__float__'):
                representation['amount'] = float(representation['amount'])
        
        # S'assurer que materials est toujours une liste
        if 'materials' not in representation or representation['materials'] is None:
            representation['materials'] = []
        if 'materials_count' not in representation:
            representation['materials_count'] = 0
        if 'payment_type' not in representation:
            representation['payment_type'] = 'phase' if instance.phase else 'other'
        
        return representation

