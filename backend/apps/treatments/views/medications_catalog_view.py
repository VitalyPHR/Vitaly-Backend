from rest_framework import generics, permissions, filters
from apps.treatments.models import MedicationsCatalog
from apps.treatments.serializers import MedicationsCatalogSerializer
from apps.treatments.pagination import CatalogPagination


class MedicationsCatalogListView(generics.ListAPIView):
    """
    Lista e busca medicamentos do catálogo com paginação.

    Query params:
    - ?search=ibuprofeno      → busca por nome comercial ou princípio ativo
    - ?page=2                 → página (page size = 20)
    - ?page_size=50           → customizar tamanho (máx 100)
    - ?product_type=SIMILAR   → filtra por tipo
    - ?prescription_type=SEM_TARJA → filtra por tarja
    """
    serializer_class = MedicationsCatalogSerializer
    permission_classes = [permissions.IsAuthenticated]
    queryset = MedicationsCatalog.objects.all().order_by('commercial_name')
    pagination_class = CatalogPagination
    filter_backends = [filters.SearchFilter]
    search_fields = ['commercial_name', 'active_principle']

    def get_queryset(self):
        qs = super().get_queryset()
        product_type = self.request.query_params.get('product_type')
        if product_type:
            qs = qs.filter(product_type=product_type)
        prescription_type = self.request.query_params.get('prescription_type')
        if prescription_type:
            qs = qs.filter(prescription_type=prescription_type)
        return qs