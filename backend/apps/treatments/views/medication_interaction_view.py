from rest_framework import generics, permissions
from rest_framework.exceptions import ValidationError
from django.db.models import Q
from apps.treatments.models import MedicationInteraction, MedicationsCatalog, normalize_principle
from apps.treatments.serializers.medication_interaction_serializer import (
    MedicationInteractionSerializer,
)
from apps.treatments.pagination import CatalogPagination  # Seu paginador importado

class MedicationInteractionListView(generics.ListAPIView):
    """
    Lista interações medicamentosas com paginação.

    **Filtro obrigatório** (para evitar retornar 302.000 interações):
    - ?medication_id=<uuid> → todas as interações envolvendo este medicamento
    - ?principle=ibuprofeno → todas as interações do princípio ativo

    Filtros opcionais:
    - ?severity=GRAVE → apenas de uma severidade
    - ?page=2 → paginação
    - ?page_size=50 → customizar tamanho da página (máx 100)
    """
    serializer_class = MedicationInteractionSerializer
    permission_classes = [permissions.IsAuthenticated]
    # Ativa a paginação utilizando a sua classe customizada
    pagination_class = CatalogPagination

    def get_queryset(self):
        medication_id = self.request.query_params.get('medication_id')
        principle = self.request.query_params.get('principle')

        if not medication_id and not principle:
            raise ValidationError(
                "Informe ?medication_id= ou ?principle= para listar interações."
            )

        qs = MedicationInteraction.objects.select_related(
            'medication_a', 'medication_b'
        ).order_by('severity', 'medication_a__commercial_name')

        if medication_id:
            qs = qs.filter(
                Q(medication_a_id=medication_id) | Q(medication_b_id=medication_id)
            )

        if principle:
            normalized = normalize_principle(principle)
            qs = qs.filter(
                Q(medication_a__active_principle_normalized__icontains=principle) |
                Q(medication_b__active_principle_normalized__icontains=principle)
            )

        severity = self.request.query_params.get('severity')
        if severity:
            qs = qs.filter(severity=severity.upper())

        return qs