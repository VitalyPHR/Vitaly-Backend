from apps.sharing.models import AccessAuditLog, AuditAction
from django.contrib.auth import get_user_model

User = get_user_model()

def log_audit_action(acting_user, action, resource_type, resource_id=None, request=None):
    """
    Cria um registro de auditoria.
    """
    ip_address = None
    if request:
        ip_address = request.META.get('REMOTE_ADDR')
    AccessAuditLog.objects.create(
        acting_user=acting_user,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        ip_address=ip_address
    )