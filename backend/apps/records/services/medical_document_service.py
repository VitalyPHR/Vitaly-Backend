from django.db import transaction, IntegrityError
from django.core.exceptions import ValidationError
from common.utils.files import process_and_compress_file
from apps.records.models import (
    MedicalDocument,
)
from apps.users.models import Profile


@transaction.atomic
def upload_medical_document(
    profile: Profile,
    uploaded_by_user,
    document_type: str,
    title: str,
    raw_file,
    document_date=None,
    issuing_doctor_name: str = None,
    issuing_institution: str = None,
) -> MedicalDocument:
    """
    Processa o arquivo recebido (compressão e hash SHA-256) 
    e salva o documento médico integrado ao MinIO/S3.   
    """
    if not raw_file:
        raise ValidationError("Nenhum arquivo foi fornecido.")

    # 1. Processa a compressão e calcula o SHA-256 em memória
    compressed_file, content_hash = process_and_compress_file(raw_file)

    # 3. Criação no banco e upload físico no Storage
    try:
        document = MedicalDocument.objects.create(
            profile=profile,
            uploaded_by_user=uploaded_by_user,
            document_type=document_type,
            title=title,
            file=compressed_file,
            content_hash=content_hash,
            document_date=document_date,
            issuing_doctor_name=issuing_doctor_name,
            issuing_institution=issuing_institution,
        )
        return document
    except IntegrityError:
        # Fallback de segurança contra Race Conditions (concorrência)
        raise ValidationError("Um documento com o mesmo conteúdo já foi enviado. Por favor, verifique se você não está enviando duplicatas.")