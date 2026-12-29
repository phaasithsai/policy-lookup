import unittest
from normalization import clean_case
from desk import lookup


class CleanCases(unittest.TestCase):
    def test_chat(self):
        text = "[12:35 PM, 12/29/2026] Alex: My order is 45 minutes late\n12:36:11 - Agent: What is the order ID?\n[12:37] Customer: ORD-101"
        self.assertEqual(clean_case(text), "My order is 45 minutes late\nWhat is the order ID?\nORD-101")

    def test_email(self):
        text = "From: alex@example.org\nSent: 12/29/2026 10:00\nSubject: Re: Invoice\n> I paid $75 at 15:34.\nSent from my iPhone"
        self.assertEqual(clean_case(text), "Invoice\nI paid $75 at 15:34.")

    def test_exact(self):
        result = lookup("2026-12-29T12:35:20Z Customer: IT-301", [{"id":"IT-301","resolution":"Check network"}])
        self.assertEqual(result["status"],"exact")
        self.assertEqual(result["cleanedText"],"IT-301")

    def test_empty(self):
        with self.assertRaises(ValueError):
            lookup("[12:00 PM]\nReply", [{"name":"Reply"}])


if __name__ == "__main__":
    unittest.main()
