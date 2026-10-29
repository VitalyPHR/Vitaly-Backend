import tempfile
from pathlib import Path

import openpyxl
from django.core.management import call_command
from django.test import TestCase

from apps.treatments.models import (
    MedicationsCatalog,
    ProductType,
    PrescriptionType,
)


def _create_fixture_xlsx(path: Path):
    """
    Cria um xlsx mínimo com a mesma estrutura do PMC da ANVISA:
    - 41 linhas de "documentação" (serão puladas)
    - Linha 42: cabeçalho real com as colunas
    - Linha 43+: dados de teste
    """
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'PMC'

    # 41 linhas de documentação (conteúdo qualquer)
    for i in range(41):
        ws.cell(row=i + 1, column=1, value=f"Linha institucional {i + 1}")

    # Linha 42: cabeçalho
    headers = [
        'SUBSTÂNCIA', 'LABORATÓRIO', 'REGISTRO', 'PRODUTO',
        'APRESENTAÇÃO', 'CLASSE TERAPÊUTICA', 'TIPO DE PRODUTO (STATUS DO PRODUTO)', 'TARJA',
    ]
    for col_idx, header in enumerate(headers, start=1):
        ws.cell(row=42, column=col_idx, value=header)

    # Linha 43+: dados de teste
    rows = [
        # Ibuprofeno (sem tarja)
        ['Ibuprofeno', 'Laboratório A', '1234567890001',
         'Ibuprofeno 600mg', 'Comprimido 600mg',
         'Anti-inflamatório', 'Similar', '- (*)'],

        # Paracetamol (sem tarja)
        ['Paracetamol', 'Laboratório B', '1234567890002',
         'Paracetamol 750mg', 'Comprimido 750mg',
         'Analgésico', 'Genérico', '- (*)'],

        # Amoxicilina (tarja vermelha)
        ['Amoxicilina', 'Laboratório C', '1234567890003',
         'Amoxicilina 500mg', 'Cápsula 500mg',
         'Antibiótico', 'Genérico', 'Vermelha'],

        # Registro duplicado (deve ser ignorado dentro do arquivo)
        ['Ibuprofeno', 'Laboratório A', '1234567890001',
         'Ibuprofeno 600mg (dup)', 'Comprimido',
         'Anti-inflamatório', 'Similar', '- (*)'],

        # Sem registro (deve ser ignorado)
        ['Dipirona', 'Laboratório D', None,
         'Dipirona 500mg', 'Comprimido', 'Analgésico', 'Similar', '- (*)'],

        # Sem nome (deve ser ignorado)
        ['Cetoprofeno', 'Laboratório E', '1234567890005',
         None, 'Cápsula', 'Anti-inflamatório', 'Similar', '- (*)'],

        # Medicamento controlado (tarja preta)
        ['Clonazepam', 'Laboratório F', '1234567890006',
         'Rivotril 2mg', 'Comprimido 2mg',
         'Ansiolítico', 'Referência', 'Preta'],
        
        ['Iodo-131', 'Laboratório R', '1234567890007',
        'Iodo-131', 'Solução', 'Radiofármaco', 'Radiofármaco', 'Vermelha'],
        
        # Sem tarja
        ['Ibuprofeno', 'Lab A', '1234567890001',
        'Ibuprofeno 600mg', 'Comprimido',
        'Anti-inflamatório', 'Similar', '- (*)'],

        # Tarja vermelha
        ['Amoxicilina', 'Lab C', '1234567890003',
        'Amoxicilina 500mg', 'Cápsula',
        'Antibiótico', 'Genérico', 'Tarja Vermelha'],

        # Tarja vermelha sob restrição
        ['Dexclorfeniramina', 'Lab D', '1234567890010',
        'Dexclorfeniramina 2mg', 'Comprimido',
        'Antialérgico', 'Similar', 'Tarja Vermelha sob restrição'],

        # Tarja preta
        ['Clonazepam', 'Lab F', '1234567890006',
        'Rivotril 2mg', 'Comprimido',
        'Ansiolítico', 'Referência', 'Tarja Preta'],

        # Sem tarja (variação)
        ['Paracetamol', 'Lab B', '1234567890002',
        'Paracetamol 750mg', 'Comprimido',
        'Analgésico', 'Genérico', 'Tarja Sem Tarja'],
    ]
    for row_idx, row in enumerate(rows, start=43):
        for col_idx, value in enumerate(row, start=1):
            ws.cell(row=row_idx, column=col_idx, value=value)

    wb.save(path)


class ImportAnvisaCatalogCommandTest(TestCase):
    def setUp(self):
        MedicationsCatalog.objects.all().delete()
        self.tmpdir = Path(tempfile.mkdtemp())
        self.xlsx_path = self.tmpdir / 'pmc_test.xlsx'
        _create_fixture_xlsx(self.xlsx_path)

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_import_basic(self):
        """Importa o arquivo e valida os registros criados."""
        call_command('import_anvisa_catalog', file=str(self.xlsx_path))

        # Foram 5 registros válidos (ignorando dup, sem registro, sem nome)
        self.assertEqual(MedicationsCatalog.objects.count(), 6)

        # Ibuprofeno
        ibu = MedicationsCatalog.objects.get(anvisa_registration='1234567890001')
        self.assertEqual(ibu.commercial_name, 'Ibuprofeno 600mg')
        self.assertEqual(ibu.active_principle, 'Ibuprofeno')
        self.assertEqual(ibu.product_type, ProductType.SIMILAR)
        self.assertEqual(ibu.prescription_type, PrescriptionType.SEM_TARJA)
        self.assertEqual(ibu.manufacturer, 'Laboratório A')

        # Amoxicilina (tarja vermelha)
        amox = MedicationsCatalog.objects.get(anvisa_registration='1234567890003')
        self.assertEqual(amox.prescription_type, PrescriptionType.VERMELHA)
        
        radio = MedicationsCatalog.objects.get(anvisa_registration='1234567890007')
        self.assertEqual(radio.product_type, ProductType.RADIOFARMACO)

        # Clonazepam (tarja preta)
        clon = MedicationsCatalog.objects.get(anvisa_registration='1234567890006')
        self.assertEqual(clon.prescription_type, PrescriptionType.PRETA)
        self.assertEqual(clon.product_type, ProductType.OUTRO)  # "Referência" não está no enum → OUTRO
    
    
    def test_prescription_type_mapping(self):
        """Valida o mapeamento dos 5 tipos reais de tarja da ANVISA."""
        call_command('import_anvisa_catalog', file=str(self.xlsx_path))

        # Sem tarja
        ibu = MedicationsCatalog.objects.get(anvisa_registration='1234567890001')
        self.assertEqual(ibu.prescription_type, PrescriptionType.SEM_TARJA)

        # Tarja vermelha
        amox = MedicationsCatalog.objects.get(anvisa_registration='1234567890003')
        self.assertEqual(amox.prescription_type, PrescriptionType.VERMELHA)

        # Tarja vermelha sob restrição
        dex = MedicationsCatalog.objects.get(anvisa_registration='1234567890010')
        self.assertEqual(dex.prescription_type, PrescriptionType.VERMELHA_SOB_RESTRICAO)

        # Tarja preta
        clon = MedicationsCatalog.objects.get(anvisa_registration='1234567890006')
        self.assertEqual(clon.prescription_type, PrescriptionType.PRETA)

        # Sem tarja (variação textual)
        par = MedicationsCatalog.objects.get(anvisa_registration='1234567890002')
        self.assertEqual(par.prescription_type, PrescriptionType.SEM_TARJA)
    

    def test_import_is_idempotent(self):
        """Rodar duas vezes não duplica registros."""
        call_command('import_anvisa_catalog', file=str(self.xlsx_path))
        count1 = MedicationsCatalog.objects.count()

        call_command('import_anvisa_catalog', file=str(self.xlsx_path))
        count2 = MedicationsCatalog.objects.count()

        self.assertEqual(count1, count2)

    def test_dry_run_does_not_persist(self):
        """--dry-run não salva nada."""
        call_command('import_anvisa_catalog', file=str(self.xlsx_path), dry_run=True)
        self.assertEqual(MedicationsCatalog.objects.count(), 0)

    def test_missing_file_raises(self):
        """Arquivo inexistente deve dar CommandError."""
        from django.core.management.base import CommandError
        with self.assertRaises(CommandError):
            call_command('import_anvisa_catalog', file='/tmp/nonexistent.xlsx')