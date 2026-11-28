# Invoice Digitization & Validation CLI

## What This Does

This is a small Python CLI tool that reads invoice images using Tesseract OCR, extracts key fields, normalizes dates and money amounts, checks that `subtotal + tax = total`, saves valid invoices to SQLite without creating duplicates, keeps a full scan history log, and writes the results to `output.json`.

## Setup

1. Install Tesseract OCR on your computer:
   - **Mac:** `brew install tesseract`
   - **Linux (Ubuntu/Debian):** `sudo apt install tesseract-ocr`
   - **Windows:** Download from https://github.com/UB-Mannheim/tesseract/wiki
2. Create and activate a virtual environment, then install Python packages:
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```

## How to Run

Run the script on the 4 default invoice images:
```bash
python3 main.py
```

Optional flags defined in `main.py`:
- `--db`: path to the SQLite database file (default: `invoices.db`)
- `--out`: path to the output JSON file (default: `output.json`)
- You can also pass specific image paths as arguments, for example:
  ```bash
  python3 main.py invoice-101.png invoice-102.png --db invoices.db --out output.json
  ```

## How to Test

The tests use fixed OCR text (no real OCR required):
```bash
python3 -m unittest -v test_invoices.py
```

## Database

The SQLite schema is defined in `db.py` (`SCHEMA_SQL`) with two tables:
- `invoices`: stores unique, valid invoices (`invoice_number`, `vendor`, `vendor_normalized`, `invoice_date`, `currency`, `subtotal_paise`, `tax_paise`, `total_paise`, `created_at`).
- `scan_logs`: stores a log row for every scanned image (`source_filename`, `raw_ocr_text`, `invoice_number`, `status`, `review_reasons`, `invoice_id`, `scanned_at`).

## Duplicate Key

The `invoices` table uses `UNIQUE(invoice_number, vendor_normalized)` as its duplicate key:
- The same invoice number can exist for different vendors, so `invoice_number` alone is not enough.
- The vendor name is trimmed and upper-cased into `vendor_normalized` so `"Acme Office Supplies"` and `"ACME OFFICE SUPPLIES"` match as the same vendor.
- The database enforces this `UNIQUE` constraint too, and `db.py` checks it before inserting.

## Traceability

Every scanned file is saved in `scan_logs`, including duplicates and failed scans, along with the raw OCR text and reasons. `scan_logs` grows on every run on purpose, as a history log. For duplicate scans, `invoice_id` links back to the original row in `invoices`.

## Money

Amounts are parsed using Python's `Decimal` and stored as integer paise (`amount * 100`), never `float`.

## Assumptions

- Dates written with slashes like `01/10/2026` are read as `DD/MM/YYYY` and saved as `YYYY-MM-DD`.
- A date with a different format (or missing, like `[not supplied]`) cannot be parsed and goes to `needs_review`.

## Limitations

- A duplicate scan with different amounts for the same `invoice_number` and `vendor_normalized` is still treated as a duplicate and is not flagged for amount differences.
- OCR quality depends on Tesseract and the image quality.
- Only the field labels shown in the 4 sample invoices (`Invoice:`, `Vendor:`, `Date:`, `Currency:`, `Subtotal:`, `Tax:`, `Total:`) are supported.

## Where a Human Would Correct or Add Retries

- **Human correction:** Records with status `needs_review` or `error` are written to `output.json` and `scan_logs` with `review_reasons`. In a full system, a human reviewer would open these flagged items, fix the missing or wrong values, and re-run validation before inserting them into `invoices`. This review interface is not built yet.
- **Retries:** Inside `run_pipeline()` in `main.py` (where Tesseract reads each image inside `try/except`), we could retry failed or unclear scans with basic image cleanup (like grayscale or resizing) or different Tesseract settings before marking them as `error` or `needs_review`. Automatic retries are not built yet.

## AI Use

I used AI tools (Claude, Gemini and Antigravity) for guidance and code. I am reviewing every file so I can explain it and change it in a walkthrough.
