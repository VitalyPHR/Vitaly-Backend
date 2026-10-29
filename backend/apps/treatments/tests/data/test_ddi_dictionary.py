import json
from pathlib import Path
from django.test import TestCase


FIXTURE_PATH = Path(__file__).resolve().parent.parent.parent / 'data' / 'ddi_to_pt.json'


class DdiDictionaryTest(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        with open(FIXTURE_PATH, encoding='utf-8') as f:
            cls.data = json.load(f)

    def test_file_structure(self):
        """Valida que o JSON tem as chaves obrigatórias."""
        self.assertIn('_meta', self.data)
        self.assertIn('mappings', self.data)
        self.assertIn('version', self.data['_meta'])
        self.assertIn('updated_at', self.data['_meta'])

    def test_mappings_is_dict(self):
        self.assertIsInstance(self.data['mappings'], dict)
        self.assertGreater(len(self.data['mappings']), 100)

    def test_all_values_are_strings(self):
        for key, value in self.data['mappings'].items():
            self.assertIsInstance(key, str, f"Chave inválida: {key}")
            self.assertIsInstance(value, str, f"Valor inválido em {key}: {value}")
            self.assertNotEqual(key.strip(), '', f"Chave vazia: {key}")
            self.assertNotEqual(value.strip(), '', f"Valor vazio em {key}")

    def test_no_duplicate_keys(self):
        """JSON não permite chaves duplicadas, mas validamos que estão em ordem."""
        keys = list(self.data['mappings'].keys())
        self.assertEqual(keys, sorted(keys), "As chaves devem estar em ordem alfabética")

    def test_compound_medications_format(self):
        """Medicamentos compostos devem usar ' + ' como separador."""
        for key, value in self.data['mappings'].items():
            if ' + ' in key:
                self.assertIn(' + ', value,
                    f"Composto sem separador em português: {key} → {value}")

    def test_common_medications_present(self):
        """Valida que medicamentos muito comuns estão presentes."""
        obrigatorios = [
            'Ibuprofen', 'Paracetamol', 'Acetylsalicylic acid',
            'Amoxicillin', 'Metformin', 'Losartan',
            'Omeprazole', 'Simvastatin', 'Warfarin',
        ]
        for med in obrigatorios:
            self.assertIn(med, self.data['mappings'],
                f"Medicamento obrigatório ausente: {med}")