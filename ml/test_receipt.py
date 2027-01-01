"""Exercise missing-item routing against the real sample library and custom IDs."""
import csv
from pathlib import Path
import unittest
from desk import lookup

class ReceiptTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = []
        for path in (Path(__file__).resolve().parents[1] / "web/public/training").glob("*.csv"):
            with path.open(encoding="utf-8-sig") as f:
                for r in csv.DictReader(f):
                    cls.rows.append(dict(policyId=r["Policy ID"],name=r["Policy Name"],
                        conditions=r["Conditions"],resolution=r["Resolution"],
                        keywords=r["Keywords"].split(";"),category=r["Category"]))

    def test_item_vs_package(self):
        for expected, cases in {
            "ORD-102": ["i did not get my item","No item in the package","I never got one of the items",
                        "My grocery bag has a missing item from the receipt","I didnt recieve my item",
                        "The order arrived without the milk","I have not received my product"],
            "ORD-107": ["I did not get my order","my parcel didn't show up"],
            "ORD-108": ["I didn't get my receipt for the order"],
            "ACC-203": ["I did not get my OTP"],
            "ORD-106": ["my refund has not arrived"],
            "": ["nothing is missing from my order","I did not get my tracking number"]
        }.items():
            for query in cases:
                with self.subTest(query=query):
                    result=lookup(query,self.rows)
                    self.assertEqual(next(iter(result["results"]),{}).get("id",""),expected)
                    self.assertEqual(result["status"],"review" if expected else "none")

    def test_custom_library(self):
        policy=dict(policyId="SHOP-8",name="Item missing",conditions="One item missing from order",resolution="Verify packing list.")
        result=lookup("i did not get my item",[policy])
        self.assertEqual(result["results"][0]["resolution"],policy["resolution"])
        self.assertEqual(lookup("i did not get my item",[r for r in self.rows if r["policyId"]!="ORD-102"])["status"],"none")
