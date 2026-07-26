import datetime

from apps.records.models import LabResult

from ..base import BaseRecordsTestCase


class LabResultModelTest(BaseRecordsTestCase):

    def test_creation(self):

        result = LabResult.objects.create(
            profile=self.profile,
            test_name="Glicose",
            result_value=95.5,
            result_unit="mg/dL",
            collected_at=datetime.date.today()
        )

        self.assertEqual(
            float(result.result_value),
            95.5
        )