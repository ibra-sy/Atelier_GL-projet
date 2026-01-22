"""
Custom validators for data validation and normalization
"""
import re
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
from rest_framework import serializers
from PIL import Image
import os


class EmailValidator:
    """Enhanced email validator"""
    
    EMAIL_REGEX = re.compile(
        r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    )
    
    @classmethod
    def validate(cls, email):
        """Validate email format"""
        if not email:
            raise ValidationError(_("L'email est requis"))
        
        email = email.strip().lower()
        
        if not cls.EMAIL_REGEX.match(email):
            raise ValidationError(_("Format d'email invalide"))
        
        if len(email) > 254:  # RFC 5321
            raise ValidationError(_("L'email est trop long (max 254 caractères)"))
        
        return email


class PhoneValidator:
    """Phone number validator for international format"""
    
    # Support various formats: +225, 00225, 225, etc.
    PHONE_REGEX = re.compile(r'^(\+?225|00225|225)?[0-9]{8,10}$')
    
    @classmethod
    def validate(cls, phone):
        """Validate and normalize phone number"""
        if not phone:
            return None
        
        # Remove spaces, dashes, dots
        phone = re.sub(r'[\s\-\.]', '', str(phone))
        
        if not cls.PHONE_REGEX.match(phone):
            raise ValidationError(
                _("Format de numéro de téléphone invalide. "
                  "Utilisez le format: +225XXXXXXXX ou 00225XXXXXXXX")
            )
        
        # Normalize to +225 format
        if phone.startswith('00225'):
            phone = '+225' + phone[5:]
        elif phone.startswith('225') and not phone.startswith('+225'):
            phone = '+225' + phone[3:]
        elif not phone.startswith('+'):
            phone = '+225' + phone
        
        return phone


class FileSizeValidator:
    """Validate file size"""
    
    def __init__(self, max_size_mb=10):
        self.max_size_mb = max_size_mb
        self.max_size_bytes = max_size_mb * 1024 * 1024
    
    def __call__(self, value):
        if value.size > self.max_size_bytes:
            raise ValidationError(
                _("Le fichier est trop volumineux. "
                  f"Taille maximale: {self.max_size_mb}MB")
            )


class ImageValidator:
    """Validate image files"""
    
    ALLOWED_FORMATS = ['JPEG', 'JPG', 'PNG', 'WEBP']
    ALLOWED_MIME_TYPES = ['image/jpeg', 'image/png', 'image/webp']
    
    def __init__(self, max_size_mb=10, min_width=None, min_height=None, max_width=None, max_height=None):
        self.max_size_mb = max_size_mb
        self.max_size_bytes = max_size_mb * 1024 * 1024
        self.min_width = min_width
        self.min_height = min_height
        self.max_width = max_width
        self.max_height = max_height
    
    def __call__(self, value):
        # Check file size
        if value.size > self.max_size_bytes:
            raise ValidationError(
                _("L'image est trop volumineuse. "
                  f"Taille maximale: {self.max_size_mb}MB")
            )
        
        # Check file extension
        ext = os.path.splitext(value.name)[1][1:].upper()
        if ext not in self.ALLOWED_FORMATS:
            raise ValidationError(
                _(f"Format d'image non autorisé. "
                  f"Formats acceptés: {', '.join(self.ALLOWED_FORMATS)}")
            )
        
        # Check MIME type
        if hasattr(value, 'content_type'):
            if value.content_type not in self.ALLOWED_MIME_TYPES:
                raise ValidationError(
                    _("Type MIME non autorisé pour les images")
                )
        
        # Validate image dimensions
        try:
            image = Image.open(value)
            width, height = image.size
            
            if self.min_width and width < self.min_width:
                raise ValidationError(
                    _(f"L'image est trop petite. "
                      f"Largeur minimale: {self.min_width}px")
                )
            
            if self.min_height and height < self.min_height:
                raise ValidationError(
                    _(f"L'image est trop petite. "
                      f"Hauteur minimale: {self.min_height}px")
                )
            
            if self.max_width and width > self.max_width:
                raise ValidationError(
                    _(f"L'image est trop grande. "
                      f"Largeur maximale: {self.max_width}px")
                )
            
            if self.max_height and height > self.max_height:
                raise ValidationError(
                    _(f"L'image est trop grande. "
                      f"Hauteur maximale: {self.max_height}px")
                )
            
            # Verify it's a valid image
            image.verify()
            
        except Exception as e:
            if isinstance(e, ValidationError):
                raise
            raise ValidationError(
                _("Le fichier n'est pas une image valide")
            )


class PDFValidator:
    """Validate PDF files"""
    
    def __init__(self, max_size_mb=10):
        self.max_size_mb = max_size_mb
        self.max_size_bytes = max_size_mb * 1024 * 1024
    
    def __call__(self, value):
        # Check file size
        if value.size > self.max_size_bytes:
            raise ValidationError(
                _("Le fichier PDF est trop volumineux. "
                  f"Taille maximale: {self.max_size_mb}MB")
            )
        
        # Check file extension
        ext = os.path.splitext(value.name)[1][1:].upper()
        if ext != 'PDF':
            raise ValidationError(_("Le fichier doit être un PDF"))
        
        # Check MIME type
        if hasattr(value, 'content_type'):
            if value.content_type != 'application/pdf':
                raise ValidationError(_("Type MIME invalide pour un PDF"))
        
        # Check PDF header (magic bytes)
        value.seek(0)
        header = value.read(4)
        value.seek(0)
        
        if header != b'%PDF':
            raise ValidationError(_("Le fichier n'est pas un PDF valide"))


class StringNormalizer:
    """Normalize string fields"""
    
    @staticmethod
    def normalize(value):
        """Trim and normalize whitespace"""
        if isinstance(value, str):
            return ' '.join(value.strip().split())
        return value
    
    @staticmethod
    def normalize_lower(value):
        """Normalize and lowercase"""
        if isinstance(value, str):
            return StringNormalizer.normalize(value).lower()
        return value


class PasswordValidator:
    """Password strength validator"""
    
    MIN_LENGTH = 8
    REQUIRE_UPPERCASE = True
    REQUIRE_LOWERCASE = True
    REQUIRE_DIGIT = True
    REQUIRE_SPECIAL = False
    
    @classmethod
    def validate(cls, password):
        """Validate password strength"""
        if not password:
            raise ValidationError(_("Le mot de passe est requis"))
        
        if len(password) < cls.MIN_LENGTH:
            raise ValidationError(
                _(f"Le mot de passe doit contenir au moins {cls.MIN_LENGTH} caractères")
            )
        
        if cls.REQUIRE_UPPERCASE and not re.search(r'[A-Z]', password):
            raise ValidationError(
                _("Le mot de passe doit contenir au moins une majuscule")
            )
        
        if cls.REQUIRE_LOWERCASE and not re.search(r'[a-z]', password):
            raise ValidationError(
                _("Le mot de passe doit contenir au moins une minuscule")
            )
        
        if cls.REQUIRE_DIGIT and not re.search(r'\d', password):
            raise ValidationError(
                _("Le mot de passe doit contenir au moins un chiffre")
            )
        
        if cls.REQUIRE_SPECIAL and not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
            raise ValidationError(
                _("Le mot de passe doit contenir au moins un caractère spécial")
            )
        
        return password

