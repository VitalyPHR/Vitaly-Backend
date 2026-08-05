from dj_rest_auth.registration.views import RegisterView
from apps.sharing.models import AccessAuditLog, AuditAction
import logging
from common.services import log_audit_action
from django.db import transaction

logger = logging.getLogger(__name__)


class CustomRegisterView(RegisterView):
    
    @transaction.atomic
    def post(self, request, *args, **kwargs):
        # O serializer já cria usuário, perfil e consentimentos
        response = super().post(request, *args, **kwargs)

        if response.status_code == 204 and request.user:

            # Log de registro
            log_audit_action(
                acting_user=request.user,
                action=AuditAction.CRIACAO,
                resource_type='USER',
                resource_id=request.user.id,
                request=request
            )

            try:
                profile = request.user.owned_profiles.filter(profile_type='TITULAR').first()
                profile_data = {
                    'id': str(profile.id),
                    'full_name': profile.full_name,
                    'cpf': profile.cpf,
                    'gender_biologic': profile.gender_biologic,
                    'date_of_birth': profile.date_of_birth,
                } if profile else None
            except:
                profile_data = None

            user_data = {
                'id': str(request.user.id),
                'email': request.user.email,
                'role': request.user.role,
                'created_at': request.user.created_at,
                'profile': profile_data
            }
            # Monta resposta
            return Response(user_data, status=status.HTTP_201_CREATED)
            # Se algo deu errado, retorna a resposta original (que pode ser erro)
        return response