"""
Script de test pour l'envoi d'email de facture
Usage: python manage.py test_email_invoice [--payment-id PAYMENT_ID] [--email EMAIL]
"""
from django.core.management.base import BaseCommand, CommandError
from apps.payments.models import Payment
from apps.users.models import User
from apps.projects.models import Project
from django.utils import timezone
from decimal import Decimal
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Teste l\'envoi d\'email de facture pour un paiement'

    def add_arguments(self, parser):
        parser.add_argument(
            '--payment-id',
            type=int,
            help='ID du paiement existant à utiliser pour le test',
        )
        parser.add_argument(
            '--email',
            type=str,
            help='Email de destination pour le test (si différent de celui du client)',
        )
        parser.add_argument(
            '--create-test',
            action='store_true',
            help='Créer un paiement de test si aucun n\'existe',
        )

    def handle(self, *args, **options):
        payment_id = options.get('payment_id')
        test_email = options.get('email')
        create_test = options.get('create_test', False)

        self.stdout.write(self.style.SUCCESS('=' * 60))
        self.stdout.write(self.style.SUCCESS('Test d\'envoi d\'email de facture'))
        self.stdout.write(self.style.SUCCESS('=' * 60))

        # Récupérer ou créer un paiement
        payment = None
        if payment_id:
            try:
                payment = Payment.objects.get(id=payment_id)
                self.stdout.write(self.style.SUCCESS(f'✓ Paiement trouvé: ID {payment_id}'))
            except Payment.DoesNotExist:
                raise CommandError(f'Paiement avec ID {payment_id} non trouvé')
        else:
            # Chercher un paiement payé récent
            payment = Payment.objects.filter(status=Payment.STATUS_PAID).order_by('-paid_at').first()
            
            if not payment and create_test:
                self.stdout.write(self.style.WARNING('Aucun paiement trouvé, création d\'un paiement de test...'))
                payment = self._create_test_payment()
            elif not payment:
                raise CommandError(
                    'Aucun paiement trouvé. Utilisez --payment-id pour spécifier un paiement '
                    'ou --create-test pour créer un paiement de test.'
                )

        # Afficher les informations du paiement
        self.stdout.write('\n' + self.style.SUCCESS('Informations du paiement:'))
        self.stdout.write(f'  ID: {payment.id}')
        self.stdout.write(f'  Projet: {payment.project.name}')
        # Certains projets utilisent un champ full_name au lieu de get_full_name()
        client = payment.project.client
        client_name = getattr(client, 'full_name', None) or getattr(client, 'username', '')
        self.stdout.write(f'  Client: {client_name}')
        self.stdout.write(f'  Email client: {client.email}')
        self.stdout.write(f'  Montant: {payment.amount:,.0f} FCFA')
        self.stdout.write(f'  Statut: {payment.status}')
        if payment.phase:
            self.stdout.write(f'  Phase: {payment.phase.name}')
        
        # Vérifier que le paiement est payé
        if payment.status != Payment.STATUS_PAID:
            self.stdout.write(self.style.WARNING('⚠ Le paiement n\'est pas encore payé. Marquage comme payé...'))
            payment.status = Payment.STATUS_PAID
            payment.paid_at = timezone.now()
            payment.save()

        # Vérifier que le PDF existe
        self.stdout.write('\n' + self.style.SUCCESS('Vérification du PDF:'))
        if not payment.invoice_file:
            self.stdout.write(self.style.WARNING('⚠ Aucun PDF trouvé, génération...'))
            try:
                invoice_path = payment.generate_invoice()
                self.stdout.write(self.style.SUCCESS(f'✓ PDF généré: {invoice_path}'))
            except Exception as e:
                raise CommandError(f'Erreur lors de la génération du PDF: {e}')
        else:
            import os
            if os.path.exists(payment.invoice_file.path):
                self.stdout.write(self.style.SUCCESS(f'✓ PDF trouvé: {payment.invoice_file.path}'))
            else:
                self.stdout.write(self.style.WARNING('⚠ PDF non trouvé, régénération...'))
                try:
                    invoice_path = payment.generate_invoice()
                    self.stdout.write(self.style.SUCCESS(f'✓ PDF régénéré: {invoice_path}'))
                except Exception as e:
                    raise CommandError(f'Erreur lors de la régénération du PDF: {e}')

        # Vérifier l'email du client
        client_email = payment.project.client.email
        if not client_email:
            raise CommandError('Le client n\'a pas d\'email enregistré')

        # Utiliser l'email de test si fourni
        if test_email:
            self.stdout.write(self.style.WARNING(f'⚠ Utilisation de l\'email de test: {test_email}'))
            # Temporairement changer l'email du client pour le test
            original_email = client_email
            payment.project.client.email = test_email
            payment.project.client.save()

        # Envoyer l'email
        self.stdout.write('\n' + self.style.SUCCESS('Envoi de l\'email:'))
        from django.conf import settings
        self.stdout.write(f'  De: {settings.DEFAULT_FROM_EMAIL}')
        self.stdout.write(f'  À: {payment.project.client.email}')
        
        try:
            email_sent = payment.send_invoice_email()
            if email_sent:
                self.stdout.write(self.style.SUCCESS('\n✅ Email envoyé avec succès!'))
                self.stdout.write(f'   Vérifiez la boîte de réception de {payment.project.client.email}')
                self.stdout.write('   (N\'oubliez pas de vérifier les spams)')
            else:
                self.stdout.write(self.style.ERROR('\n❌ Échec de l\'envoi de l\'email'))
                self.stdout.write('   Consultez les logs pour plus de détails')
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'\n❌ Erreur lors de l\'envoi: {e}'))
            import traceback
            self.stdout.write(self.style.ERROR(traceback.format_exc()))
        finally:
            # Restaurer l'email original si on a utilisé un email de test
            if test_email:
                payment.project.client.email = original_email
                payment.project.client.save()

        self.stdout.write('\n' + self.style.SUCCESS('=' * 60))
        self.stdout.write(self.style.SUCCESS('Test terminé'))
        self.stdout.write(self.style.SUCCESS('=' * 60))

    def _create_test_payment(self):
        """Crée un paiement de test"""
        # Chercher un client avec email
        client = User.objects.filter(email__isnull=False).exclude(email='').first()
        if not client:
            raise CommandError('Aucun client avec email trouvé. Créez d\'abord un utilisateur avec email.')

        # Chercher un projet pour ce client
        project = Project.objects.filter(client=client).first()
        if not project:
            raise CommandError(f'Aucun projet trouvé pour le client {client.username}')

        # Chercher une phase
        phase = project.phases.first()
        
        # Créer un paiement de test
        payment = Payment.objects.create(
            project=project,
            phase=phase,
            amount=Decimal('100000'),
            description='Paiement de test pour vérification email',
            status=Payment.STATUS_PAID,
            method=Payment.METHOD_CARD,
            paid_at=timezone.now(),
        )

        self.stdout.write(self.style.SUCCESS(f'✓ Paiement de test créé: ID {payment.id}'))
        return payment
