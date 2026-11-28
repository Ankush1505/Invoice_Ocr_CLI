import sqlite3
import unittest

from db import SCHEMA_SQL, save_record
from processor import process_ocr_text


VALID_OCR_TEXT = """
SYNTHETIC TEST INVOICE
Invoice: TNM-101
Vendor: Acme Office Supplies
Date: 2026-10-01
Currency: INR
Subtotal: 1200.50
Tax: 216.09
Total: 1416.59
"""

DUPLICATE_OCR_TEXT = """
SYNTHETIC TEST INVOICE
Invoice: TNM-101
Vendor: ACME OFFICE SUPPLIES
Date: 01/10/2026
Currency: INR
Subtotal: 1,200.50
Tax: 216.09
Total: 1,416.59
"""

INCOMPLETE_OCR_TEXT = """
SYNTHETIC TEST INVOICE
Invoice: TNM-103
Vendor: Gamma Paper Co
Date: [not supplied]
Currency: INR
Subtotal: 1000.00
Tax: 180.00
Total: 1170.00
"""


class TestInvoicePipeline(unittest.TestCase):
    def setUp(self):
        # Use an in-memory SQLite database so tests are fast and isolated
        self.conn = sqlite3.connect(":memory:")
        self.conn.executescript(SCHEMA_SQL)

    def tearDown(self):
        self.conn.close()

    def test_valid_invoice_fields_and_db_insert(self):
        """Test 1: Valid OCR text extracts, normalizes, passes math check, and saves."""
        record = process_ocr_text(VALID_OCR_TEXT, "invoice-101.png")
        status, reasons = save_record(self.conn, record)

        self.assertEqual(status, "valid")
        self.assertEqual(reasons, [])
        self.assertEqual(record["invoice_number"], "TNM-101")
        self.assertEqual(record["invoice_date"], "2026-10-01")
        self.assertEqual(record["subtotal_paise"], 120050)
        self.assertEqual(record["tax_paise"], 21609)
        self.assertEqual(record["total_paise"], 141659)

        invoice_count = self.conn.execute("SELECT COUNT(*) FROM invoices").fetchone()[0]
        self.assertEqual(invoice_count, 1)

    def test_duplicate_or_repeated_import(self):
        """Test 2: Duplicate scan does not duplicate invoices, but keeps full scan log."""
        first_record = process_ocr_text(VALID_OCR_TEXT, "invoice-101.png")
        second_record = process_ocr_text(DUPLICATE_OCR_TEXT, "invoice-101-copy.png")

        status1, _ = save_record(self.conn, first_record)
        status2, reasons2 = save_record(self.conn, second_record)

        self.assertEqual(status1, "valid")
        self.assertEqual(status2, "duplicate")
        self.assertEqual(second_record["invoice_date"], "2026-10-01")
        self.assertIn("Duplicate", reasons2[0])

        # Only 1 unique invoice row exists in invoices table
        invoice_count = self.conn.execute("SELECT COUNT(*) FROM invoices").fetchone()[0]
        self.assertEqual(invoice_count, 1)

        # Both source scans are logged in scan_logs pointing to the same invoice_id
        logs = self.conn.execute(
            "SELECT source_filename, status, invoice_id FROM scan_logs ORDER BY id"
        ).fetchall()
        self.assertEqual(
            logs,
            [
                ("invoice-101.png", "valid", 1),
                ("invoice-101-copy.png", "duplicate", 1),
            ],
        )

    def test_incomplete_or_unclear_input_goes_to_needs_review(self):
        """Test 3: Missing date and math mismatch are flagged for review, never saved as valid."""
        record = process_ocr_text(INCOMPLETE_OCR_TEXT, "invoice-103-review.png")
        status, reasons = save_record(self.conn, record)

        self.assertEqual(status, "needs_review")
        self.assertEqual(len(reasons), 2)
        self.assertTrue(any("date" in r.lower() for r in reasons))
        self.assertTrue(any("mismatch" in r.lower() for r in reasons))

        # Invalid invoice must NOT enter the valid invoices table
        invoice_count = self.conn.execute("SELECT COUNT(*) FROM invoices").fetchone()[0]
        self.assertEqual(invoice_count, 0)

        # Scan log must still capture the failed scan and reasons
        log = self.conn.execute(
            "SELECT source_filename, status, invoice_id FROM scan_logs"
        ).fetchone()
        self.assertEqual(log, ("invoice-103-review.png", "needs_review", None))


if __name__ == "__main__":
    unittest.main()
