"""Behavioral checks that do not need the ignored evaluation archive."""
import unittest
from desk import lookup


class OtherLibraries(unittest.TestCase):
    def setUp(self):
        self.rows = [
            dict(policyId="ARCH-1", name="Archive reading room",
                 conditions="Researcher requests an archive desk for a day.",
                 keywords=["reading room", "archive desk", "research desk"],
                 resolution="Reserve the desk.", exceptions="Members only."),
            dict(policyId="ARCH-2", name="Document digitization",
                 conditions="Researcher wants a digital scan of records.",
                 keywords=["digital scan", "digitization", "scan records"],
                 resolution="Check the rights register.", exceptions="Restricted files excluded."),
        ]

    def test_document_evidence(self):
        for q, idx in [("Could I reserve a reading room on Friday?",0),
                       ("I want a digital scan of these records.",1)]:
            with self.subTest(q=q):
                result=lookup(q,self.rows)
                self.assertEqual(result["status"],"review")
                top=result["results"][0]
                self.assertEqual(top["id"], self.rows[idx]["policyId"])
                self.assertEqual(top["exceptions"], self.rows[idx]["exceptions"])
                self.assertEqual(top["resolution"], self.rows[idx]["resolution"])
                self.assertEqual(lookup(q,[self.rows[1-idx]])["status"],"none")

    def test_generic_overlap(self):
        for q in ["How much is a room for two nights?", "What's the weather at the archive today?"]:
            with self.subTest(q=q):
                self.assertEqual(lookup(q,self.rows)["status"],"none")

    def test_context_and_recovery(self):
        rows=[dict(policyId="X",name="Password reset",resolution="Check identity."),
              dict(policyId="Y",name="Deleted file recovery",resolution="Review backups.")]
        result=lookup("How can I restore the apss of my user profile?",rows)
        self.assertEqual(result["results"][0]["id"],"X")
        self.assertEqual(result["corrections"]["apss"],"password")
        self.assertEqual(lookup("I cannot pay for this purchase",rows)["status"],"none")

