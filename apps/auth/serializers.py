"""
Authentication serializers with enhanced validation
"""
from rest_framework import serializers
from apps.users.models import User
from core.validators import PasswordValidator, EmailValidator, PhoneValidator, StringNormalizer
from core.serializer_fields import NormalizedEmailField, NormalizedCharField, PhoneField


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField(required=True, allow_blank=False)
    password = serializers.CharField(write_only=True, required=True, allow_blank=False)


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(
        write_only=True,
        required=True,
        validators=[PasswordValidator.validate]
    )
    password_confirm = serializers.CharField(write_only=True, required=False)
    email = NormalizedEmailField(required=True)
    first_name = NormalizedCharField(required=True, max_length=150)
    last_name = NormalizedCharField(required=True, max_length=150)
    phone = PhoneField(required=False, allow_blank=True, allow_null=True)
    
    class Meta:
        model = User
        fields = ['username', 'email', 'password', 'password_confirm', 'first_name', 'last_name', 'role', 'phone']
        extra_kwargs = {
            'username': {'required': True, 'max_length': 150},
        }
    
    def validate_username(self, value):
        """Normalize username"""
        username = StringNormalizer.normalize_lower(value)
        if User.objects.filter(username=username).exists():
            raise serializers.ValidationError("Ce nom d'utilisateur est déjà utilisé.")
        return username
    
    def validate_email(self, value):
        """Validate and normalize email"""
        email = EmailValidator.validate(value)
        if User.objects.filter(email=email).exists():
            raise serializers.ValidationError("Cet email est déjà utilisé.")
        return email
    
    def validate(self, attrs):
        """Validate password confirmation"""
        # Si password_confirm est fourni, vérifier qu'il correspond
        if 'password_confirm' in attrs and attrs.get('password_confirm'):
            if attrs['password'] != attrs['password_confirm']:
                raise serializers.ValidationError({
                    'password_confirm': "Les mots de passe ne correspondent pas"
                })
        
        # Force role to 'client' for new registrations (ignore role from request)
        # Tous les nouveaux utilisateurs sont automatiquement des clients
        attrs['role'] = 'client'
        if 'role' in attrs:
            attrs.pop('role')  # Remove role from request, force to 'client'
        
        return attrs
    
    def create(self, validated_data):
        """Create user with normalized data"""
        validated_data.pop('password_confirm', None)  # Remove if present
        password = validated_data.pop('password')
        phone = validated_data.pop('phone', None)
        
        # Force role to 'client' - tous les nouveaux utilisateurs sont des clients
        role = 'client'
        
        # Normalize username
        validated_data['username'] = StringNormalizer.normalize_lower(validated_data['username'])
        
        # Créer l'utilisateur avec le rôle 'client'
        user = User.objects.create_user(**validated_data)
        user.set_password(password)
        user.role = role  # Toujours 'client' pour les nouvelles inscriptions
        user.is_active = True  # Activer le compte immédiatement
        
        if phone:
            user.set_phone(phone)
        
        user.save()
        
        # Le compte est maintenant créé et peut être utilisé pour se connecter
        return user


class UserSerializer(serializers.ModelSerializer):
    full_name = serializers.ReadOnlyField()
    decrypted_phone = serializers.SerializerMethodField()
    
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name', 'full_name', 
                  'phone', 'decrypted_phone', 'avatar', 'role', 'date_joined']
        read_only_fields = ['id', 'date_joined']
    
    def get_decrypted_phone(self, obj):
        return obj.decrypted_phone

