import csv
import json
import tempfile
from pathlib import Path

from django.core.management import call_command
from django.test import TestCase
from django.db.models import Q

from apps.treatments.models import (
    MedicationsCatalog,
    MedicationInteraction,
    InteractionSeverity,
    ProductType,
    PrescriptionType,
)


def _create_translation(path: Path):
    """Cria um dicionário mínimo de tradução para o teste."""
    data = {
        "_meta": {"version": "test"},
        "mappings": {
            "Ibuprofen": "Ibuprofeno",
            "Warfarin": "Varfarina",
            "Paracetamol": "Paracetamol",
            "Amoxicillin": "Amoxicilina",
        }
    }
    path.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')


def _create_csv(path: Path, rows: list[dict]):
    """Cria um CSV com a estrutura do DDInter."""
    with open(path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(
            f,
            fieldnames=['DDInterID_A', 'Drug_A', 'DDInterID_B', 'Drug_B', 'Level'],
        )
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


class ImportDdinterInteractionsTest(TestCase):
    def setUp(self):
        MedicationInteraction.objects.all().delete()
        MedicationsCatalog.objects.all().delete()

        # Cria medicamentos
        self.ibu = MedicationsCatalog.objects.create(
            commercial_name="Advil",
            active_principle="Ibuprofeno",
            anvisa_registration="1000000000001",
            product_type=ProductType.SIMILAR,
        )
        self.var = MedicationsCatalog.objects.create(
            commercial_name="Marevan",
            active_principle="Varfarina",
            anvisa_registration="1000000000002",
            product_type=ProductType.SIMILAR,
        )
        self.par = MedicationsCatalog.objects.create(
            commercial_name="Tylenol",
            active_principle="Paracetamol",
            anvisa_registration="1000000000003",
            product_type=ProductType.SIMILAR,
        )
        self.amox = MedicationsCatalog.objects.create(
            commercial_name="Amoxil",
            active_principle="Amoxicilina",
            anvisa_registration="1000000000004",
            product_type=ProductType.SIMILAR,
        )

        # Diretório temporário
        self.tmpdir = Path(tempfile.mkdtemp())

        # Tradução
        self.translation_path = self.tmpdir / 'ddi_to_pt.json'
        _create_translation(self.translation_path)

        # CSVs
        self.ddinter_dir = self.tmpdir / 'ddinter'
        self.ddinter_dir.mkdir()

        _create_csv(self.ddinter_dir / 'DDInter_A.csv', [
            {'DDInterID_A': 'DDInter1', 'Drug_A': 'Ibuprofen',
             'DDInterID_B': 'DDInter2', 'Drug_B': 'Warfarin', 'Level': 'Major'},
            {'DDInterID_A': 'DDInter1', 'Drug_A': 'Ibuprofen',
             'DDInterID_B': 'DDInter3', 'Drug_B': 'Paracetamol', 'Level': 'Minor'},
            # Duplicata (invertida)
            {'DDInterID_A': 'DDInter2', 'Drug_A': 'Warfarin',
             'DDInterID_B': 'DDInter1', 'Drug_B': 'Ibuprofen', 'Level': 'Major'},
        ])

        _create_csv(self.ddinter_dir / 'DDInter_B.csv', [
            {'DDInterID_A': 'DDInter1', 'Drug_A': 'Ibuprofen',
             'DDInterID_B': 'DDInter4', 'Drug_B': 'Amoxicillin', 'Level': 'Moderate'},
            # Sem tradução
            {'DDInterID_A': 'DDInter1', 'Drug_A': 'Aspirin',
             'DDInterID_B': 'DDInter2', 'Drug_B': 'Warfarin', 'Level': 'Moderate'},
            # Sem match no catálogo (princípio traduzido mas não existe no banco)
            {'DDInterID_A': 'DDInter1', 'Drug_A': 'Ibuprofen',
             'DDInterID_B': 'DDInter99', 'Drug_B': 'UnknownDrug', 'Level': 'Moderate'},
        ])

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _run(self, extra_args=None):
        args = [
            '--dir', str(self.ddinter_dir),
            '--translation', str(self.translation_path),
        ]
        if extra_args:
            args += extra_args
        call_command('import_ddinter_interactions', *args)

    def test_basic_import(self):
        """Importa todos os CSVs e cria as interações corretamente."""
        self._run()
        # Ibuprofeno ↔ Varfarina (duplicado virado, apenas 1)
        # Ibuprofeno ↔ Paracetamol
        # Ibuprofeno ↔ Amoxicilina
        # Total: 3
        self.assertEqual(MedicationInteraction.objects.count(), 3)

    def test_severity_mapping(self):
        """Verifica o mapeamento de severidade."""
        self._run()

        # Ibuprofeno ↔ Varfarina: Major → GRAVE
        inter_grave = MedicationInteraction.objects.filter(
            Q(medication_a__active_principle='Ibuprofeno',
            medication_b__active_principle='Varfarina') |
            Q(medication_a__active_principle='Varfarina',
            medication_b__active_principle='Ibuprofeno')
        ).first()
        self.assertIsNotNone(inter_grave, "Interação Ibuprofeno↔Varfarina não encontrada")
        self.assertEqual(inter_grave.severity, InteractionSeverity.GRAVE)

        # Ibuprofeno ↔ Paracetamol: Minor → LEVE
        inter_leve = MedicationInteraction.objects.filter(
            Q(medication_a__active_principle='Ibuprofeno',
            medication_b__active_principle='Paracetamol') |
            Q(medication_a__active_principle='Paracetamol',
            medication_b__active_principle='Ibuprofeno')
        ).first()
        self.assertIsNotNone(inter_leve, "Interação Ibuprofeno↔Paracetamol não encontrada")
        self.assertEqual(inter_leve.severity, InteractionSeverity.LEVE)

    def test_idempotent(self):
        """Rodar duas vezes não duplica."""
        self._run()
        count1 = MedicationInteraction.objects.count()
        self._run()
        count2 = MedicationInteraction.objects.count()
        self.assertEqual(count1, count2)

    def test_dry_run(self):
        """--dry-run não persiste."""
        self._run(['--dry-run'])
        self.assertEqual(MedicationInteraction.objects.count(), 0)

    def test_pair_ordering(self):
        """A↔B e B↔A nunca são inseridos como duplicatas."""
        self._run()
        pares = set()
        for inter in MedicationInteraction.objects.all():
            key = tuple(sorted([str(inter.medication_a_id), str(inter.medication_b_id)]))
            self.assertNotIn(key, pares, f"Par duplicado: {key}")
            pares.add(key)

    def test_missing_dir_raises(self):
        from django.core.management.base import CommandError
        with self.assertRaises(CommandError):
            call_command('import_ddinter_interactions', dir='/tmp/nao-existe')