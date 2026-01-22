"""
Payments views
"""
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.http import FileResponse
from apps.payments.models import Payment
from apps.payments.serializers import PaymentSerializer
from apps.payments.permissions import IsPaymentOwner


class PaymentViewSet(viewsets.ModelViewSet):
    """Payment CRUD"""
    serializer_class = PaymentSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ['project', 'status', 'method']
    
    def get_queryset(self):
        user = self.request.user
        # Retourner tous les paiements (phases et matériaux)
        # Note: prefetch_related('materials') peut échouer si la migration n'est pas appliquée
        try:
            queryset = Payment.objects.select_related('project', 'phase', 'project__client', 'project__commercial').prefetch_related('materials', 'materials__material', 'materials__material__category', 'materials__material__location')
        except Exception:
            # Fallback si la table payments_materials n'existe pas encore
            queryset = Payment.objects.select_related('project', 'phase', 'project__client', 'project__commercial')
        
        # Gérer le filtre project_id si fourni (pour compatibilité avec le frontend)
        project_id = self.request.query_params.get('project_id')
        if project_id:
            try:
                queryset = queryset.filter(project_id=int(project_id))
            except (ValueError, TypeError):
                pass  # Ignorer si project_id n'est pas un entier valide
        
        if user.is_admin():
            result = queryset
        elif user.is_commercial():
            result = queryset.filter(project__commercial=user)
        elif user.is_client():
            result = queryset.filter(project__client=user)
        else:
            result = Payment.objects.none()
        
        # Log pour déboguer
        import logging
        logger = logging.getLogger(__name__)
        logger.info(f"[PAYMENTS_LIST] User={user.username}, User type={'admin' if user.is_admin() else 'commercial' if user.is_commercial() else 'client' if user.is_client() else 'unknown'}, Project ID filter={project_id}, Payments count={result.count()}")
        if result.exists():
            for payment in result[:3]:  # Log les 3 premiers paiements
                logger.info(f"[PAYMENTS_LIST] Payment ID={payment.id}, Project ID={payment.project_id}, Project={payment.project.name}, Client={payment.project.client.username if payment.project.client else None}, Phase ID={payment.phase_id}, Status={payment.status}")
        
        return result
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context
    
    def perform_create(self, serializer):
        """
        Empêcher la création directe de paiements via l'API.
        Les paiements doivent être créés uniquement lors de la validation d'une phase par admin/commercial.
        """
        # Seuls les admins et commerciaux peuvent créer des paiements directement
        # (pour la validation de phase)
        if not (self.request.user.is_admin() or self.request.user.is_commercial()):
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied('Les clients ne peuvent pas créer de paiements directement. Les paiements sont créés automatiquement lors de la validation d\'une phase par l\'admin/commercial.')
        
        payment = serializer.save()
        # Generate invoice
        try:
            payment.generate_invoice()
        except Exception as e:
            # Log error but don't fail payment creation
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Error generating invoice: {e}")
    
    @action(detail=True, methods=['post'])
    def simulate(self, request, pk=None):
        """
        Simule un paiement - marque le paiement comme payé et génère la facture.
        Vérifie que la phase liée est terminée avant de permettre le paiement.
        """
        from django.utils import timezone
        from apps.projects.models import Phase
        
        try:
            payment = self.get_object()
            
            # Vérifier que l'utilisateur est le client du projet
            if payment.project.client != request.user:
                return Response(
                    {'error': 'Vous n\'êtes pas autorisé à payer ce projet'},
                    status=status.HTTP_403_FORBIDDEN
                )
            
            # Vérifier que le paiement n'est pas déjà payé
            if payment.status == Payment.STATUS_PAID:
                return Response(
                    {'error': 'Ce paiement a déjà été effectué'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Si le paiement est lié à une phase, vérifier que la phase est en ON_HOLD (en attente de paiement)
            # La phase passe en ON_HOLD quand l'admin la valide, et le client peut payer
            # IMPORTANT: Recharger la phase depuis la DB pour avoir l'état le plus récent
            phase = None
            if payment.phase_id:
                try:
                    phase = Phase.objects.get(id=payment.phase_id)
                    if phase.state != Phase.STATE_ON_HOLD:
                        return Response(
                            {'error': f'La phase "{phase.name}" doit être validée par l\'admin/commercial (ON_HOLD - en attente de paiement) avant de pouvoir payer. État actuel: {phase.get_state_display()}'},
                            status=status.HTTP_400_BAD_REQUEST
                        )
                except Phase.DoesNotExist:
                    return Response(
                        {'error': 'La phase associée au paiement n\'existe plus'},
                        status=status.HTTP_404_NOT_FOUND
                    )
            
            # Simuler le paiement
            payment.status = Payment.STATUS_PAID
            payment.paid_at = timezone.now()
            payment.method = request.data.get('method', Payment.METHOD_CARD)
            
            # Si c'est un paiement mobile money, créer une transaction avec les informations
            if payment.method == Payment.METHOD_MOBILE_MONEY:
                provider = request.data.get('provider', 'unknown')
                phone_number = request.data.get('phone_number', '')
                
                # Créer une transaction mobile money pour tracer le paiement
                from apps.payments.models import PaymentTransaction
                import uuid
                
                transaction = PaymentTransaction.objects.create(
                    payment=payment,
                    transaction_id=f"MM_{uuid.uuid4().hex[:16].upper()}",
                    provider=provider,
                    amount=payment.amount,
                    status=PaymentTransaction.STATUS_COMPLETED,
                    provider_response={
                        'provider': provider,
                        'phone_number': phone_number,
                        'method': 'mobile_money',
                    },
                    completed_at=timezone.now()
                )
                
                import logging
                logger = logging.getLogger(__name__)
                logger.info(f"[PAYMENT] Transaction mobile money créée: ID={transaction.id}, Provider={provider}, Phone={phone_number}")
            
            payment.save()
            
            # Recharger le paiement depuis la base pour s'assurer qu'il est bien sauvegardé
            payment.refresh_from_db()
            
            # Générer la facture PDF
            import logging
            logger = logging.getLogger(__name__)
            invoice_generated = False
            try:
                invoice_path = payment.generate_invoice()
                logger.info(f"[PAYMENT] Facture PDF générée avec succès pour le paiement {payment.id} à {invoice_path}")
                invoice_generated = True
            except Exception as e:
                logger.error(f"[PAYMENT] Erreur lors de la génération de la facture: {e}", exc_info=True)
                # Même si la génération avancée échoue, le fallback devrait avoir généré un PDF simple
                # Vérifier si un fichier existe quand même
                payment.refresh_from_db()
                if payment.invoice_file and payment.invoice_file.name:
                    logger.warning(f"[PAYMENT] PDF généré en mode fallback pour le paiement {payment.id}")
                    invoice_generated = True
            
            # Envoyer la facture par email au client (seulement si le PDF a été généré)
            if invoice_generated:
                try:
                    email_sent = payment.send_invoice_email()
                    if email_sent:
                        logger.info(f"[PAYMENT] Email de facture envoyé avec succès pour le paiement {payment.id}")
                    else:
                        logger.warning(f"[PAYMENT] Échec de l'envoi de l'email pour le paiement {payment.id}")
                except Exception as e:
                    import logging
                    logger = logging.getLogger(__name__)
                    logger.error(f"[PAYMENT] Erreur lors de l'envoi de l'email: {e}", exc_info=True)
                    # Ne pas bloquer le paiement si l'email échoue
            else:
                logger.warning(f"[PAYMENT] Impossible d'envoyer l'email car la facture n'a pas pu être générée pour le paiement {payment.id}")
            
            # Activer la phase suivante après paiement
            # IMPORTANT: Seuls les paiements avec phase associée peuvent activer la phase suivante
            if payment.phase_id and phase:
                try:
                    # Recharger la phase depuis la DB pour avoir l'état le plus récent
                    phase.refresh_from_db()
                    # Recharger le projet aussi pour avoir les données à jour
                    project = payment.project.__class__.objects.get(pk=payment.project_id)
                    
                    import logging
                    logger = logging.getLogger(__name__)
                    logger.info(f"[PAYMENT] Verification activation phase suivante - Phase: {phase.name} (ID: {phase.id}, order: {phase.order}, state: {phase.state}), Payment: {payment.id} (status: {payment.status})")
                    
                    # Vérifier que ce paiement est maintenant payé
                    if payment.status == Payment.STATUS_PAID:
                        # Vérifier que tous les paiements de cette phase sont payés
                        phase_payments = Payment.objects.filter(
                            phase=phase,
                            project=project
                        )
                        pending_payments_count = phase_payments.filter(status=Payment.STATUS_PENDING).count()
                        paid_payments_count = phase_payments.filter(status=Payment.STATUS_PAID).count()
                        
                        logger.info(f"[PAYMENT] Paiements de la phase {phase.name}: Total={phase_payments.count()}, Pending={pending_payments_count}, Paid={paid_payments_count}")
                        
                        # Si tous les paiements sont payés (pas de paiements en attente)
                        if pending_payments_count == 0:
                            # IMPORTANT: Marquer la phase comme COMPLETED maintenant que le client a payé
                            if phase.state != Phase.STATE_COMPLETED:
                                phase.state = Phase.STATE_COMPLETED
                                phase.percent_complete = 100.0
                                if not phase.end_date:
                                    phase.end_date = timezone.now().date()
                                # Sauvegarder avec update_fields pour déclencher correctement le signal
                                phase.save(update_fields=['state', 'percent_complete', 'end_date'])
                                
                                logger.info(f"[PAYMENT] Phase {phase.name} marquee comme COMPLETED apres paiement du client")
                            
                            # Maintenant que la phase est COMPLETED, activer automatiquement la phase suivante
                            # Chercher la première phase qui n'est pas encore COMPLETED (peut être PENDING, IN_PROGRESS ou ON_HOLD)
                            next_phase = Phase.objects.filter(
                                project=project,
                                order__gt=phase.order,
                                state__in=[Phase.STATE_PENDING, Phase.STATE_IN_PROGRESS, Phase.STATE_ON_HOLD]
                            ).order_by('order').first()
                            
                            if next_phase:
                                # Activer automatiquement la phase suivante - elle passe en IN_PROGRESS si elle était PENDING
                                # Si elle était déjà IN_PROGRESS ou ON_HOLD, on ne change rien (elle est déjà active)
                                if next_phase.state == Phase.STATE_PENDING:
                                    next_phase.state = Phase.STATE_IN_PROGRESS
                                    if not next_phase.start_date:
                                        next_phase.start_date = timezone.now().date()
                                    # Sauvegarder avec update_fields pour déclencher correctement le signal
                                    update_fields = ['state']
                                    if next_phase.start_date:
                                        update_fields.append('start_date')
                                    next_phase.save(update_fields=update_fields)
                                    
                                    logger.info(f"[PAYMENT] Phase suivante activee automatiquement: {next_phase.name} (ID: {next_phase.id}, order: {next_phase.order}, state: {next_phase.state}) pour le projet {project.name} apres paiement de la phase {phase.name}")
                                else:
                                    logger.info(f"[PAYMENT] Phase suivante deja activee: {next_phase.name} (ID: {next_phase.id}, order: {next_phase.order}, state: {next_phase.state}) pour le projet {project.name}")
                            else:
                                # Projet terminé - toutes les phases sont complétées
                                logger.info(f"[PAYMENT] Toutes les phases sont terminees pour le projet {project.name}. Phase finale: {phase.name} (order: {phase.order})")
                        else:
                            # Il reste des paiements en attente pour cette phase
                            logger.info(f"[PAYMENT] Phase {phase.name} - Il reste {pending_payments_count} paiement(s) en attente. La phase sera marquee comme COMPLETED quand tous les paiements seront payes.")
                    else:
                        # Le paiement n'est pas encore payé
                        logger.warning(f"[PAYMENT] Paiement {payment.id} n'est pas encore paye (status: {payment.status})")
                except Phase.DoesNotExist:
                    import logging
                    logger = logging.getLogger(__name__)
                    logger.warning(f"[PAYMENT] Phase {payment.phase_id} non trouvee pour le paiement {payment.id}")
            
            # Mettre à jour le progrès du projet
            payment.project.refresh_from_db()
            payment.project.save()
            
            # Préparer le message de réponse
            message = 'Paiement effectué avec succès.'
            if payment.phase_id:
                try:
                    paid_phase = Phase.objects.get(id=payment.phase_id)
                    next_phase = Phase.objects.filter(
                        project=paid_phase.project,
                        order__gt=paid_phase.order,
                        state=Phase.STATE_IN_PROGRESS
                    ).order_by('order').first()
                    if next_phase:
                        message = f'Paiement effectué avec succès. La phase suivante "{next_phase.name}" a été activée automatiquement.'
                except Phase.DoesNotExist:
                    pass
            
            serializer = self.get_serializer(payment)
            return Response({
                'success': True,
                'message': message,
                'payment': serializer.data
            })
            
        except Payment.DoesNotExist:
            return Response(
                {'error': 'Paiement non trouvé'},
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Error simulating payment: {e}")
            return Response(
                {'error': f'Erreur lors du traitement du paiement: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class InvoiceView(viewsets.ViewSet):
    """Download invoice PDF"""
    permission_classes = [IsAuthenticated, IsPaymentOwner]
    
    def retrieve(self, request, pk):
        payment = Payment.objects.get(pk=pk)
        if not payment.invoice_file:
            payment.generate_invoice()
        
        return FileResponse(
            open(payment.invoice_file.path, 'rb'),
            content_type='application/pdf',
            filename=f'invoice_{payment.id}.pdf'
        )


class UpdatePaymentStatusView(viewsets.ViewSet):
    """Update payment status (admin only)"""
    permission_classes = [IsAuthenticated]
    
    def update(self, request, pk):
        from django.utils import timezone
        from rest_framework.permissions import IsAdminUser
        if not request.user.is_admin():
            return Response({'error': 'Permission denied'}, status=status.HTTP_403_FORBIDDEN)
        
        payment = Payment.objects.get(pk=pk)
        payment.status = request.data.get('status', payment.status)
        if payment.status == 'paid' and not payment.paid_at:
            payment.paid_at = timezone.now()
        payment.save()
        
        return Response(PaymentSerializer(payment).data)
    
    def partial_update(self, request, pk):
        """Alias for update to support PATCH"""
        return self.update(request, pk)
