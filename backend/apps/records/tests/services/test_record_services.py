import io
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from apps.records.tests.base import BaseRecordsTestCase
from apps.records.models import DocumentTypes, CaregiverLink, StatusCaregiver
from apps.records.services.medical_document_service import upload_medical_document
from apps.records.services.caregiver_service import invite_caregiver


class RecordServicesTestCase(BaseRecordsTestCase):

    def test_invite_caregiver_creates_pending_link(self):
        """Testa a criação de um convite para cuidador via serviço."""
        link = invite_caregiver(
            dependent_profile=self.profile,
            caregiver_user=self.user_caregiver
        )

        self.assertEqual(link.status, StatusCaregiver.PENDENTE)
        self.assertEqual(link.caregiver_user, self.user_caregiver)

    @override_settings(STORAGES={
        'default': {'BACKEND': 'django.core.files.storage.InMemoryStorage'},
        'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
    })
    def test_upload_medical_documents_with_same_content(self):
        file_content = b"Conteudo do exame de sangue em PDF ficticio"
        uploaded_file1 = SimpleUploadedFile("exame1.pdf", file_content, content_type="application/pdf")
        uploaded_file2 = SimpleUploadedFile("exame2.pdf", file_content, content_type="application/pdf")

        # Primeiro upload deve ter sucesso
        doc1 = upload_medical_document(
            profile=self.profile,
            uploaded_by_user=self.user_owner,
            document_type=DocumentTypes.EXAME_LABORATORIAL,
            title="Exame 1",
            raw_file=uploaded_file1
        )
        self.assertIsNotNone(doc1.id)

        doc2 = upload_medical_document(
            profile=self.profile,
            uploaded_by_user=self.user_owner,
            document_type=DocumentTypes.EXAME_LABORATORIAL,
            title="Exame 2",
            raw_file=uploaded_file2,
        )
        self.assertNotEqual(doc1.id, doc2.id)
        self.assertEqual(doc1.content_hash, doc2.content_hash)
