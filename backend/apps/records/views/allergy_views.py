from difflib import get_close_matches

from django.db.models import Prefetch
from rest_framework import generics, serializers
from rest_framework.generics import get_object_or_404
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.records.models import Allergen, Allergy, AllergenMembership, MedicationIngredient
from apps.records.permissions import HasProfileAccess
from apps.records.serializers.allergy_serializer import AllergySerializer
from apps.treatments.models import MedicationsCatalog, normalize_principle
from apps.users.models import Profile


class AllergenCatalog(APIView):
    def get(self, request):
        key = normalize_principle(request.query_params.get('q', ''))[:255]
        terms = Allergen.objects.order_by('name', 'kind')
        matches = list(terms.filter(search_key__contains=key).values('id', 'name', 'kind')[:30])
        if not matches and len(key) >= 4:
            # Supply spelling suggestions only. The user selects the concept explicitly.
            similar = get_close_matches(key, terms.values_list('search_key', flat=True), n=5, cutoff=0.8)
            matches = list(terms.filter(search_key__in=similar).values('id', 'name', 'kind'))
        return Response(matches)


class AllergyList(generics.ListCreateAPIView):
    serializer_class = AllergySerializer
    permission_classes = [*APIView.permission_classes, HasProfileAccess]
    pagination_class = None

    def get_queryset(self):
        profile_id = serializers.UUIDField().run_validation(self.request.query_params.get('profile_id'))
        profile = get_object_or_404(Profile, pk=profile_id)
        self.check_object_permissions(self.request, profile)
        return Allergy.objects.filter(profile=profile).select_related('allergen').order_by('allergen_name', 'id')

    def perform_create(self, serializer):
        self.check_object_permissions(self.request, serializer.validated_data['profile'])
        serializer.save()


class AllergyDetail(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = AllergySerializer
    queryset = Allergy.objects.filter(profile__deleted_at__isnull=True).select_related('profile', 'allergen')
    permission_classes = AllergyList.permission_classes


class AllergyMedications(generics.GenericAPIView):
    queryset = AllergyDetail.queryset
    permission_classes = AllergyDetail.permission_classes
    pagination_class = PageNumberPagination

    def get(self, request, pk):
        allergy = self.get_object()
        concept = allergy.allergen
        sources = {}
        ingredients = MedicationIngredient.objects.none()
        if concept and concept.kind == Allergen.Kind.CLASS:
            # ATC classifies medicines therapeutically; it does not establish
            # that an allergy to a class applies to every member.
            sources = dict(AllergenMembership.objects.filter(
                group=concept, source__startswith='CLINICAL:'
            ).values_list('substance_id', 'source'))
            ingredients = MedicationIngredient.objects.filter(substance_id__in=sources)
        elif concept:
            ingredients = MedicationIngredient.objects.filter(substance=concept)

        meds = MedicationsCatalog.objects.filter(id__in=ingredients.values('medication_id')).prefetch_related(
            Prefetch('ingredient_links', queryset=ingredients.select_related('substance').order_by('substance__name'),
                     to_attr='matching_ingredients')
        ).order_by('commercial_name', 'id')
        results = []
        for med in self.paginate_queryset(meds):
            links = med.matching_ingredients
            evidence = [value for link in links for value in (link.source, sources.get(link.substance_id)) if value]
            reason = ('O ingrediente pertence à classe relatada, conforme a fonte indicada.'
                      if concept.kind == Allergen.Kind.CLASS else
                      'O medicamento contém a substância à qual você relatou alergia.')
            results.append({'id': med.pk, 'commercial_name': med.commercial_name,
                            'active_principle': med.active_principle,
                            'matched_substance': ', '.join(link.substance.name for link in links),
                            'reason': reason,
                            'source': ' · '.join(dict.fromkeys(evidence))})
        response = self.get_paginated_response(results)
        evaluable = concept and (concept.kind == Allergen.Kind.SUBSTANCE or bool(sources))
        response.data.update(coverage='partial' if evaluable else 'unidentified',
                             source='Catálogo de medicamentos do Vitaly' if evaluable else None)
        return response
