"""
Custom serializer fields with automatic normalization
"""
from rest_framework import serializers
from core.validators import EmailValidator, PhoneValidator, StringNormalizer


class NormalizedEmailField(serializers.EmailField):
    """Email field with automatic normalization"""
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.validators.append(EmailValidator.validate)
    
    def to_internal_value(self, data):
        value = super().to_internal_value(data)
        return EmailValidator.validate(value)


class NormalizedCharField(serializers.CharField):
    """Char field with automatic normalization (trim, whitespace)"""
    
    def __init__(self, normalize=True, **kwargs):
        super().__init__(**kwargs)
        self.normalize = normalize
    
    def to_internal_value(self, data):
        value = super().to_internal_value(data)
        if self.normalize and isinstance(value, str):
            return StringNormalizer.normalize(value)
        return value


class PhoneField(serializers.CharField):
    """Phone field with validation and normalization"""
    
    def __init__(self, **kwargs):
        kwargs.setdefault('max_length', 20)
        super().__init__(**kwargs)
        # Ne pas ajouter le validateur ici, on le gère manuellement dans to_internal_value
    
    def to_internal_value(self, data):
        # Gérer les valeurs None, chaînes vides, etc.
        if data is None or (isinstance(data, str) and not data.strip()):
            # Si allow_null ou allow_blank est True, retourner None pour les valeurs vides
            if self.allow_null or self.allow_blank:
                return None
            return super().to_internal_value(data)
        
        value = super().to_internal_value(data)
        # Valider seulement si la valeur n'est pas vide
        if value and value.strip():
            return PhoneValidator.validate(value)
        # Retourner None pour les chaînes vides si allow_blank est True
        return None if self.allow_blank else value

