"""
Projects views
"""
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.db.models import Q
from apps.projects.models import Project, Phase, ProjectMedia
from apps.projects.serializers import ProjectSerializer, PhaseSerializer, ProjectMediaSerializer
from apps.projects.permissions import IsProjectClient, IsProjectCommercial, IsAdminOrProjectMember


class ProjectViewSet(viewsets.ModelViewSet):
    """Project CRUD"""
    serializer_class = ProjectSerializer
    permission_classes = [IsAuthenticated, IsAdminOrProjectMember]
    filterset_fields = ['state', 'client', 'commercial']
    search_fields = ['name', 'description']
    
    def get_queryset(self):
        user = self.request.user
        queryset = Project.objects.select_related('client', 'commercial').prefetch_related('phases')
        
        if user.is_admin():
            return queryset
        elif user.is_commercial():
            return queryset.filter(commercial=user)
        elif user.is_client():
            return queryset.filter(client=user)
        return Project.objects.none()
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context
    
    def perform_create(self, serializer):
        serializer.save()
    
    def retrieve(self, request, *args, **kwargs):
        """Récupère un projet et crée automatiquement les phases si elles n'existent pas"""
        instance = self.get_object()
        
        # Si le projet n'a pas de phases, les créer automatiquement
        if instance.phases.count() == 0:
            from apps.projects.serializers import create_standard_phases
            create_standard_phases(instance)
            # Recharger l'instance pour inclure les phases
            instance.refresh_from_db()
        
        serializer = self.get_serializer(instance)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'], url_path='init-phases')
    def init_phases(self, request, pk=None):
        """
        Initialise les phases standardisées pour un projet.
        Utile pour les projets existants qui n'ont pas encore de phases.
        """
        project = self.get_object()
        
        # Vérifier si des phases existent déjà
        existing_phases_count = project.phases.count()
        force = request.data.get('force', False)
        
        if existing_phases_count > 0 and not force:
            return Response({
                'error': f'Le projet a déjà {existing_phases_count} phase(s). Utilisez "force": true pour réinitialiser.',
                'existing_phases': existing_phases_count
            }, status=status.HTTP_400_BAD_REQUEST)
        
        if existing_phases_count > 0 and force:
            # Supprimer les phases existantes
            project.phases.all().delete()
        
        # Créer les phases standardisées
        from apps.projects.serializers import create_standard_phases
        try:
            create_standard_phases(project)
            project.refresh_from_db()
            serializer = self.get_serializer(project)
            return Response({
                'success': True,
                'message': f'{project.phases.count()} phase(s) créée(s) avec succès',
                'project': serializer.data
            }, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({
                'error': f'Erreur lors de la création des phases: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class PhaseListView(viewsets.ReadOnlyModelViewSet):
    """List phases for a project"""
    serializer_class = PhaseSerializer
    permission_classes = [IsAuthenticated, IsAdminOrProjectMember]
    
    def get_queryset(self):
        project_id = self.kwargs['project_id']
        return Phase.objects.filter(project_id=project_id).prefetch_related('tasks').order_by('order')
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context


class PhaseViewSet(viewsets.ModelViewSet):
    """Phase CRUD"""
    serializer_class = PhaseSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        user = self.request.user
        queryset = Phase.objects.select_related('project')
        
        if user.is_admin():
            return queryset
        elif user.is_commercial():
            return queryset.filter(project__commercial=user)
        elif user.is_client():
            return queryset.filter(project__client=user)
        return Phase.objects.none()
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context
    
    @action(detail=True, methods=['post'])
    def complete(self, request, pk=None):
        """
        Marquer une phase comme terminée (Admin/Commercial uniquement).
        Requiert un montant pour créer le paiement.
        Une fois terminée, le client peut payer cette phase.
        """
        from django.utils import timezone
        from apps.payments.models import Payment
        from decimal import Decimal, InvalidOperation
        
        if not (request.user.is_admin() or request.user.is_commercial()):
            return Response(
                {'error': 'Seuls les administrateurs et commerciaux peuvent terminer une phase'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        phase = self.get_object()
        
        # Vérifier que le montant est fourni
        amount = request.data.get('amount')
        if not amount:
            return Response(
                {'error': 'Le montant de la phase est requis'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            amount_decimal = Decimal(str(amount))
            if amount_decimal <= 0:
                return Response(
                    {'error': 'Le montant doit être supérieur à 0'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        except (InvalidOperation, ValueError):
            return Response(
                {'error': 'Montant invalide'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Vérifier que la phase précédente est complétée et payée (si elle existe)
        # Pour la première phase (order = 1), on peut toujours la valider
        import logging
        logger = logging.getLogger(__name__)
        logger.info(f"[VALIDATION] Phase {phase.name} (ID: {phase.id}, order: {phase.order}, state: {phase.state}) pour projet {phase.project.name}")
        
        if phase.order > 1:
            previous_phase = Phase.objects.filter(
                project=phase.project,
                order=phase.order - 1
            ).first()
            
            if previous_phase:
                logger.info(f"[VALIDATION] Phase precedente: {previous_phase.name} (ID: {previous_phase.id}, order: {previous_phase.order}, state: {previous_phase.state})")
                
                # La phase précédente doit être complétée
                if previous_phase.state != Phase.STATE_COMPLETED:
                    logger.warning(f"[VALIDATION] Phase precedente {previous_phase.name} n'est pas completee (state: {previous_phase.state})")
                    return Response(
                        {'error': f'La phase précédente "{previous_phase.name}" doit être complétée avant de terminer celle-ci. État actuel: {previous_phase.get_state_display()}'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                
                # Vérifier que la phase précédente a été payée
                # IMPORTANT: Chercher UNIQUEMENT les paiements avec phase associée et status PAID
                # Ne pas accepter les anciens paiements sans phase pour éviter les faux positifs
                previous_payment = Payment.objects.filter(
                    project=phase.project,
                    phase=previous_phase,
                    status=Payment.STATUS_PAID
                ).first()
                
                logger.info(f"[VALIDATION] Paiement pour phase precedente: {'Trouve' if previous_payment else 'Non trouve'}")
                
                # Si aucun paiement avec phase payé, refuser la validation
                if not previous_payment:
                    logger.warning(f"[VALIDATION] Aucun paiement paye trouve pour la phase precedente {previous_phase.name}")
                    return Response(
                        {'error': f'La phase précédente "{previous_phase.name}" doit être payée par le client avant de terminer celle-ci. Le client doit d\'abord payer la phase précédente.'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
        
        # Vérifier que la phase actuelle est en PENDING, IN_PROGRESS ou ON_HOLD
        # Une phase peut être validée si elle est en PENDING (pas encore commencée), IN_PROGRESS (en cours de travail)
        # ou ON_HOLD (en attente de paiement - cas de re-validation)
        logger.info(f"[VALIDATION] Etat de la phase actuelle: {phase.state} (order: {phase.order})")
        
        if phase.state not in [Phase.STATE_PENDING, Phase.STATE_IN_PROGRESS, Phase.STATE_ON_HOLD]:
            logger.warning(f"[VALIDATION] Phase {phase.name} n'est pas en PENDING ou IN_PROGRESS (state: {phase.state})")
            return Response(
                {'error': f'La phase "{phase.name}" ne peut pas être validée. État actuel: {phase.get_state_display()}. Seules les phases en attente ou en cours peuvent être validées.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Vérifier que la phase n'est pas déjà complétée
        if phase.state == Phase.STATE_COMPLETED:
            # Vérifier s'il existe déjà un paiement pour cette phase
            existing_payment = Payment.objects.filter(
                project=phase.project,
                phase=phase,
                status=Payment.STATUS_PENDING
            ).first()
            
            if existing_payment:
                return Response(
                    {'error': f'La phase "{phase.name}" est déjà complétée et un paiement est en attente. Le client doit d\'abord payer ce paiement.'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            else:
                return Response(
                    {'error': f'La phase "{phase.name}" est déjà complétée.'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        # Vérifier qu'il n'existe pas déjà un paiement en attente pour cette phase
        existing_payment = Payment.objects.filter(
            project=phase.project,
            phase=phase,
            status=Payment.STATUS_PENDING
        ).first()
        
        if existing_payment:
            return Response(
                {'error': f'Un paiement est déjà en attente pour la phase "{phase.name}". Le client doit d\'abord payer ce paiement.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # IMPORTANT: Après validation admin, la phase passe en ON_HOLD (en attente de paiement)
        # Seulement après le paiement du client, la phase passera en COMPLETED et la suivante sera activée
        
        # IMPORTANT: Après validation admin, la phase passe en ON_HOLD (en attente de paiement)
        # Seulement après le paiement du client, la phase passera en COMPLETED et la suivante sera activée
        
        # Si la phase était en PENDING ou IN_PROGRESS, la mettre en ON_HOLD (en attente de paiement)
        old_state = phase.state
        if phase.state in [Phase.STATE_PENDING, Phase.STATE_IN_PROGRESS]:
            phase.state = Phase.STATE_ON_HOLD
            if not phase.start_date:
                phase.start_date = timezone.now().date()
            # Sauvegarder la phase avec update_fields pour déclencher le signal
            phase.save(update_fields=['state', 'start_date'])
            logger.info(f"[VALIDATION] Phase {phase.name} (ID: {phase.id}) passe de {old_state} à {Phase.STATE_ON_HOLD}")
        elif phase.state == Phase.STATE_ON_HOLD:
            # Phase déjà en ON_HOLD (cas où admin re-valide), s'assurer qu'elle a une start_date
            if not phase.start_date:
                phase.start_date = timezone.now().date()
                phase.save(update_fields=['start_date'])
            logger.info(f"[VALIDATION] Phase {phase.name} (ID: {phase.id}) est deja en {Phase.STATE_ON_HOLD}, start_date mise a jour")
        
        # Créer un paiement en attente pour le client
        payment = Payment.objects.create(
            project=phase.project,
            phase=phase,
            amount=amount_decimal,
            description=f"Paiement pour la phase '{phase.name}' du projet '{phase.project.name}'",
            status=Payment.STATUS_PENDING,
            due_date=timezone.now().date() + timezone.timedelta(days=7)  # Échéance dans 7 jours
        )
        
        # IMPORTANT: Recharger le paiement depuis la DB pour s'assurer qu'il a bien un ID et toutes les données
        payment.refresh_from_db()
        
        logger.info(f"[VALIDATION] Paiement PENDING cree pour phase {phase.name} (ID: {phase.id}): Payment ID={payment.id}, Amount={amount_decimal}, Status={payment.status}, Phase ID={payment.phase_id if payment.phase else None}")
        
        # Vérifier que le paiement a bien été créé avec un ID
        if not payment.id:
            logger.error(f"[VALIDATION] ERREUR: Le paiement n'a pas d'ID après création!")
            return Response(
                {'error': 'Erreur lors de la création du paiement. Veuillez réessayer.'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        
        # Vérifier que le paiement est bien lié à la phase
        if payment.phase_id != phase.id:
            logger.error(f"[VALIDATION] ERREUR: Le paiement n'est pas correctement lié à la phase! Payment.phase_id={payment.phase_id}, Phase.id={phase.id}")
            return Response(
                {'error': 'Erreur lors de la création du paiement. Veuillez réessayer.'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        
        # Mettre à jour le progrès du projet
        # Le signal post_save de Phase mettra à jour current_phase automatiquement
        phase.project.save()
        
        # IMPORTANT: Recharger la phase depuis la DB pour garantir qu'on retourne l'état le plus récent
        # Cela garantit que le state ON_HOLD est bien retourné dans la réponse
        phase.refresh_from_db()
        logger.info(f"[VALIDATION] Phase rechargée depuis DB: {phase.name} (ID: {phase.id}), state={phase.state}")
        
        serializer = self.get_serializer(phase)
        from apps.payments.serializers import PaymentSerializer
        payment_serializer = PaymentSerializer(payment, context={'request': request})
        
        # Vérifier que le serializer contient bien l'ID
        payment_data = payment_serializer.data
        if 'id' not in payment_data or payment_data['id'] is None:
            logger.error(f"[VALIDATION] ERREUR: Le serializer ne contient pas l'ID du paiement! Payment data: {payment_data}")
            return Response(
                {'error': 'Erreur lors de la sérialisation du paiement. Veuillez réessayer.'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        
        logger.info(f"[VALIDATION] Reponse preparee: Payment ID={payment_data.get('id')}, Phase ID={payment_data.get('phase_id')}, Status={payment_data.get('status')}, Amount={payment_data.get('amount')}")
        
        # Vérifier que le montant est bien dans payment_data
        if 'amount' not in payment_data or payment_data['amount'] is None:
            logger.error(f"[VALIDATION] ERREUR: Le montant n'est pas dans payment_data! Payment data: {payment_data}")
            # Forcer l'ajout du montant si absent
            payment_data['amount'] = str(amount_decimal)
        else:
            logger.info(f"[VALIDATION] ✅ Montant present dans payment_data: {payment_data['amount']} (type: {type(payment_data['amount'])})")
        
        return Response({
            'success': True,
            'message': f'Phase "{phase.name}" validée. Un paiement de {amount_decimal:,.0f} FCFA a été créé pour le client. La phase sera marquée comme terminée une fois le paiement effectué.',
            'phase': serializer.data,
            'payment': payment_data  # Utiliser payment_data au lieu de payment_serializer.data pour être sûr
        })


class ProjectMediaView(viewsets.ModelViewSet):
    """Project media management"""
    serializer_class = ProjectMediaSerializer
    permission_classes = [IsAuthenticated, IsAdminOrProjectMember]
    
    def get_queryset(self):
        project_id = self.kwargs['project_id']
        return ProjectMedia.objects.filter(project_id=project_id).select_related('uploaded_by')
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context
    
    def perform_create(self, serializer):
        project_id = self.kwargs['project_id']
        serializer.save(project_id=project_id, uploaded_by=self.request.user)


class ProjectMaterialsView(viewsets.ReadOnlyModelViewSet):
    """Project materials"""
    permission_classes = [IsAuthenticated, IsAdminOrProjectMember]
    
    def get_queryset(self):
        project_id = self.kwargs['project_id']
        from apps.materials.models import ProjectMaterial
        return ProjectMaterial.objects.filter(
            project_id=project_id
        ).select_related('material', 'material__category', 'material__location')
    
    def get_serializer_class(self):
        from apps.materials.serializers import ProjectMaterialSerializer
        return ProjectMaterialSerializer
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context


class ValidateMaterialsView(viewsets.ViewSet):
    """Validate materials for a project"""
    permission_classes = [IsAuthenticated, IsProjectClient]
    
    def create(self, request, project_id=None):
        """Validate materials selected by client"""
        from apps.materials.models import ProjectMaterial, Material
        from django.utils import timezone
        
        project = Project.objects.get(id=project_id)
        materials_data = request.data.get('materials', {})
        
        # Structure: {"category": {"location": "material_id"}}
        validated_materials = []
        for category_name, locations in materials_data.items():
            for location_name, material_id in locations.items():
                try:
                    material = Material.objects.get(id=material_id)
                    project_material, created = ProjectMaterial.objects.get_or_create(
                        project=project,
                        material=material,
                        defaults={
                            'validated_by_client': True,
                            'validated_at': timezone.now()
                        }
                    )
                    if not created:
                        project_material.validated_by_client = True
                        project_material.validated_at = timezone.now()
                        project_material.save()
                    validated_materials.append(project_material.id)
                except Material.DoesNotExist:
                    continue
        
        return Response({
            'success': True,
            'message': f'{len(validated_materials)} matériaux validés avec succès',
            'validated_count': len(validated_materials)
        }, status=status.HTTP_200_OK)
    
    def validated(self, request, project_id=None):
        """Get validated materials for a project"""
        from apps.materials.models import ProjectMaterial
        from apps.materials.serializers import ProjectMaterialSerializer
        
        validated = ProjectMaterial.objects.filter(
            project_id=project_id,
            validated_by_client=True
        ).select_related('material', 'material__category', 'material__location')
        
        serializer = ProjectMaterialSerializer(validated, many=True, context={'request': request})
        return Response(serializer.data)
    
    def proposed(self, request, project_id=None):
        """Get materials proposed by commercial (not yet validated by client)"""
        from apps.materials.models import ProjectMaterial
        from apps.materials.serializers import ProjectMaterialSerializer
        
        proposed = ProjectMaterial.objects.filter(
            project_id=project_id,
            proposed_by_commercial=True,
            validated_by_client=False
        ).select_related('material', 'material__category', 'material__location')
        
        serializer = ProjectMaterialSerializer(proposed, many=True, context={'request': request})
        return Response(serializer.data)
    
    def accept_or_reject(self, request, project_id=None):
        """Accept or reject proposed materials"""
        from apps.materials.models import ProjectMaterial
        from django.utils import timezone
        
        project = Project.objects.get(id=project_id)
        material_ids = request.data.get('material_ids', [])
        action = request.data.get('action', 'accept')  # 'accept' or 'reject'
        
        if action not in ['accept', 'reject']:
            return Response(
                {'error': 'Action must be "accept" or "reject"'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        materials = ProjectMaterial.objects.filter(
            project=project,
            id__in=material_ids,
            proposed_by_commercial=True,
            validated_by_client=False
        )
        
        count = 0
        for pm in materials:
            if action == 'accept':
                pm.validated_by_client = True
                pm.validated_at = timezone.now()
            else:  # reject
                pm.proposed_by_commercial = False
                pm.proposed_at = None
            pm.save()
            count += 1
        
        return Response({
            'success': True,
            'message': f'{count} matériau(x) {"accepté(s)" if action == "accept" else "rejeté(s)"}',
            'count': count
        }, status=status.HTTP_200_OK)


class CreateMaterialPaymentView(viewsets.ViewSet):
    """Create payment for validated materials"""
    permission_classes = [IsAuthenticated, IsProjectClient]
    
    def create(self, request, project_id=None):
        """Create a payment for validated materials"""
        from apps.payments.models import Payment
        from apps.materials.models import ProjectMaterial
        from django.utils import timezone
        from decimal import Decimal
        import re
        
        project = Project.objects.get(id=project_id)
        
        # Récupérer les matériaux validés
        validated_materials = ProjectMaterial.objects.filter(
            project=project,
            validated_by_client=True
        ).select_related('material', 'material__category', 'material__location')
        
        if not validated_materials.exists():
            return Response(
                {'error': 'Aucun matériau validé pour ce projet'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Vérifier qu'il n'existe pas déjà un paiement en attente pour ces matériaux
        existing_payment = Payment.objects.filter(
            project=project,
            phase__isnull=True,
            materials__in=validated_materials,
            status=Payment.STATUS_PENDING
        ).first()
        
        if existing_payment:
            return Response(
                {'error': 'Un paiement est déjà en attente pour ces matériaux'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Calculer le montant total
        total_amount = Decimal('0.0')
        material_names = []
        for pm in validated_materials:
            material = pm.material
            # Extraire le prix du format "16 375 FCFA/m²"
            price_str = material.price.replace('FCFA', '').replace(' ', '').replace(',', '')
            # Extraire le nombre
            price_match = re.search(r'[\d.]+', price_str)
            if price_match:
                try:
                    price_value = Decimal(price_match.group(0))
                    total_amount += price_value
                    material_names.append(f"{material.category.name} - {material.location.name} - {material.name}")
                except:
                    pass
        
        if total_amount == Decimal('0.0'):
            return Response(
                {'error': 'Impossible de calculer le montant total des matériaux'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Créer le paiement
        payment = Payment.objects.create(
            project=project,
            phase=None,  # Pas de phase pour les paiements de matériaux
            amount=total_amount,
            description=f"Paiement pour les matériaux du projet '{project.name}'",
            status=Payment.STATUS_PENDING,
            due_date=timezone.now().date() + timezone.timedelta(days=7)
        )
        
        # Lier les matériaux au paiement
        payment.materials.set(validated_materials)
        payment.refresh_from_db()
        
        # Générer la facture
        try:
            payment.generate_invoice()
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Error generating invoice for material payment: {e}")
        
        from apps.payments.serializers import PaymentSerializer
        serializer = PaymentSerializer(payment, context={'request': request})
        
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class ProjectPaymentsView(viewsets.ReadOnlyModelViewSet):
    """Project payments"""
    permission_classes = [IsAuthenticated, IsAdminOrProjectMember]
    
    def get_queryset(self):
        project_id = self.kwargs['project_id']
        user = self.request.user
        from apps.payments.models import Payment
        
        # Vérifier que le projet existe et que l'utilisateur y a accès
        try:
            project = Project.objects.get(id=project_id)
        except Project.DoesNotExist:
            return Payment.objects.none()
        
        # Vérifier les permissions : admin, commercial du projet, ou client du projet
        if not user.is_admin():
            if user.is_commercial() and project.commercial != user:
                return Payment.objects.none()
            elif user.is_client() and project.client != user:
                return Payment.objects.none()
        
        # Retourner tous les paiements (phases et matériaux)
        # Note: prefetch_related('materials') peut échouer si la migration n'est pas appliquée
        try:
            queryset = Payment.objects.filter(
                project_id=project_id
            ).select_related('project', 'phase', 'project__client', 'project__commercial').prefetch_related('materials', 'materials__material', 'materials__material__category', 'materials__material__location')
        except Exception:
            # Fallback si la table payments_materials n'existe pas encore
            queryset = Payment.objects.filter(
                project_id=project_id
            ).select_related('project', 'phase', 'project__client', 'project__commercial')
        
        # Log pour déboguer
        import logging
        logger = logging.getLogger(__name__)
        logger.info(f"[PROJECT_PAYMENTS] User={user.username}, Project ID={project_id}, Client={project.client.username if project.client else None}, Payments count={queryset.count()}")
        
        return queryset
    
    def get_serializer_class(self):
        from apps.payments.serializers import PaymentSerializer
        return PaymentSerializer
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context


class ProjectReportsView(viewsets.ModelViewSet):
    """Project reports"""
    permission_classes = [IsAuthenticated, IsProjectCommercial]
    
    def get_queryset(self):
        project_id = self.kwargs['project_id']
        from apps.reports.models import Report
        return Report.objects.filter(project_id=project_id).select_related('created_by').prefetch_related('files')
    
    def get_serializer_class(self):
        from apps.reports.serializers import ReportSerializer
        return ReportSerializer
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context
    
    def perform_create(self, serializer):
        project_id = self.kwargs['project_id']
        serializer.save(project_id=project_id, created_by=self.request.user)


class ProposeMaterialsView(viewsets.ViewSet):
    """Propose validated materials to company (commercial only)"""
    permission_classes = [IsAuthenticated, IsProjectCommercial]
    
    def create(self, request, project_id=None):
        """Mark validated materials as proposed to company"""
        from apps.materials.models import ProjectMaterial
        from django.utils import timezone
        
        project = Project.objects.get(id=project_id)
        validated_materials = ProjectMaterial.objects.filter(
            project=project,
            validated_by_client=True
        )
        
        count = 0
        for pm in validated_materials:
            pm.proposed_by_commercial = True
            pm.proposed_at = timezone.now()
            pm.save()
            count += 1
        
        return Response({
            'success': True,
            'message': f'{count} matériaux proposés à l\'entreprise',
            'proposed_count': count
        }, status=status.HTTP_200_OK)


class NextPaymentDateView(viewsets.ViewSet):
    """Get next payment date"""
    permission_classes = [IsAuthenticated, IsAdminOrProjectMember]
    
    def retrieve(self, request, project_id=None):
        from core.utils import get_next_payment_date
        from apps.payments.models import Payment
        
        project = Project.objects.get(id=project_id)
        
        # Get last payment date
        last_payment = Payment.objects.filter(
            project=project,
            status='paid'
        ).order_by('-paid_at').first()
        
        last_payment_date = last_payment.paid_at if last_payment else None
        next_date = get_next_payment_date(project, last_payment_date)
        
        return Response({
            'next_payment_date': next_date.isoformat() if next_date else None,
            'last_payment_date': last_payment_date.isoformat() if last_payment_date else None
        })
