from rest_framework import generics, permissions
from apps.treatments.models import Treatment, TreatmentSchedule
from apps.treatments.serializers import TreatmentSerializer, TreatmentScheduleSerializer
from apps.records.permissions import HasProfileAccess
from rest_framework.exceptions import PermissionDenied


class TreatmentListCreateView(generics.ListCreateAPIView):
    serializer_class = TreatmentSerializer
    permission_classes = [permissions.IsAuthenticated, HasProfileAccess]

    def get_queryset(self):
        # Filtra pelo perfil atual (ou por perfil passado na query)
        profile_id = self.request.query_params.get('profile_id')
        if profile_id:
            return Treatment.objects.filter(profile_id=profile_id)
        return Treatment.objects.filter(profile__owner_user=self.request.user)

    def perform_create(self, serializer):
        # Valida se o perfil pertence ao usuário
        profile = serializer.validated_data.get('profile')
        if profile.owner_user != self.request.user:
            raise PermissionDenied("Você não tem permissão para criar tratamentos para este perfil.")
            
        treatment = serializer.save()
        treatment.generate_schedules()


class TreatmentDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = TreatmentSerializer
    permission_classes = [permissions.IsAuthenticated, HasProfileAccess]
    queryset = Treatment.objects.all()
    lookup_field = 'id'