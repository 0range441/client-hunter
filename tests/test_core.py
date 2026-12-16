import sys
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import auditor
import classify
import hunter
import leadsfile


class TestPhone(unittest.TestCase):
    def test_norm_phone(self):
        self.assertEqual(hunter.norm_phone("+7 (900) 123-45-67"), "+79001234567")
        self.assertEqual(hunter.norm_phone("8 900 123 45 67"), "+79001234567")
        self.assertEqual(hunter.norm_phone("9001234567"), "+79001234567")
        self.assertIsNone(hunter.norm_phone("8 800 555-35-35"))
        self.assertIsNone(hunter.norm_phone("+7 495 000-00-00"))
        self.assertIsNone(hunter.norm_phone("123"))


class TestClassifier(unittest.TestCase):
    def test_cafe_classified(self):
        result = classify.classify({"name": "Демо-кофейня", "amenity": "cafe"})
        self.assertIsNotNone(result)
        self.assertEqual(result["group"], "cafe")
        self.assertTrue(result["label"])

    def test_brand_is_skipped(self):
        result = classify.classify({"name": "Демо-сеть", "shop": "supermarket", "brand": "Демо"})
        self.assertIsNone(result)


class TestAuditor(unittest.TestCase):
    def setUp(self):
        self.tags = {"name": "Демо-кофейня", "amenity": "cafe", "phone": "+7 (900) 123-45-67"}
        _, line = hunter.build_contacts(self.tags)
        self.lead = {
            "name": "Демо-кофейня", "phone": "+79001234567", "price": 6000,
            "contacts_line": line, "coords": [55.0, 37.0],
            "city": "Демоград", "income_est": "50–100 тыс. ₽/мес",
            "source": "OSM node/1", "client_no": 2,
        }
        self.element = {"type": "node", "id": 1, "lat": 55.0, "lon": 37.0, "tags": self.tags}

    def test_fresh_match_confirmed(self):
        status, reasons = auditor.compare(self.lead, self.element, Counter({"+79001234567": 1}))
        self.assertEqual(status, "подтверждено", reasons)

    def test_changed_phone_refuted(self):
        self.element["tags"]["phone"] = "+7 (900) 765-43-21"
        status, reasons = auditor.compare(self.lead, self.element, Counter())
        self.assertEqual(status, "опровергнуто")
        self.assertTrue(reasons)

    def test_new_site_refuted(self):
        self.element["tags"]["website"] = "https://example.invalid"
        status, _ = auditor.compare(self.lead, self.element, Counter())
        self.assertEqual(status, "опровергнуто")

    def test_missing_object_refuted(self):
        status, reasons = auditor.compare(self.lead, None, Counter())
        self.assertEqual(status, "опровергнуто")
        self.assertTrue(reasons)


class TestLeadsFile(unittest.TestCase):
    def test_next_client_no(self):
        self.assertEqual(hunter.next_client_no([{"client_no": 2}, {"client_no": 7}]), 8)

    def test_wrap_keeps_width(self):
        lines = leadsfile._wrap("слово " * 20, 18)
        self.assertTrue(lines)
        self.assertTrue(all(len(line) <= 18 for line in lines))


if __name__ == "__main__":
    unittest.main()
