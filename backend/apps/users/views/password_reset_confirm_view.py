from rest_framework.generics import GenericAPIView
from rest_framework.response import Response
from rest_framework import status
from apps.users.serializers import PasswordResetConfirmSerializer
import logging

logger = logging.getLogger(__name__)

class PasswordResetConfirmView(GenericAPIView):
    serializer_class = PasswordResetConfirmSerializer
    permission_classes = []  # público

    def post(self, request, *args, **kwargs):
        logger.info("🔹 VIEW CUSTOMIZADA DE RESET CONFIRM FOI CHAMADA!")
        logger.info("🔹 DADOS RECEBIDOS: {}".format(request.data))
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        logger.info("🔹 USUÁRIO: {}".format(user.email))
        logger.info(f"Senha redefinida para usuário {user.email}")
        return Response({"detail": "Senha redefinida com sucesso."}, status=status.HTTP_200_OK)