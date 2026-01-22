.PHONY: help install migrate run test clean

help:
	@echo "Commandes disponibles:"
	@echo "  make install    - Installer les dépendances"
	@echo "  make migrate    - Exécuter les migrations"
	@echo "  make run        - Lancer le serveur de développement"
	@echo "  make test       - Exécuter les tests"
	@echo "  make clean      - Nettoyer les fichiers temporaires"

install:
	pip install -r requirements.txt

migrate:
	python manage.py makemigrations
	python manage.py migrate

run:
	python manage.py runserver 0.0.0.0:8000

test:
	pytest

clean:
	find . -type d -name __pycache__ -exec rm -r {} +
	find . -type f -name "*.pyc" -delete

