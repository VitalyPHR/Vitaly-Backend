from django.db import IntegrityError, transaction
from rest_framework import serializers

from apps.records.models import Allergy


class AllergySerializer(serializers.ModelSerializer):
    catalog_name = serializers.CharField(source='allergen.name', read_only=True, default=None)
    kind = serializers.CharField(source='allergen.kind', read_only=True, default=None)
    allergen_name = serializers.CharField(max_length=255, required=False, trim_whitespace=False)

    class Meta:
        model = Allergy
        fields = ('id', 'profile', 'allergen', 'allergen_name', 'catalog_name', 'kind',
                  'severity', 'reaction_notes', 'created_at')

    def validate(self, attrs):
        record = self.instance
        if record and 'profile' in attrs and attrs['profile'].pk != record.profile_id:
            raise serializers.ValidationError({'profile': 'O perfil não pode ser alterado.'})
        concept = attrs.get('allergen', record.allergen if record else None)
        if 'allergen_name' in attrs:
            if not attrs['allergen_name'].strip():
                raise serializers.ValidationError({'allergen_name': 'Informe um nome.'})
        elif concept and (not record or record.allergen_id != concept.id):
            attrs['allergen_name'] = concept.name
        elif not record or ('allergen' in attrs and not concept and record.allergen_id):
            raise serializers.ValidationError({'allergen_name': 'Informe o nome para Outro.'})
        profile = attrs.get('profile', record.profile if record else None)
        if profile and concept:
            existing = Allergy.objects.filter(profile=profile, allergen=concept)
            if record:
                existing = existing.exclude(pk=record.pk)
            if existing.exists():
                raise serializers.ValidationError({'allergen': 'Esta alergia já está cadastrada neste perfil.'})
        return attrs

    def save(self, **kwargs):
        try:
            with transaction.atomic():
                return super().save(**kwargs)
        except IntegrityError as exc:
            concept = self.validated_data.get('allergen', self.instance.allergen if self.instance else None)
            profile = self.validated_data.get('profile', self.instance.profile if self.instance else None)
            if (getattr(getattr(exc.__cause__, 'diag', None), 'constraint_name', None) == 'unique_active_profile_allergen'
                    or (concept and profile and Allergy.objects.filter(profile=profile, allergen=concept).exists())):
                raise serializers.ValidationError({'allergen': 'Esta alergia já está cadastrada neste perfil.'}) from exc
            raise
