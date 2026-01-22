"""
Script pour créer un superutilisateur
"""
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.dev')
django.setup()

from apps.users.models import User

# Créer le superutilisateur
username = 'admin'
email = 'admin@buildmanager.com'
password = 'admin123'

if User.objects.filter(username=username).exists():
    print(f"L'utilisateur '{username}' existe déjà.")
    user = User.objects.get(username=username)
    user.set_password(password)
    user.is_staff = True
    user.is_superuser = True
    user.role = 'admin'
    user.save()
    print(f"Mot de passe mis à jour pour '{username}'")
else:
    user = User.objects.create_superuser(
        username=username,
        email=email,
        password=password,
        first_name='Admin',
        last_name='BuildManager',
        role='admin'
    )
    print(f"Superutilisateur '{username}' créé avec succès!")

print(f"\nIdentifiants de connexion:")
print(f"Username: {username}")
print(f"Email: {email}")
print(f"Password: {password}")
print(f"\nVous pouvez maintenant vous connecter à l'admin Django:")
print(f"http://localhost:8000/admin/")

