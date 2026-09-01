from apps.treatments.serializers import TreatmentStockSerializer
from apps.treatments.models import Treatment
from rest_framework import permissions, generics
from apps.records.permissions import HasProfileAccess


class TreatmentStockView(generics.RetrieveAPIView):
    """
    Consulta o status do estoque de um tratamento.
    """
    serializer_class = TreatmentStockSerializer
    permission_classes = [permissions.IsAuthenticated, HasProfileAccess]
    queryset = Treatment.objects.all()
    lookup_field = 'id'