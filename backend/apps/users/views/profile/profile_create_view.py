from rest_framework import generics, permissions
from apps.users.serializers.profile import ProfileCreateSerializer
from apps.users.models import Profile, ProfileTypes


class ProfileCreateView(generics.CreateAPIView):
    """
    Cria um novo perfil (TITULAR ou DEPENDENTE).
    - Para TITULAR: apenas um ativo por usuário.
    - Para DEPENDENTE: múltiplos permitidos.
    """
    serializer_class = ProfileCreateSerializer
    permission_classes = [permissions.IsAuthenticated]

    def perform_create(self, serializer):
        # O owner_user já é definido pelo CurrentUserDefault no serializer
        serializer.save()