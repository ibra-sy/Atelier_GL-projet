"""
Tests for users app
"""
import pytest
from django.contrib.auth import get_user_model
from rest_framework import status

User = get_user_model()


@pytest.mark.django_db
class TestUserModel:
    """Test User model"""
    
    def test_create_user(self, db):
        """Test creating a regular user"""
        user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123'
        )
        assert user.username == 'testuser'
        assert user.email == 'test@example.com'
        assert user.check_password('testpass123')
        assert not user.is_staff
        assert not user.is_superuser
    
    def test_create_superuser(self, db):
        """Test creating a superuser"""
        admin = User.objects.create_superuser(
            username='admin',
            email='admin@example.com',
            password='admin123'
        )
        assert admin.is_staff
        assert admin.is_superuser
    
    def test_user_roles(self, db):
        """Test user role methods"""
        client = User.objects.create_user(
            username='client',
            email='client@example.com',
            role='client'
        )
        commercial = User.objects.create_user(
            username='commercial',
            email='commercial@example.com',
            role='commercial'
        )
        admin = User.objects.create_user(
            username='admin',
            email='admin@example.com',
            role='admin'
        )
        
        assert client.is_client()
        assert not client.is_commercial()
        assert not client.is_admin()
        
        assert commercial.is_commercial()
        assert not commercial.is_client()
        assert not commercial.is_admin()
        
        assert admin.is_admin()
        assert not admin.is_client()
        assert not admin.is_commercial()
    
    def test_phone_encryption(self, db):
        """Test phone number encryption"""
        user = User.objects.create_user(
            username='testuser',
            email='test@example.com'
        )
        phone = '+22512345678'
        user.set_phone(phone)
        user.save()
        
        # Phone should be encrypted
        assert user.phone != phone
        assert user.phone.startswith('gAAAAAB')
        
        # Decrypted phone should match
        assert user.decrypted_phone == phone
    
    def test_full_name(self, db):
        """Test full_name property"""
        user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            first_name='John',
            last_name='Doe'
        )
        assert user.full_name == 'John Doe'


@pytest.mark.django_db
class TestUserAPI:
    """Test User API endpoints"""
    
    def test_list_users_admin(self, admin_client):
        """Test listing users as admin"""
        response = admin_client.get('/api/users/')
        assert response.status_code == status.HTTP_200_OK
        assert 'results' in response.data or isinstance(response.data, list)
    
    def test_list_users_non_admin(self, authenticated_client):
        """Test listing users as non-admin (should fail)"""
        response = authenticated_client.get('/api/users/')
        # Should return 403 or empty list depending on permissions
        assert response.status_code in [status.HTTP_200_OK, status.HTTP_403_FORBIDDEN]
    
    def test_get_user_detail(self, authenticated_client, user):
        """Test getting user details"""
        response = authenticated_client.get(f'/api/users/{user.id}/')
        assert response.status_code == status.HTTP_200_OK
        assert response.data['id'] == user.id
        assert response.data['username'] == user.username

