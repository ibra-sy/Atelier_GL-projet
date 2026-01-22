"""
Script pour créer manuellement la migration pour payments_materials
À exécuter après avoir activé l'environnement virtuel
"""
import os
import sys
import django

# Configuration Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.dev')
django.setup()

from django.core.management import call_command

# Créer la migration
print("Création de la migration pour payments.materials...")
call_command('makemigrations', 'payments', verbosity=2)

print("\nMigration créée avec succès!")
print("N'oubliez pas d'exécuter: python manage.py migrate")
