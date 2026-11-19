from django.urls import path
from apps.records.views.allergy_views import AllergyDetail, AllergyList, AllergyMedications, AllergenCatalog

urlpatterns = [
    path('', AllergyList.as_view(), name='allergy-list'),
    path('catalog/', AllergenCatalog.as_view(), name='allergen-catalog'),
    path('<uuid:pk>/', AllergyDetail.as_view(), name='allergy-detail'),
    path('<uuid:pk>/medications/', AllergyMedications.as_view(), name='allergy-medications'),
]
