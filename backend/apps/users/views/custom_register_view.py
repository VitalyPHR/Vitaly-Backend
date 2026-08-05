from dj_rest_auth.registration.views import RegisterView
from apps.sharing.models import AccessAuditLog, AuditAction
import logging
from common.services import log_audit_action

logger = logging.getLogger(__name__)


class CustomRegisterView(RegisterView):
    def post(self, request, *args, **kwargs):
        # O serializer já cria usuário, perfil e consentimentos
        # Precisamos usar nosso serializer customizado de registro (que já implementamos)
        # Vamos chamar o pai
        response = super().post(request, *args, **kwargs)
        if response.status_code == 201 and hasattr(request, 'user'):
            # Log de registro
            log_audit_action(
                acting_user=request.user,
                action=AuditAction.CRIACAO,
                resource_type='USER',
                resource_id=request.user.id,
                request=request
            )
        return response