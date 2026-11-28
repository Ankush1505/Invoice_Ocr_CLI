import json
import sqlite3
from datetime import datetime, timezone


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS invoices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    invoice_number TEXT NOT NULL,
    vendor TEXT NOT NULL,
    vendor_normalized TEXT NOT NULL,
    invoice_date TEXT NOT NULL,
    currency TEXT NOT NULL,
    subtotal_paise INTEGER NOT NULL,
    tax_paise INTEGER NOT NULL,
    total_paise INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(invoice_number, vendor_normalized)
);

CREATE TABLE IF NOT EXISTS scan_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_filename TEXT NOT NULL,
    raw_ocr_text TEXT NOT NULL,
    invoice_number TEXT,
    status TEXT NOT NULL,
    review_reasons TEXT,
    invoice_id INTEGER,
    scanned_at TEXT NOT NULL,
    FOREIGN KEY (invoice_id) REFERENCES invoices(id)
);
"""


def get_connection(db_path="invoices.db"):
    """Open a SQLite connection and ensure tables exist."""
    conn = sqlite3.connect(db_path)
    conn.executescript(SCHEMA_SQL)
    return conn


def save_record(conn, record):
    """
    Store a processed invoice record in SQLite.
    - Valid invoices are inserted once (keyed by invoice_number + normalized vendor).
    - Duplicate scans are NOT re-inserted into invoices, but ARE logged in scan_logs.
    - Incomplete/invalid records go to scan_logs with status 'needs_review' or 'error'.
    """
    now = datetime.now(timezone.utc).isoformat()
    cursor = conn.cursor()

    invoice_id = None
    final_status = record["status"]
    reasons = list(record["review_reasons"])

    if final_status == "valid":
        # Check if this invoice already exists using our duplicate key
        cursor.execute(
            "SELECT id FROM invoices WHERE invoice_number = ? AND vendor_normalized = ?",
            (record["invoice_number"], record["vendor_normalized"]),
        )
        existing = cursor.fetchone()

        if existing:
            invoice_id = existing[0]
            final_status = "duplicate"
            reasons.append("Duplicate invoice already exists in database")
        else:
            cursor.execute(
                """
                INSERT INTO invoices (
                    invoice_number, vendor, vendor_normalized,
                    invoice_date, currency,
                    subtotal_paise, tax_paise, total_paise, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record["invoice_number"],
                    record["vendor"],
                    record["vendor_normalized"],
                    record["invoice_date"],
                    record["currency"],
                    record["subtotal_paise"],
                    record["tax_paise"],
                    record["total_paise"],
                    now,
                ),
            )
            invoice_id = cursor.lastrowid

    # Always log the source scan (keeps full traceability for all scans, including duplicates)
    cursor.execute(
        """
        INSERT INTO scan_logs (
            source_filename, raw_ocr_text, invoice_number,
            status, review_reasons, invoice_id, scanned_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            record["source_filename"],
            record["raw_ocr_text"],
            record["invoice_number"],
            final_status,
            json.dumps(reasons),
            invoice_id,
            now,
        ),
    )
    conn.commit()

    return final_status, reasons
