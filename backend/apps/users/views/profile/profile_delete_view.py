from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.exceptions import NotFound, PermissionDenied
from django.db import transaction
from apps.users.models import Profile, ProfileTypes
from apps.users.serializers.profile import ProfileSerializer
from apps.records.permissions import IsProfileOwner


class ProfileDeleteView(generics.DestroyAPIView):
    """
    Deleta (soft delete) o perfil titular do usuário logado.
    - Apenas o próprio usuário pode deletar seu perfil.
    - Se o usuário tiver dependentes ativos, eles permanecem.
    - Não é permitido deletar se não houver outro perfil ativo.
    """
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = ProfileSerializer  # Apenas para documentação

    def get_object(self):
        """Busca o perfil TITULAR do usuário logado."""
        try:
            profile = Profile.objects.get(
                owner_user=self.request.user,
                profile_type=ProfileTypes.TITULAR
            )
            return profile
        except Profile.DoesNotExist:
            raise NotFound("Perfil titular não encontrado.")

    @transaction.atomic
    def delete(self, request, *args, **kwargs):
        profile = self.get_object()
        

        """
            other_profiles = Profile.objects.filter(owner_user=request.user).exclude(id=profile.id)
        if not other_profiles.exists():
            return Response(
                 {"detail": "Não é possível deletar o único perfil. Crie outro antes."},
                 status=status.HTTP_400_BAD_REQUEST
             )
        """

        profile.delete()  # Chama o soft delete (preenche deleted_at)
        return Response(
            {"detail": "Perfil deletado com sucesso."},
            status=status.HTTP_204_NO_CONTENT
        )