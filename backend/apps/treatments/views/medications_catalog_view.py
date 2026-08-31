from rest_framework import generics, permissions, filters
from django_filters.rest_framework import DjangoFilterBackend
from apps.treatments.models import MedicationsCatalog
from apps.treatments.serializers import MedicationsCatalogSerializer

class MedicationsCatalogListView(generics.ListAPIView):
    """Lista e busca medicamentos no catálogo (apenas leitura)."""
    serializer_class = MedicationsCatalogSerializer
    permission_classes = [permissions.IsAuthenticated]  # Qualquer usuário logado pode consultar
    queryset = MedicationsCatalog.objects.all()
    filter_backends = [filters.SearchFilter]
    search_fields = ['commercial_name', 'active_principle']  # Busca por nome comercial ou princípio ativo