"""
Commande Django pour initialiser les phases standardisées pour tous les projets existants
qui n'ont pas encore de phases.

Usage:
    python manage.py init_project_phases
    python manage.py init_project_phases --project-id 1  # Pour un projet spécifique
"""
from django.core.management.base import BaseCommand, CommandError
from apps.projects.models import Project, Phase
from apps.projects.serializers import create_standard_phases
from django.utils import timezone


class Command(BaseCommand):
    help = 'Initialise les phases standardisées pour les projets existants qui n\'ont pas de phases'

    def add_arguments(self, parser):
        parser.add_argument(
            '--project-id',
            type=int,
            help='ID d\'un projet spécifique à initialiser (optionnel)',
        )
        parser.add_argument(
            '--force',
            action='store_true',
            help='Réinitialiser les phases même si elles existent déjà',
        )

    def handle(self, *args, **options):
        project_id = options.get('project_id')
        force = options.get('force', False)

        if project_id:
            # Initialiser un projet spécifique
            try:
                project = Project.objects.get(id=project_id)
                self._init_phases_for_project(project, force)
            except Project.DoesNotExist:
                raise CommandError(f'Projet avec ID {project_id} non trouvé')
        else:
            # Initialiser tous les projets sans phases
            projects = Project.objects.all()
            if not force:
                # Filtrer seulement les projets sans phases
                projects = projects.filter(phases__isnull=True).distinct()
            
            total = projects.count()
            if total == 0:
                self.stdout.write(
                    self.style.SUCCESS('Aucun projet à initialiser.')
                )
                return

            self.stdout.write(f'Initialisation de {total} projet(s)...')
            
            initialized = 0
            skipped = 0
            
            for project in projects:
                if self._init_phases_for_project(project, force):
                    initialized += 1
                else:
                    skipped += 1

            self.stdout.write(
                self.style.SUCCESS(
                    f'\n✓ {initialized} projet(s) initialisé(s) avec succès'
                )
            )
            if skipped > 0:
                self.stdout.write(
                    self.style.WARNING(
                        f'⚠ {skipped} projet(s) ignoré(s) (phases déjà existantes)'
                    )
                )

    def _init_phases_for_project(self, project, force=False):
        """Initialise les phases pour un projet donné"""
        existing_phases_count = project.phases.count()
        
        if existing_phases_count > 0 and not force:
            self.stdout.write(
                self.style.WARNING(
                    f'  ⚠ Projet "{project.name}" (ID: {project.id}) a déjà {existing_phases_count} phase(s). Ignoré.'
                )
            )
            return False
        
        if existing_phases_count > 0 and force:
            # Supprimer les phases existantes
            self.stdout.write(
                f'  → Suppression des {existing_phases_count} phase(s) existante(s) pour le projet "{project.name}"...'
            )
            project.phases.all().delete()
        
        # Créer les phases standardisées
        self.stdout.write(
            f'  → Création des phases standardisées pour le projet "{project.name}" (ID: {project.id})...'
        )
        
        try:
            create_standard_phases(project)
            phases_count = project.phases.count()
            self.stdout.write(
                self.style.SUCCESS(
                    f'  ✓ {phases_count} phase(s) créée(s) avec succès'
                )
            )
            return True
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(
                    f'  ✗ Erreur lors de la création des phases: {e}'
                )
            )
            return False
