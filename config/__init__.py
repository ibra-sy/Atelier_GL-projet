"""
Config package
"""
# Import Celery seulement si disponible (pour éviter les erreurs si non installé)
try:
    from .celery import app as celery_app
    __all__ = ('celery_app',)
except ImportError:
    celery_app = None
    __all__ = ()

