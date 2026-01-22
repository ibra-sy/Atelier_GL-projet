# 🏗️ BuildManager Backend - Django REST API

Backend professionnel pour l'application mobile BuildManager - Italia Construction.

## 🚀 Démarrage Rapide

```bash
# 1. Cloner et entrer dans le dossier
cd backend

# 2. Créer l'environnement virtuel
python -m venv venv
source venv/bin/activate  # Linux/Mac
# ou
venv\Scripts\activate  # Windows

# 3. Installer les dépendances
pip install -r requirements.txt

# 4. Configurer les variables d'environnement
cp .env.example .env
# Éditer .env avec vos configurations

# 5. Migrations
python manage.py migrate

# 6. Créer un superutilisateur
python manage.py createsuperuser

# 7. Lancer le serveur
python manage.py runserver
```

## 📚 Documentation API

- Swagger UI: http://localhost:8000/api/schema/swagger-ui/
- ReDoc: http://localhost:8000/api/schema/redoc/

## 🐳 Docker

```bash
docker-compose up -d
```

## 📖 Voir mise_en_place.md pour la configuration complète

