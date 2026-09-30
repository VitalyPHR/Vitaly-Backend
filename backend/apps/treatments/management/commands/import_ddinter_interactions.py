# backend/apps/treatments/management/commands/import_ddinter_interactions.py

import glob
import json
import re
from pathlib import Path

import pandas as pd
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.treatments.models import (
    MedicationsCatalog,
    MedicationInteraction,
    InteractionSeverity,
)


# ─────────────────────────────────────────────────────────────
# Caminhos padrão
# ─────────────────────────────────────────────────────────────
DEFAULT_DDINTER_DIR = '/app/data/raw/ddinter'
DEFAULT_TRANSLATION = '/app/apps/treatments/data/ddi_to_pt.json'


# ─────────────────────────────────────────────────────────────
# Mapeamento de severidade
# ─────────────────────────────────────────────────────────────
SEVERITY_MAP = {
    'major': InteractionSeverity.GRAVE,
    'moderate': InteractionSeverity.MODERADA,
    'minor': InteractionSeverity.LEVE,
}


# ─────────────────────────────────────────────────────────────
# Detecção flexível de colunas (DDInter varia entre versões)
# ─────────────────────────────────────────────────────────────
def _detect_columns(df: pd.DataFrame) -> dict:
    """
    Retorna um mapeamento {campo_lógico: nome_real_da_coluna}.
    Tolera variações de nome e maiúsculas/minúsculas.
    """
    cols_lower = {c.lower().strip(): c for c in df.columns}

    def find(*candidates):
        for c in candidates:
            if c in cols_lower:
                return cols_lower[c]
        return None

    detected = {
        'drug_a': find('drug_a', 'druga', 'drug a'),
        'drug_b': find('drug_b', 'drugb', 'drug b'),
        'level':  find('level', 'severity'),
        'description': find('description', 'desc'),
    }

    missing = [k for k in ('drug_a', 'drug_b', 'level') if detected[k] is None]
    if missing:
        raise CommandError(
            f"Colunas obrigatórias não encontradas: {missing}. "
            f"Colunas disponíveis: {list(df.columns)}"
        )
    return detected


def _normalize_key(text) -> str:
    """Normaliza um texto para comparação case-insensitive."""
    if text is None:
        return ''
    return str(text).strip().lower()


# ─────────────────────────────────────────────────────────────
# Comando
# ─────────────────────────────────────────────────────────────
class Command(BaseCommand):
    help = (
        "Importa as interações medicamentosas do dataset DDInter 2.0 para "
        "o modelo MedicationInteraction. Idempotente."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--dir',
            type=str,
            default=DEFAULT_DDINTER_DIR,
            help=f"Diretório com os CSVs do DDInter (padrão: {DEFAULT_DDINTER_DIR})",
        )
        parser.add_argument(
            '--translation',
            type=str,
            default=DEFAULT_TRANSLATION,
            help=f"Caminho do dicionário EN→PT (padrão: {DEFAULT_TRANSLATION})",
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Executa sem persistir nada.',
        )

    def handle(self, *args, **options):
        ddinter_dir = Path(options['dir'])
        translation_path = Path(options['translation'])
        dry_run = options['dry_run']

        # ─── 1. Validações ─────────────────────────────────
        if not ddinter_dir.exists():
            raise CommandError(f"Diretório não encontrado: {ddinter_dir}")
        if not translation_path.exists():
            raise CommandError(f"Tradução não encontrada: {translation_path}")

        # ─── 2. Carrega tradução ───────────────────────────
        with open(translation_path, encoding='utf-8') as f:
            translation = json.load(f)['mappings']
        self.stdout.write(f"✅ {len(translation)} termos carregados do dicionário.")

        # ─── 3. Carrega medicamentos canônicos por princípio ───
        # Para cada princípio ativo, escolhe UMA medicação representante.
        # Critério: menor commercial_name (mais curto, geralmente genérico).
        self.stdout.write("📚 Indexando catálogo por princípio ativo...")
        canonical: dict[str, MedicationsCatalog] = {}
        for med in MedicationsCatalog.objects.exclude(
            active_principle__isnull=True
        ).exclude(active_principle='').only('id', 'active_principle', 'commercial_name'):
            key = _normalize_key(med.active_principle)
            if key not in canonical:
                canonical[key] = med
            else:
                # Prefere o nome comercial mais curto
                if len(med.commercial_name) < len(canonical[key].commercial_name):
                    canonical[key] = med

        self.stdout.write(f"✅ {len(canonical)} princípios ativos indexados.")

        # ─── 4. Itera sobre os CSVs ────────────────────────
        csv_files = sorted(glob.glob(str(ddinter_dir / '*.csv')))
        if not csv_files:
            raise CommandError(f"Nenhum CSV encontrado em {ddinter_dir}")

        self.stdout.write(f"📂 {len(csv_files)} arquivo(s) CSV encontrado(s).")

        # Contadores
        total_linhas = 0
        sem_traducao = 0
        sem_match_catalogo = 0
        duplicados_arquivo = 0
        preparados = 0

        objs: list[MedicationInteraction] = []
        pares_vistos: set[tuple[str, str]] = set()

        for csv_path in csv_files:
            self.stdout.write(f"  → {Path(csv_path).name}")
            try:
                df = pd.read_csv(csv_path)
            except Exception as exc:
                self.stdout.write(self.style.WARNING(f"    ⚠️  Falha ao ler: {exc}"))
                continue

            columns = _detect_columns(df)

            for _, row in df.iterrows():
                total_linhas += 1

                drug_a_en = row[columns['drug_a']]
                drug_b_en = row[columns['drug_b']]
                level_raw = row[columns['level']]

                if pd.isna(drug_a_en) or pd.isna(drug_b_en):
                    continue

                # Tradução EN → PT
                pa_pt = translation.get(str(drug_a_en).strip())
                pb_pt = translation.get(str(drug_b_en).strip())
                if not pa_pt or not pb_pt:
                    sem_traducao += 1
                    continue

                # Busca canônica
                med_a = canonical.get(_normalize_key(pa_pt))
                med_b = canonical.get(_normalize_key(pb_pt))
                if not med_a or not med_b:
                    sem_match_catalogo += 1
                    continue

                # Ordena por UUID para evitar A↔B == B↔A
                if str(med_a.id) > str(med_b.id):
                    med_a, med_b = med_b, med_a

                pair_key = (str(med_a.id), str(med_b.id))
                if pair_key in pares_vistos:
                    duplicados_arquivo += 1
                    continue
                pares_vistos.add(pair_key)

                # Severidade
                severity = SEVERITY_MAP.get(
                    str(level_raw).strip().lower(),
                    InteractionSeverity.MODERADA,
                )

                # Descrição (opcional)
                description = None
                if columns.get('description'):
                    desc_raw = row[columns['description']]
                    if not pd.isna(desc_raw):
                        description = str(desc_raw).strip()[:2000]

                objs.append(MedicationInteraction(
                    medication_a=med_a,
                    medication_b=med_b,
                    severity=severity,
                    description=description,
                ))
                preparados += 1

        # ─── 5. Resumo ─────────────────────────────────────
        self.stdout.write("\n📊 Resumo do processamento:")
        self.stdout.write(f"   • Linhas totais lidas:       {total_linhas}")
        self.stdout.write(f"   • Ignoradas (sem tradução):  {sem_traducao}")
        self.stdout.write(f"   • Ignoradas (sem catálogo):  {sem_match_catalogo}")
        self.stdout.write(f"   • Duplicados no dataset:     {duplicados_arquivo}")
        self.stdout.write(f"   • Preparados para inserir:   {preparados}")

        if dry_run:
            self.stdout.write(self.style.WARNING("\n🔍 DRY RUN — nada foi persistido."))
            return

        # ─── 6. Persistência ───────────────────────────────
        self.stdout.write("\n💾 Inserindo em lotes de 1000...")

        with transaction.atomic():
            total_antes = MedicationInteraction.objects.count()
            MedicationInteraction.objects.bulk_create(
                objs,
                batch_size=1000,
                ignore_conflicts=True,
            )
            total_depois = MedicationInteraction.objects.count()
            criados = total_depois - total_antes
            ignorados = preparados - criados

        self.stdout.write(self.style.SUCCESS(
            f"\n✅ Importação concluída:\n"
            f"   • Total no banco:       {total_depois}\n"
            f"   • Criados agora:        {criados}\n"
            f"   • Já existiam:          {ignorados}\n"
        ))