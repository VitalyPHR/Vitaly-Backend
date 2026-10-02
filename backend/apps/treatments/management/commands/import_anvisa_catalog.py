# backend/apps/treatments/management/commands/import_anvisa_catalog.py

import re
from pathlib import Path

import pandas as pd
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.treatments.models import (
    MedicationsCatalog,
)


COLUMN_MAP = {
    "SUBSTÂNCIA": "active_principle",
    "LABORATÓRIO": "manufacturer",
    "REGISTRO": "anvisa_registration",
    "PRODUTO": "commercial_name",
    "APRESENTAÇÃO": "presentation",
    "CLASSE TERAPÊUTICA": "therapeutic_class",
    "TIPO DE PRODUTO (STATUS DO PRODUTO)": "product_type",
    "TARJA": "prescription_type",
}


# ─────────────────────────────────────────────────────────────
# Normalização de valores
# ─────────────────────────────────────────────────────────────

def _normalize_text(value) -> str | None:
    """Remove espaços extras, tabs e normaliza Unicode."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None

    text = str(value).strip()

    if not text:
        return None

    # Colapsa múltiplos espaços em um só
    text = re.sub(r"\s+", " ", text)

    return text


def _normalize_registration(value) -> str | None:
    """Remove pontos, traços e espaços do registro ANVISA."""
    text = _normalize_text(value)

    if not text:
        return None

    # Remove tudo que não for dígito
    digits = re.sub(r"\D", "", text)

    return digits or None


def _map_product_type(value) -> str:
    """Mapeia o valor bruto da ANVISA para o enum ProductType."""

    text = (_normalize_text(value) or "").upper()

    rules = [
        ("TERAPIA AVANÇADA", "TERAPIA_AVANCADA"),
        ("RADIOFÁRMAC", "RADIOFARMACO"),
        ("RADIOFARMAC", "RADIOFARMACO"),
        ("BIOLÓGIC", "BIOLOGICO"),
        ("BIOLOGIC", "BIOLOGICO"),
        ("FITOTERÁP", "FITOTERÁPICO"),
        ("FITOTERAP", "FITOTERÁPICO"),
        ("SIMILAR", "SIMILAR"),
        ("GENÉRIC", "GENÉRICO"),
        ("GENERIC", "GENÉRICO"),
        ("ESPECÍFIC", "ESPECÍFICO"),
        ("ESPECIFIC", "ESPECÍFICO"),
        ("NOVO", "NOVO"),
    ]

    for keyword, enum_value in rules:
        if keyword in text:
            return enum_value

    return "OUTRO"


def _map_prescription_type(value) -> str:
    """Mapeia o valor bruto da tarja para o enum PrescriptionType."""

    text = (_normalize_text(value) or "").upper()

    # Sem tarja / venda livre
    if not text or text.startswith("-") or "SEM TARJA" in text:
        return "SEM_TARJA"

    # Tarja vermelha sob restrição
    if "VERMELHA" in text and "RESTRI" in text:
        return "VERMELHA_SOB_RESTRICAO"

    # Tarja vermelha comum
    if "VERMELHA" in text:
        return "VERMELHA"

    if "PRETA" in text:
        return "PRETA"

    if "AMARELA" in text:
        return "AMARELA"

    return "OUTRA"


class Command(BaseCommand):
    help = (
        "Importa o catálogo de medicamentos da ANVISA (planilha PMC) "
        "para o modelo MedicationsCatalog. "
        "Idempotente: pode ser rodado várias vezes."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--file",
            type=str,
            required=True,
            help="Caminho do arquivo .xlsx do PMC da ANVISA.",
        )

        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Executa sem persistir nada.",
        )

    def handle(self, *args, **options):
        file_path = Path(options["file"])
        dry_run = options["dry_run"]

        if not file_path.exists():
            raise CommandError(
                f"Arquivo não encontrado: {file_path}"
            )

        self.stdout.write(
            f"📂 Lendo arquivo: {file_path}"
        )

        # ─────────────────────────────────────────────────────
        # Leitura da nova estrutura da planilha
        # ─────────────────────────────────────────────────────

        try:
            df = pd.read_excel(
                file_path,
                sheet_name="Lista PMC",
                engine="openpyxl",
                dtype=str,
            )

        except ValueError as exc:
            raise CommandError(
                f"A aba 'Lista PMC' não foi encontrada no arquivo: {exc}"
            )

        except Exception as exc:
            raise CommandError(
                f"Erro ao ler planilha: {exc}"
            )

        # Remove espaços acidentais dos nomes das colunas
        df.columns = [
            str(column).strip()
            for column in df.columns
        ]

        # ─────────────────────────────────────────────────────
        # Verificação das colunas
        # ─────────────────────────────────────────────────────

        missing = [
            column
            for column in COLUMN_MAP
            if column not in df.columns
        ]

        if missing:
            raise CommandError(
                "Colunas não encontradas na planilha:\n"
                f"{missing}\n\n"
                "Colunas disponíveis:\n"
                f"{list(df.columns)}"
            )

        self.stdout.write(
            f"✅ {len(df)} linhas encontradas. Normalizando..."
        )

        # ─────────────────────────────────────────────────────
        # Normalização e deduplicação
        # ─────────────────────────────────────────────────────

        registros_vistos: set[str] = set()
        objs: list[MedicationsCatalog] = []

        ignorados_sem_registro = 0
        ignorados_duplicados = 0
        ignorados_sem_nome = 0

        for _, row in df.iterrows():

            registro = _normalize_registration(
                row["REGISTRO"]
            )

            nome = _normalize_text(
                row["PRODUTO"]
            )

            principio = _normalize_text(
                row["SUBSTÂNCIA"]
            )

            # Sem registro
            if not registro:
                ignorados_sem_registro += 1
                continue

            # Sem nome comercial
            if not nome:
                ignorados_sem_nome += 1
                continue

            # Deduplicação pelo registro ANVISA
            if registro in registros_vistos:
                ignorados_duplicados += 1
                continue

            registros_vistos.add(registro)

            manufacturer = _normalize_text(
                row.get("LABORATÓRIO")
            )

            presentation = _normalize_text(
                row.get("APRESENTAÇÃO")
            )

            therapeutic_class = _normalize_text(
                row.get("CLASSE TERAPÊUTICA")
            )

            objs.append(
                MedicationsCatalog(
                    anvisa_registration=registro,
                    commercial_name=nome[:255],
                    active_principle=(principio or "")[:255],
                    manufacturer=(
                        manufacturer[:255]
                        if manufacturer
                        else None
                    ),
                    presentation=(
                        presentation[:255]
                        if presentation
                        else None
                    ),
                    therapeutic_class=(
                        therapeutic_class[:255]
                        if therapeutic_class
                        else None
                    ),
                    product_type=_map_product_type(
                        row.get(
                            "TIPO DE PRODUTO "
                            "(STATUS DO PRODUTO)"
                        )
                    ),
                    prescription_type=_map_prescription_type(
                        row.get("TARJA")
                    ),
                )
            )

        self.stdout.write(
            f"📊 Preparados: {len(objs)} | "
            f"Sem registro: {ignorados_sem_registro} | "
            f"Sem nome: {ignorados_sem_nome} | "
            f"Duplicados no arquivo: {ignorados_duplicados}"
        )

        # ─────────────────────────────────────────────────────
        # Dry run
        # ─────────────────────────────────────────────────────

        if dry_run:
            self.stdout.write(
                self.style.WARNING(
                    "🔍 DRY RUN — nada foi persistido."
                )
            )
            return

        # ─────────────────────────────────────────────────────
        # Persistência
        # ─────────────────────────────────────────────────────

        self.stdout.write(
            "💾 Inserindo em lotes de 1000..."
        )

        with transaction.atomic():

            total_antes = (
                MedicationsCatalog.objects.count()
            )

            MedicationsCatalog.objects.bulk_create(
                objs,
                batch_size=1000,
                ignore_conflicts=True,
            )

            total_depois = (
                MedicationsCatalog.objects.count()
            )

            criados = total_depois - total_antes
            ignorados = len(objs) - criados

        self.stdout.write(
            self.style.SUCCESS(
                "\n✅ Importação concluída:\n"
                f"   • Total processado: {len(objs)}\n"
                f"   • Total no banco após operação: {total_depois}\n"
                f"   • Criados: {criados}\n"
                f"   • Ignorados (já existiam): {ignorados}\n"
            )
        )