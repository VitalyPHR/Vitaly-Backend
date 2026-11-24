from unittest import TestCase
from unittest.mock import patch

from apps.records.services.allergen_terminology import ingredient_classes, TerminologyUnavailable


class TerminologyTest(TestCase):
    @patch("apps.records.services.allergen_terminology._get")
    def test_crosswalk_uses_direct_ingredient_and_excludes_combination_memberships(self, get):
        def row(rx, code):
            return {"minConcept": {"rxcui": rx}, "relaSource": "ATC",
                    "rxclassMinConceptItem": {"classType": "ATC1-4", "classId": code, "className": code}}

        get.side_effect = [
            {"result": {"results": [{"ui": "C0002645"}]}},
            {"result": {"results": [{"ui": "723", "rootSource": "RXNORM"}]}},
            {"properties": {"tty": "IN"}},
            {"rxclassDrugInfoList": {"rxclassDrugInfo": [row("723", "J01CA"), row("2262025", "A02BD")]}},
        ]
        self.assertEqual(ingredient_classes("amoxicillin", "test-key"), ("C0002645", "723", {"J01CA": "J01CA"}))
        self.assertEqual(get.call_args_list[1].kwargs["string"], "C0002645")

    @patch("apps.records.services.allergen_terminology._get")
    def test_ambiguous_exact_matches_do_not_produce_alert_links(self, get):
        get.return_value = {"result": {"results": [{"ui": "C0000010"}, {"ui": "C0000011"}]}}
        self.assertIsNone(ingredient_classes("test", "test-key"))
        get.assert_called_once()

    @patch("apps.records.services.allergen_terminology._get")
    def test_public_api_does_not_accept_a_branded_product_as_an_ingredient(self, get):
        get.side_effect = [{"idGroup": {"rxnormId": ["7"]}}, {"properties": {"tty": "SBD"}}]
        self.assertIsNone(ingredient_classes("test", None))

    @patch("apps.records.services.allergen_terminology._get")
    def test_public_rxnorm_fallback_when_umls_crosswalk_is_unavailable(self, get):
        get.side_effect = [
            {"result": {"results": [{"ui": "C0002645"}]}},
            TerminologyUnavailable(),
            {"idGroup": {"rxnormId": ["723"]}},
            {"properties": {"tty": "IN"}},
            {"rxclassDrugInfoList": {}},
        ]
        self.assertEqual(ingredient_classes("amoxicillin", "test-key"), (None, "723", {}))
