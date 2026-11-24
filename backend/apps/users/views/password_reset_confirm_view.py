from rest_framework.generics import GenericAPIView
from rest_framework.response import Response
from rest_framework import status
from apps.users.serializers import PasswordResetConfirmSerializer
import logging
from common.services import log_audit_action
from apps.sharing.models import AuditAction

logger = logging.getLogger(__name__)

class PasswordResetConfirmView(GenericAPIView):
    serializer_class = PasswordResetConfirmSerializer
    permission_classes = []  # público

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        log_audit_action(
            acting_user=user,
            profile=user.profile if hasattr(user, 'profile') else None,
            action=AuditAction.PASSWORD_RESET_CONFIRM,
            resource_type='USER',
            resource_id=user.id,
            request=request
        )

        return Response({"detail": "Senha redefinida com sucesso."}, status=status.HTTP_200_OK)
