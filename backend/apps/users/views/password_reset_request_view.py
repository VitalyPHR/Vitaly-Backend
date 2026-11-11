# apps/users/views/password_reset_request_view.py
from rest_framework.generics import GenericAPIView
from rest_framework.response import Response
from rest_framework import status
from apps.users.serializers import PasswordResetRequestSerializer
from apps.users.models import PasswordResetToken
from apps.users.tasks import send_password_reset_email
from django.contrib.auth import get_user_model
from common.services import log_audit_action
from apps.sharing.models import AuditAction
import logging

logger = logging.getLogger(__name__)
User = get_user_model()

class PasswordResetRequestView(GenericAPIView):
    serializer_class = PasswordResetRequestSerializer
    permission_classes = []  # público

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data['email']
        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            # Não revela se o email existe
            return Response({"detail": "Se o email existir, enviaremos um link de redefinição."}, status=status.HTTP_200_OK)
        log_audit_action(
            acting_user=user,
            profile=user.profile if hasattr(user, 'profile') else None,
            action=AuditAction.PASSWORD_RESET,
            resource_type='USER',
            resource_id=user.id,
            request=request
        )
        
        # Gera token
        reset_token = PasswordResetToken.generate_token(user)
        # Enfileira tarefa
        send_password_reset_email.delay(user.id, reset_token.token)

        return Response({"detail": "Se o email existir, enviaremos um link de redefinição."}, status=status.HTTP_200_OK)