import datetime

from django.db import IntegrityError

from apps.users.models import (
    Profile,
    ProfileTypes,
    GenderBiologic,
    ViewModePreferences,
)

from apps.records.tests.base import BaseRecordsTestCase


class ProfileModelTest(BaseRecordsTestCase):

    def test_profile_creation(self):

        self.assertEqual(
            self.profile.view_mode_preference,
            ViewModePreferences.PADRAO
        )

        self.assertEqual(
            self.profile.full_name,
            "João Silva"
        )

        self.assertIsNotNone(self.profile.id)


    def test_profile_cpf_unique_constraint(self):

        with self.assertRaises(IntegrityError):

            Profile.objects.create(
                owner_user=self.user_owner,
                profile_type=ProfileTypes.DEPENDENTE_CRIANCA,
                full_name="João Filho",
                cpf="12345678901",
                gender_biologic=GenderBiologic.MASCULINO,
                date_of_birth=datetime.date(2015,5,5)
            )


    def test_profile_multiple_null_cpfs_allowed(self):

        profile1 = Profile.objects.create(
            owner_user=self.user_owner,
            profile_type=ProfileTypes.DEPENDENTE_CRIANCA,
            full_name="Sem CPF 1",
            cpf=None,
            gender_biologic=GenderBiologic.FEMININO,
            date_of_birth=datetime.date(2018,1,1)
        )

        profile2 = Profile.objects.create(
            owner_user=self.user_owner,
            profile_type=ProfileTypes.DEPENDENTE_CRIANCA,
            full_name="Sem CPF 2",
            cpf=None,
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth=datetime.date(2019,1,1)
        )

        self.assertIsNotNone(profile1.id)
        self.assertIsNotNone(profile2.id)


    def test_profile_linked_user_unique_constraint(self):

        self.profile.linked_user = self.user_linked
        self.profile.save()

        with self.assertRaises(IntegrityError):

            Profile.objects.create(
                owner_user=self.user_owner,
                linked_user=self.user_linked,
                profile_type=ProfileTypes.DEPENDENTE_IDOSO,
                full_name="Vovô",
                gender_biologic=GenderBiologic.MASCULINO,
                date_of_birth=datetime.date(1950,1,1)
            )