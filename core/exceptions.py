"""
Custom exception handlers with standardized error codes
"""
from rest_framework.views import exception_handler
from rest_framework.response import Response
from rest_framework import status
from rest_framework.exceptions import ValidationError, AuthenticationFailed, PermissionDenied, NotFound
import logging

logger = logging.getLogger(__name__)


# Standard error codes
class ErrorCodes:
    """Standard error codes for API responses"""
    # Validation errors
    INVALID_DATA = "INVALID_DATA"
    MISSING_FIELD = "MISSING_FIELD"
    INVALID_FORMAT = "INVALID_FORMAT"
    VALUE_TOO_LONG = "VALUE_TOO_LONG"
    VALUE_TOO_SHORT = "VALUE_TOO_SHORT"
    
    # Authentication errors
    AUTHENTICATION_FAILED = "AUTHENTICATION_FAILED"
    INVALID_CREDENTIALS = "INVALID_CREDENTIALS"
    TOKEN_EXPIRED = "TOKEN_EXPIRED"
    TOKEN_INVALID = "TOKEN_INVALID"
    
    # Authorization errors
    PERMISSION_DENIED = "PERMISSION_DENIED"
    INSUFFICIENT_PERMISSIONS = "INSUFFICIENT_PERMISSIONS"
    
    # Resource errors
    NOT_FOUND = "NOT_FOUND"
    ALREADY_EXISTS = "ALREADY_EXISTS"
    RESOURCE_CONFLICT = "RESOURCE_CONFLICT"
    
    # File errors
    FILE_TOO_LARGE = "FILE_TOO_LARGE"
    INVALID_FILE_TYPE = "INVALID_FILE_TYPE"
    FILE_UPLOAD_FAILED = "FILE_UPLOAD_FAILED"
    
    # Business logic errors
    BUSINESS_RULE_VIOLATION = "BUSINESS_RULE_VIOLATION"
    INVALID_STATE = "INVALID_STATE"
    
    # Server errors
    INTERNAL_ERROR = "INTERNAL_ERROR"
    SERVICE_UNAVAILABLE = "SERVICE_UNAVAILABLE"


def get_error_code(exception):
    """Map exception to error code"""
    if isinstance(exception, ValidationError):
        if 'required' in str(exception).lower():
            return ErrorCodes.MISSING_FIELD
        elif 'invalid' in str(exception).lower():
            return ErrorCodes.INVALID_FORMAT
        return ErrorCodes.INVALID_DATA
    
    if isinstance(exception, AuthenticationFailed):
        return ErrorCodes.AUTHENTICATION_FAILED
    
    if isinstance(exception, PermissionDenied):
        return ErrorCodes.PERMISSION_DENIED
    
    if isinstance(exception, NotFound):
        return ErrorCodes.NOT_FOUND
    
    return ErrorCodes.INTERNAL_ERROR


def format_validation_errors(detail):
    """Format DRF validation errors into a clean structure"""
    if isinstance(detail, dict):
        errors = {}
        for field, messages in detail.items():
            if isinstance(messages, list):
                errors[field] = messages[0] if messages else "Invalid value"
            else:
                errors[field] = str(messages)
        return errors
    elif isinstance(detail, list):
        return {"non_field_errors": detail[0] if detail else "Validation error"}
    return {"error": str(detail)}


def custom_exception_handler(exc, context):
    """
    Custom exception handler with standardized error format
    
    Returns:
        {
            "status": "error",
            "code": "ERROR_CODE",
            "message": "Human readable message",
            "details": {}  # Field-specific errors for validation
        }
    """
    response = exception_handler(exc, context)
    
    if response is not None:
        error_code = get_error_code(exc)
        
        # Get error message
        if hasattr(exc, 'detail'):
            if isinstance(exc.detail, (dict, list)):
                details = format_validation_errors(exc.detail)
                # Extract main message from first error
                if isinstance(exc.detail, dict) and exc.detail:
                    first_error = list(exc.detail.values())[0]
                    if isinstance(first_error, list) and first_error:
                        message = str(first_error[0])
                    else:
                        message = str(first_error)
                elif isinstance(exc.detail, list) and exc.detail:
                    message = str(exc.detail[0])
                else:
                    message = "Une erreur de validation est survenue"
            else:
                message = str(exc.detail)
                details = {}
        else:
            message = str(exc)
            details = {}
        
        # Special handling for specific exceptions
        if isinstance(exc, ValidationError):
            message = "Les données fournies sont invalides"
        elif isinstance(exc, AuthenticationFailed):
            message = "Authentification échouée. Vérifiez vos identifiants."
            error_code = ErrorCodes.INVALID_CREDENTIALS
        elif isinstance(exc, PermissionDenied):
            message = "Vous n'avez pas la permission d'effectuer cette action."
        elif isinstance(exc, NotFound):
            message = "La ressource demandée n'a pas été trouvée."
        
        custom_response_data = {
            'status': 'error',
            'code': error_code,
            'message': message,
            'details': details
        }
        
        # Log error with context
        logger.error(
            f"API Error: {error_code} - {message}",
            extra={
                'exception': str(exc),
                'error_code': error_code,
                'context': context,
                'details': details
            },
            exc_info=True
        )
        
        response.data = custom_response_data
    
    else:
        # Handle unhandled exceptions (500 errors)
        logger.exception(
            f"Unhandled exception: {exc}",
            extra={'context': context}
        )
        
        response = Response(
            {
                'status': 'error',
                'code': ErrorCodes.INTERNAL_ERROR,
                'message': 'Une erreur interne est survenue. Veuillez réessayer plus tard.',
                'details': {}
            },
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )
    
    return response
