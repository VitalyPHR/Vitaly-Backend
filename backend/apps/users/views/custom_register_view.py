from dj_rest_auth.registration.views import RegisterView
from apps.sharing.models import AccessAuditLog, AuditAction
import logging
from common.services import log_audit_action
from django.db import transaction
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from rest_framework import status

logger = logging.getLogger(__name__)


class CustomRegisterView(RegisterView):
    permission_classes = [AllowAny]
    
    @transaction.atomic
    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        user = serializer.save(request)

        # Após salvar, o usuário está criado, podemos logar
        log_audit_action(
            acting_user=user,  # usa o user retornado
            action=AuditAction.CRIACAO,
            resource_type='USER',
            resource_id=user.id,
            request=request
        )

        # Busca o perfil titular
        profile = user.owned_profiles.filter(profile_type='TITULAR').first()
        profile_data = None
        if profile:
            profile_data = {
                'id': str(profile.id),
                'full_name': profile.full_name,
                'cpf': profile.cpf,
                'gender_biologic': profile.gender_biologic,
                'date_of_birth': profile.date_of_birth,
            }

        user_data = {
            'id': str(user.id),
            'email': user.email,
            'role': user.role,
            'created_at': user.created_at,
            'profile': profile_data,
        }

        # Retorna 201 com os dados
        return Response(user_data, status=status.HTTP_201_CREATED)