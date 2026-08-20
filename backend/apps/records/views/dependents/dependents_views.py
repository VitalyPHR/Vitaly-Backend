from rest_framework import generics, permissions
from apps.users.models import Profile, ProfileTypes
from apps.users.serializers import ProfileSerializer  # Crie ou use um serializer existente
from apps.records.permissions import IsProfileOwner
from django.db import transaction


class DependentListCreateView(generics.ListCreateAPIView):
    """Listar e criar dependentes (crianças ou idosos)."""
    serializer_class = ProfileSerializer
    permission_classes = [permissions.IsAuthenticated, IsProfileOwner]

    def get_queryset(self):
        user = self.request.user
        return Profile.objects.filter(
            owner_user=user,
            profile_type__in=[ProfileTypes.DEPENDENTE_CRIANCA, ProfileTypes.DEPENDENTE_IDOSO]
        )

    @transaction.atomic
    def perform_create(self, serializer):
        # Garante que o owner é o usuário logado e o tipo é dependente
        profile_type = self.request.data.get('profile_type')

        if not profile_type:
            profile_type = ProfileTypes.DEPENDENTE_CRIANCA

        serializer.save(
            owner_user=self.request.user,
            profile_type=profile_type
        )


class DependentRetrieveUpdateDestroyView(generics.RetrieveUpdateDestroyAPIView):
    """Visualizar, atualizar ou deletar um dependente específico."""
    serializer_class = ProfileSerializer
    permission_classes = [permissions.IsAuthenticated, IsProfileOwner]
    queryset = Profile.objects.all()
    lookup_field = 'pk'

    def get_queryset(self):
        return Profile.objects.filter(
            owner_user=self.request.user,
            profile_type__in=[ProfileTypes.DEPENDENTE_CRIANCA, ProfileTypes.DEPENDENTE_IDOSO]
        )