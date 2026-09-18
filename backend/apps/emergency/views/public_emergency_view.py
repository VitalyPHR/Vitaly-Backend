from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.emergency.models import EmergencyProfile
from apps.emergency.serializers import EmergencyProfilePublicSerializer


class PublicEmergencyProfileView(APIView):
    """
    Acesso público à ficha crítica via token (QR Code).
    - Não requer autenticação.
    - Retorna APENAS dados críticos (RN02):
      tipo sanguíneo, alergias, doenças crônicas, contatos, etc.
    - Nunca retorna exames, receitas ou documentos.
    """
    permission_classes = [permissions.AllowAny]
    authentication_classes = []  # sem JWT

    def get(self, request, token):
        try:
            emergency_profile = EmergencyProfile.objects.get(
                public_token=token
            )
        except EmergencyProfile.DoesNotExist:
            return Response(
                {"detail": "Ficha de emergência não encontrada."},
                status=status.HTTP_404_NOT_FOUND
            )

        serializer = EmergencyProfilePublicSerializer(emergency_profile)
        return Response(serializer.data, status=status.HTTP_200_OK)