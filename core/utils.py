"""
Core utilities
"""
from cryptography.fernet import Fernet
from django.conf import settings
import base64
import hashlib


def get_encryption_key():
    """Get or generate encryption key"""
    key = getattr(settings, 'ENCRYPTION_KEY', None)
    if not key:
        # Generate key from SECRET_KEY
        key = hashlib.sha256(settings.SECRET_KEY.encode()).digest()
        key = base64.urlsafe_b64encode(key)
    return key


def encrypt_phone(phone_number):
    """Encrypt phone number"""
    if not phone_number:
        return None
    f = Fernet(get_encryption_key())
    return f.encrypt(phone_number.encode()).decode()


def decrypt_phone(encrypted_phone):
    """Decrypt phone number"""
    if not encrypted_phone:
        return None
    try:
        f = Fernet(get_encryption_key())
        return f.decrypt(encrypted_phone.encode()).decode()
    except Exception:
        return None


def format_currency(amount):
    """Format amount in FCFA"""
    return f"{amount:,.0f} {settings.CURRENCY}".replace(',', ' ')


def calculate_project_progress(project):
    """Calculate project progress from phases"""
    phases = project.phases.all()
    if not phases.exists():
        return 0.0
    
    total_progress = sum(phase.percent_complete or 0 for phase in phases)
    return total_progress / phases.count()


def get_next_payment_date(project, last_payment_date=None):
    """Calculate next payment date based on schedule"""
    from dateutil.relativedelta import relativedelta
    
    if not last_payment_date:
        last_payment_date = project.date_start or project.created_at
    
    schedule = project.payment_schedule
    
    if schedule == 'monthly':
        return last_payment_date + relativedelta(months=1)
    elif schedule == 'quarterly':
        return last_payment_date + relativedelta(months=3)
    elif schedule == 'semiannual':
        return last_payment_date + relativedelta(months=6)
    
    return None

