import uuid
from django.db import models
import re 
import unicodedata


def normalize_principle(text: str | None) -> str:
    """Remove acentos, colapsa espaços e lowercase. Chave canônica de comparação."""
    if not text:
        return ''
    # NFD separa letra+acento, depois removemos os combining marks
    decomposed = unicodedata.normalize('NFD', text)
    without_accents = ''.join(
        c for c in decomposed if unicodedata.category(c) != 'Mn'
    )
    # Colapsa espaços e lowercase
    return re.sub(r'\s+', ' ', without_accents).strip().lower()


class ProductType(models.TextChoices):
    NOVO = 'NOVO', 'Novo'
    BIOLOGICO = 'BIOLOGICO', 'Biológico'
    SIMILAR = 'SIMILAR', 'Similar'
    GENÉRICO = 'GENÉRICO', 'Genérico'
    ESPECÍFICO = 'ESPECÍFICO', 'Específico'
    FITOTERÁPICO = 'FITOTERÁPICO', 'Fitoterápico'
    TERAPIA_AVANCADA = 'TERAPIA_AVANCADA', 'Produto de Terapia Avançada'
    RADIOFARMACO = 'RADIOFARMACO', 'Radiofármaco'
    OUTRO = 'OUTRO', 'Outro'
    
class PrescriptionType(models.TextChoices):
    SEM_TARJA = 'SEM_TARJA', 'Sem Tarja'
    VERMELHA = 'VERMELHA', 'Tarja Vermelha'
    VERMELHA_SOB_RESTRICAO = 'VERMELHA_SOB_RESTRICAO', 'Tarja Vermelha sob Restrição'
    PRETA = 'PRETA', 'Tarja Preta'
    AMARELA = 'AMARELA', 'Tarja Amarela'
    OUTRA = 'OUTRA', 'Outra'

class MedicationsCatalog(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    commercial_name = models.CharField(max_length=255)
    active_principle = models.CharField(max_length=255)
    
    active_principle_normalized = models.CharField(
        max_length=255,
        db_index=True,
        editable=False,
        blank=True,
        help_text='Princípio ativo normalizado (sem acento, lowercase) para busca.',
    )

    package_insert_text = models.TextField(null=True, blank=True)

    # REGISTRO ANVISA
    anvisa_registration = models.CharField(
        max_length=20, null=True, blank=True,
        unique=True, db_index=True,
        help_text="Número de registro do produto na ANVISA (coluna REGISTRO)"
    )
    
    # LABORATORIO
    manufacturer = models.CharField(
        max_length=255, null=True, blank=True,
        help_text="Laboratório fabricante (coluna LABORATÓRIO)"
    )
    
    # APRESENTAÇÃO
    presentation = models.CharField(
        max_length=255, null=True, blank=True,
        help_text="Forma farmacêutica e dosagem (coluna APRESENTAÇÃO)"
    )
    
    # CLASSE TERAPÊUTICA
    therapeutic_class = models.CharField(
        max_length=255, null=True, blank=True,
        db_index=True,
        help_text="Classe terapêutica (coluna CLASSE TERAPÊUTICA)"
    )
    
    # TIPO DE PRODUTO
    product_type = models.CharField(
        max_length=50, choices=ProductType.choices,
        default=ProductType.OUTRO,
        db_index=True,
        help_text="Tipo do produto (coluna TIPO DE PRODUTO)"
    )
    
    # TARJA
    prescription_type = models.CharField(
        max_length=50, choices=PrescriptionType.choices,
        default=PrescriptionType.SEM_TARJA,
        db_index=True,
        help_text="Tarja do medicamento (coluna TARJA)"
    )

    def save(self, *args, **kwargs):
        self.active_principle_normalized = normalize_principle(self.active_principle)[:255]
        super().save(*args, **kwargs)

    class Meta:
        db_table = 'medications_catalog'
        verbose_name = 'Medicamento'
        verbose_name_plural = 'Catálogo de Medicamentos'
        indexes = [
            models.Index(fields=['active_principle'], name='idx_medcatalog_active'),
            models.Index(fields=['commercial_name'], name='idx_medcatalog_commercial'),
        ]

    def __str__(self):
        return f"{self.commercial_name} ({self.active_principle})"