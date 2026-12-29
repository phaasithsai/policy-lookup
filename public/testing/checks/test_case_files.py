import io
import unittest

import pymupdf
from docx import Document
from openpyxl import Workbook
from case_files import read_case

CASE = "I forgot my password"


class CaseFiles(unittest.TestCase):
    def test_messages(self):
        for ext, text in [
            ("txt", CASE), ("log", CASE), ("csv", CASE),
            ("json", '{"message":"I forgot my password","id":123}'),
            ("html", "<p>I forgot my password</p><script>ignore()</script>"),
            ("eml", "Subject: Password\n\nI forgot my password"),
        ]:
            with self.subTest(ext=ext):
                self.assertIn(CASE, read_case(text.encode(), ext)["text"])

    def test_office(self):
        word = Document()
        word.add_paragraph(CASE)
        book = Workbook()
        book.active["A1"] = CASE
        for app, ext in [(word, "docx"), (book, "xlsx")]:
            buffer = io.BytesIO()
            app.save(buffer)
            self.assertEqual(read_case(buffer.getvalue(), ext)["text"], CASE)

    def test_pdf_and_ocr(self):
        with pymupdf.open() as doc:
            page = doc.new_page(width=450, height=130)
            page.insert_text((25, 65), CASE, fontsize=22)
            self.assertEqual(read_case(doc.tobytes(), "pdf")["text"], CASE)
            png = page.get_pixmap(matrix=pymupdf.Matrix(2, 2)).tobytes()
        self.assertIn("password", read_case(png, "png")["text"].lower())
        with pymupdf.open() as scan:
            page = scan.new_page(width=450, height=130)
            page.insert_image(page.rect, stream=png)
            result = read_case(scan.tobytes(), "pdf")
            self.assertTrue(result["ocr"])
            self.assertIn("password", result["text"].lower())

    def test_rejection(self):
        for data in [b"", b"\0binary", b"x"*12001]:
            with self.assertRaises(ValueError):
                read_case(data, "txt")


if __name__ == "__main__":
    unittest.main()
