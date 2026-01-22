"""
Projects app config
"""
from django.apps import AppConfig


class ProjectsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.projects'
    verbose_name = 'Projets'
    
    def ready(self):
        """Enregistrer les signaux quand l'app est prête"""
        import apps.projects.signals  # noqa

