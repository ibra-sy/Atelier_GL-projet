"""
Commande Django pour associer les anciens paiements aux phases correspondantes
"""
from django.core.management.base import BaseCommand
from apps.payments.models import Payment
from apps.projects.models import Phase


class Command(BaseCommand):
    help = 'Associe les anciens paiements (sans phase) aux phases correspondantes'

    def add_arguments(self, parser):
        parser.add_argument(
            '--project-id',
            type=int,
            help='Associer les paiements pour un projet spécifique',
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Afficher ce qui serait fait sans modifier la base de données',
        )

    def handle(self, *args, **options):
        project_id = options.get('project_id')
        dry_run = options.get('dry_run', False)

        # Récupérer tous les paiements sans phase associée
        payments_query = Payment.objects.filter(phase__isnull=True)
        if project_id:
            payments_query = payments_query.filter(project_id=project_id)

        payments = payments_query.order_by('project_id', 'created_at')

        if not payments.exists():
            self.stdout.write(self.style.SUCCESS('Aucun paiement sans phase trouvé.'))
            return

        self.stdout.write(f'Trouvé {payments.count()} paiement(s) sans phase associée.')

        associated_count = 0
        for payment in payments:
            project = payment.project
            
            # Chercher les phases complétées du projet dans l'ordre
            phases = Phase.objects.filter(
                project=project,
                state=Phase.STATE_COMPLETED
            ).order_by('order')
            
            # Chercher une phase qui correspond à la description du paiement
            matching_phase = None
            if "'" in payment.description:
                try:
                    phase_name = payment.description.split("'")[1]
                    matching_phase = phases.filter(name__icontains=phase_name).first()
                except:
                    pass
            
            # Si aucune correspondance par nom, prendre la première phase complétée
            # qui n'a pas encore de paiement payé associé
            if not matching_phase:
                matching_phase = phases.exclude(
                    payments__status=Payment.STATUS_PAID,
                    payments__phase__isnull=False
                ).first()
            
            if matching_phase:
                if not dry_run:
                    payment.phase = matching_phase
                    payment.save()
                self.stdout.write(
                    self.style.SUCCESS(
                        f'✓ Paiement #{payment.id} ({payment.amount} FCFA) associé à la phase "{matching_phase.name}" '
                        f'(projet: {project.name})'
                    )
                )
                associated_count += 1
            else:
                self.stdout.write(
                    self.style.WARNING(
                        f'⚠ Paiement #{payment.id} ({payment.amount} FCFA) non associé '
                        f'(projet: {project.name}) - aucune phase complétée disponible'
                    )
                )

        if dry_run:
            self.stdout.write(
                self.style.WARNING(
                    f'\nMode DRY-RUN: {associated_count} paiement(s) seraient associés.'
                )
            )
        else:
            self.stdout.write(
                self.style.SUCCESS(
                    f'\n{associated_count} paiement(s) associé(s) avec succès.'
                )
            )
