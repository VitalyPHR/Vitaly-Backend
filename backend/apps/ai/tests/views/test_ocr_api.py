from hashlib import sha256
from io import BytesIO
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken

from apps.ai.tests.base import BaseAiTestCase
from apps.records.models import DocumentTypes


class DocumentOcrTests(BaseAiTestCase):
    def setUp(self):
        super().setUp()
        self.document.document_type = DocumentTypes.RECEITA_MEDICA
        self.document.save(update_fields=['document_type'])
        self.client = APIClient()
        self.authenticate(self.user)
        self.url = reverse('document-ocr', args=[self.document.pk])

    def authenticate(self, user):
        fingerprint = 'synthetic-ocr-fingerprint'
        token = AccessToken.for_user(user)
        token['fingerprint_hash'] = sha256(fingerprint.encode()).hexdigest()
        self.client.cookies['vitaly_access'] = str(token)
        self.client.cookies['vitaly_fingerprint'] = fingerprint

    @patch('django.db.models.fields.files.FieldFile.open')
    @patch('apps.ai.views.ocr_view.extract_document')
    def test_extract_review_and_reload_without_changing_document_fields(self, extract, open_file):
        self.assertIsNone(self.client.get(self.url).data['result'])
        open_file.return_value = BytesIO(b'synthetic-file-bytes')
        extract.return_value = 'Medicamento: Fictício A\nPosologia: Teste\n24/11/2026'
        response = self.client.post(self.url)
        self.assertEqual(response.status_code, 201)
        result = response.data['result']
        self.assertEqual(result['fields']['medication'], 'Fictício A')
        self.assertEqual(result['fields']['document_date'], '2026-11-24')
        self.assertEqual(self.client.post(self.url).status_code, 200)
        extract.assert_called_once_with(b'synthetic-file-bytes')

        response = self.client.patch(self.url, {'result_id': str(uuid4()), 'action': 'reject'})
        self.assertEqual(response.status_code, 409)
        response = self.client.patch(self.url, {
            'result_id': str(result['id']), 'action': 'approve', 'medication': 'Revisado',
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['result']['status'], 'APROVADO')
        self.assertEqual(self.client.get(self.url).data['result']['fields']['medication'], 'Revisado')
        self.document.refresh_from_db()
        self.assertIsNone(self.document.document_date)

    def test_unrelated_account_cannot_read_process_or_review(self):
        outsider = get_user_model().objects.create_user(email='outside@example.invalid')
        self.authenticate(outsider)
        for method in (self.client.get, self.client.post, self.client.patch):
            self.assertEqual(method(self.url).status_code, 403)
