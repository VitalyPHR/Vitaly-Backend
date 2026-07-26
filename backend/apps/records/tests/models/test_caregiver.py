from django.db import IntegrityError

from apps.records.models import (
    CaregiverLink,
    CaregiverPermissionLevel,
    StatusCaregiver,
)

from ..base import BaseRecordsTestCase


class CaregiverModelTest(BaseRecordsTestCase):

    def test_caregiver_creation(self):

        link = CaregiverLink.objects.create(
            caregiver_user=self.user_caregiver,
            dependent_profile=self.profile,
            permission_level=CaregiverPermissionLevel.VISUALIZACAO
        )

        self.assertEqual(
            link.status,
            StatusCaregiver.PENDENTE
        )


    def test_unique_relationship(self):

        CaregiverLink.objects.create(
            caregiver_user=self.user_caregiver,
            dependent_profile=self.profile
        )

        with self.assertRaises(IntegrityError):

            CaregiverLink.objects.create(
                caregiver_user=self.user_caregiver,
                dependent_profile=self.profile
            )