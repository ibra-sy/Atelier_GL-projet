"""
Development settings
"""
from .base import *
import os

DEBUG = True

ALLOWED_HOSTS = ['*']

# Development tools
INSTALLED_APPS += ['debug_toolbar']
MIDDLEWARE += ['debug_toolbar.middleware.DebugToolbarMiddleware']
INTERNAL_IPS = ['127.0.0.1', 'localhost']

# CORS for development
CORS_ALLOW_ALL_ORIGINS = True

# Email backend for development
# Par défaut on utilise le SMTP réel pour pouvoir tester l'envoi d'emails
# (Gmail avec les identifiants configurés dans base.py)
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'

# Disable security in development
SECURE_SSL_REDIRECT = False
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False

# Optimized Redis check: Single verification shared across Cache, Celery, and Channels
# This reduces startup time from ~3 seconds to ~0.2 seconds when Redis is unavailable
REDIS_AVAILABLE = False
REDIS_TIMEOUT = env.float('REDIS_TIMEOUT', default=0.2)  # 0.2s for dev, can be increased for production

# Skip Redis check if explicitly disabled (for faster dev startup)
if not env.bool('SKIP_REDIS_CHECK', default=False):
    try:
        import redis
        redis_client = redis.Redis(
            host=env('REDIS_HOST', default='localhost'),
            port=env.int('REDIS_PORT', default=6379),
            socket_connect_timeout=REDIS_TIMEOUT,
            socket_timeout=REDIS_TIMEOUT
        )
        redis_client.ping()
        REDIS_AVAILABLE = True
    except Exception as e:
        import sys
        print(f"⚠️  Redis non disponible ({type(e).__name__}) - Utilisation des fallbacks", file=sys.stderr)
        REDIS_AVAILABLE = False
else:
    import sys
    print("ℹ️  Vérification Redis désactivée (SKIP_REDIS_CHECK=true)", file=sys.stderr)

# Cache configuration
if REDIS_AVAILABLE:
    CACHES = {
        'default': {
            'BACKEND': 'django.core.cache.backends.redis.RedisCache',
            'LOCATION': f"redis://{env('REDIS_HOST', default='localhost')}:{env.int('REDIS_PORT', default=6379)}/1",
        }
    }
else:
    CACHES = {
        'default': {
            'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
            'LOCATION': 'buildmanager-cache',
        }
    }

# Celery configuration
if REDIS_AVAILABLE:
    CELERY_BROKER_URL = f"redis://{env('REDIS_HOST', default='localhost')}:{env.int('REDIS_PORT', default=6379)}/0"
    CELERY_RESULT_BACKEND = f"redis://{env('REDIS_HOST', default='localhost')}:{env.int('REDIS_PORT', default=6379)}/0"
else:
    CELERY_TASK_ALWAYS_EAGER = True
    CELERY_TASK_EAGER_PROPAGATES = True

# Channels configuration
if REDIS_AVAILABLE:
    CHANNEL_LAYERS = {
        'default': {
            'BACKEND': 'channels_redis.core.RedisChannelLayer',
            'CONFIG': {
                "hosts": [(env('REDIS_HOST', default='localhost'), env.int('REDIS_PORT', default=6379))],
            },
        },
    }
else:
    CHANNEL_LAYERS = {
        'default': {
            'BACKEND': 'channels.layers.InMemoryChannelLayer',
        },
    }

