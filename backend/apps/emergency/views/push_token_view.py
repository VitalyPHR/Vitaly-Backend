from rest_framework import generics, permissions
from rest_framework.response import Response
from rest_framework import status

from apps.emergency.models import ExpoPushToken
from apps.emergency.serializers import ExpoPushTokenSerializer


class ExpoPushTokenRegisterView(generics.CreateAPIView):
    """
    Registra (ou atualiza) o token Expo do dispositivo do usuário logado.
    Chamado pelo app mobile após o login.
    """
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = ExpoPushTokenSerializer

    def post(self, request, *args, **kwargs):
        token = request.data.get('token')
        device_name = request.data.get('device_name', '')

        if not token:
            return Response(
                {'detail': 'Token é obrigatório.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        obj, created = ExpoPushToken.objects.update_or_create(
            token=token,
            defaults={
                'user': request.user,
                'device_name': device_name,
                'is_active': True,
            },
        )
        return Response(
            ExpoPushTokenSerializer(obj).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )