"""
Pytest configuration and fixtures
"""
import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from apps.projects.models import Project
from apps.materials.models import MaterialCategory, MaterialLocation, Material

User = get_user_model()


@pytest.fixture
def api_client():
    """API client for testing"""
    return APIClient()


@pytest.fixture
def user(db):
    """Create a test user"""
    return User.objects.create_user(
        username='testuser',
        email='test@example.com',
        password='testpass123',
        first_name='Test',
        last_name='User',
        role='client'
    )


@pytest.fixture
def admin_user(db):
    """Create an admin user"""
    return User.objects.create_superuser(
        username='admin',
        email='admin@example.com',
        password='admin123',
        role='admin'
    )


@pytest.fixture
def commercial_user(db):
    """Create a commercial user"""
    return User.objects.create_user(
        username='commercial',
        email='commercial@example.com',
        password='commercial123',
        first_name='Commercial',
        last_name='User',
        role='commercial'
    )


@pytest.fixture
def authenticated_client(api_client, user):
    """Authenticated API client"""
    api_client.force_authenticate(user=user)
    return api_client


@pytest.fixture
def admin_client(api_client, admin_user):
    """Admin API client"""
    api_client.force_authenticate(user=admin_user)
    return api_client


@pytest.fixture
def commercial_client(api_client, commercial_user):
    """Commercial API client"""
    api_client.force_authenticate(user=commercial_user)
    return api_client


@pytest.fixture
def project(db, user, commercial_user):
    """Create a test project"""
    return Project.objects.create(
        name='Test Project',
        description='Test Description',
        client=user,
        commercial=commercial_user,
        budget=100000,
        state='active'
    )


@pytest.fixture
def material_category(db):
    """Create a test material category"""
    return MaterialCategory.objects.create(name='Carreaux')


@pytest.fixture
def material_location(db, material_category):
    """Create a test material location"""
    return MaterialLocation.objects.create(
        category=material_category,
        name='Salon'
    )


@pytest.fixture
def material(db, material_category, material_location):
    """Create a test material"""
    return Material.objects.create(
        category=material_category,
        location=material_location,
        name='Carreau Premium',
        price='15 000 FCFA/m²',
        available=True
    )

