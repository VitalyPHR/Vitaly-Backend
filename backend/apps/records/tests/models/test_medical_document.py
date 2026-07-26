from django.db import IntegrityError

from apps.records.models import (
    MedicalDocument,
    DocumentTypes,
    ProcessedStatus,
)

from ..base import BaseRecordsTestCase


class MedicalDocumentModelTest(BaseRecordsTestCase):

    def test_document_creation(self):

        ...

    def test_hash_uniqueness(self):

        ...