from apps.sharing.models import AccessAuditLog, AuditAction

def _get_client_ip(request):
    if not request:
        return None
    xff = request.META.get('HTTP_X_FORWARDED_FOR')
    if xff:
        return xff.split(',')[0].strip()[:45]
    return request.META.get('REMOTE_ADDR')

def log_audit_action(acting_user, profile, action, resource_type, resource_id=None, request=None):
    """
    Cria um registro de auditoria.
    """
    
    AccessAuditLog.objects.create(
        acting_user=acting_user,
        profile=profile,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        ip_address=_get_client_ip(request)
    )