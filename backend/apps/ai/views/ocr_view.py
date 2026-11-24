from django.db import transaction
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.generics import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.ai.models import AiOcrResult, StatusOcrResults
from apps.ai.services.internal_client import AiUnavailable, OcrInvalidDocument, extract_document
from apps.ai.services.ocr_suggestions import suggest_prescription_fields
from apps.records.models import DocumentTypes, MedicalDocument, ProcessedStatus
from apps.records.permissions import HasProfileAccess
from apps.sharing.models import AuditAction
from common.services import log_audit_action


MAX_BYTES = 8 * 1024 * 1024


class OcrReviewSerializer(serializers.Serializer):
    result_id = serializers.UUIDField()
    action = serializers.ChoiceField(choices=['approve', 'reject'])
    medication = serializers.CharField(max_length=255, allow_blank=True, default='')
    dosage = serializers.CharField(max_length=500, allow_blank=True, default='')
    document_date = serializers.DateField(allow_null=True, default=None)

    def validate(self, data):
        if data['action'] == 'approve' and not any(
            data[field] for field in ('medication', 'dosage', 'document_date')
        ):
            raise serializers.ValidationError('Preencha pelo menos um campo antes de aprovar.')
        return data


def _payload(result):
    if result is None:
        return {'result': None}
    return {'result': {
        'id': result.pk,
        'status': result.status,
        'raw_text': result.raw_text_extracted,
        'fields': result.structured_json,
        'reviewed_at': result.reviewed_at,
    }}


class DocumentOcrView(APIView):
    def _document(self, request, document_id, *, lock=False):
        documents = MedicalDocument.objects.all()
        if lock:
            documents = documents.select_for_update()
        document = get_object_or_404(documents, pk=document_id)
        if not HasProfileAccess().has_object_permission(request, self, document):
            raise PermissionDenied()
        return document

    def _log(self, request, document, action):
        log_audit_action(
            acting_user=request.user,
            profile=document.profile,
            action=action,
            resource_type='MEDICAL_DOCUMENT_OCR',
            resource_id=document.pk,
            request=request,
        )

    def get(self, request, document_id):
        document = self._document(request, document_id)
        self._log(request, document, AuditAction.VISUALIZACAO)
        return Response(_payload(document.ocr_results.order_by('-processed_at', '-pk').first()))

    @transaction.atomic
    def post(self, request, document_id):
        document = self._document(request, document_id, lock=True)
        if document.document_type != DocumentTypes.RECEITA_MEDICA or not document.file:
            raise serializers.ValidationError('Selecione uma receita com arquivo anexado.')
        result = document.ocr_results.order_by('-processed_at', '-pk').first()
        if result and result.status != StatusOcrResults.REJEITADO:
            return Response(_payload(result))
        try:
            with document.file.open('rb') as source:
                content = source.read(MAX_BYTES + 1)
            if not content or len(content) > MAX_BYTES:
                raise OcrInvalidDocument()
            raw_text = extract_document(content)
        except OcrInvalidDocument:
            raise serializers.ValidationError(
                'Envie uma imagem JPG, PNG ou WEBP ou um PDF de até 3 páginas e 8 MB.'
            ) from None
        except (AiUnavailable, OSError):
            return Response(
                {'detail': 'Não foi possível extrair o texto agora. Tente novamente.'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        result = AiOcrResult.objects.create(
            document=document,
            raw_text_extracted=raw_text,
            structured_json=suggest_prescription_fields(raw_text),
        )
        document.processed_status = ProcessedStatus.DONE
        document.is_processed_by_ai = True
        document.save(update_fields=['processed_status', 'is_processed_by_ai'])
        self._log(request, document, AuditAction.CRIACAO)
        return Response(_payload(result), status=status.HTTP_201_CREATED)

    @transaction.atomic
    def patch(self, request, document_id):
        document = self._document(request, document_id, lock=True)
        serializer = OcrReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        result = document.ocr_results.order_by('-processed_at', '-pk').first()
        if result is None:
            raise NotFound()
        if result.pk != data['result_id'] or result.status != StatusOcrResults.PENDENTE_REVISAO_HUMANA:
            return Response({'detail': 'A extração mudou ou já foi revisada.'}, status=status.HTTP_409_CONFLICT)
        if data['action'] == 'approve':
            result.status = StatusOcrResults.APROVADO
            result.structured_json = {
                'medication': data['medication'],
                'dosage': data['dosage'],
                'document_date': data['document_date'].isoformat() if data['document_date'] else None,
            }
        else:
            result.status = StatusOcrResults.REJEITADO
        result.reviewed_by_user = request.user
        result.reviewed_at = timezone.now()
        result.save(update_fields=['status', 'structured_json', 'reviewed_by_user', 'reviewed_at'])
        self._log(request, document, AuditAction.EDICAO)
        return Response(_payload(result))
