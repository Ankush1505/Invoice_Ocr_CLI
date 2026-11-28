import argparse
import json
from pathlib import Path
import pytesseract
from PIL import Image

from processor import process_ocr_text
from db import get_connection, save_record


DEFAULT_IMAGES = [
    "invoice-101.png",
    "invoice-101-copy.png",
    "invoice-102.png",
    "invoice-103-review.png",
]


def run_pipeline(image_paths, db_path="invoices.db", output_path="output.json"):
    """Run OCR, extraction, validation, SQLite storage, and JSON export."""
    conn = get_connection(db_path)
    results = []

    try:
        for img_path in image_paths:
            filename = Path(img_path).name

            try:
                img = Image.open(img_path)
                raw_text = pytesseract.image_to_string(img)
                record = process_ocr_text(raw_text, filename)
            except Exception as exc:
                # One failed image must not stop the rest
                record = {
                    "source_filename": filename,
                    "raw_ocr_text": "",
                    "invoice_number": None,
                    "vendor": None,
                    "vendor_normalized": None,
                    "invoice_date": None,
                    "currency": None,
                    "subtotal": None,
                    "tax": None,
                    "total": None,
                    "subtotal_paise": None,
                    "tax_paise": None,
                    "total_paise": None,
                    "status": "error",
                    "review_reasons": [f"OCR processing failed: {exc}"],
                }

            final_status, final_reasons = save_record(conn, record)
            record["status"] = final_status
            record["review_reasons"] = final_reasons
            results.append(record)

            print(f"[{final_status.upper()}] {filename} -> Invoice: {record['invoice_number']}")
            if final_reasons:
                for reason in final_reasons:
                    print(f"   Reason: {reason}")
    finally:
        conn.close()

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    print(f"\nSaved {len(results)} results to {output_path} and database {db_path}")
    return results


def main():
    parser = argparse.ArgumentParser(description="Digitize and validate invoice images.")
    parser.add_argument(
        "images",
        nargs="*",
        default=DEFAULT_IMAGES,
        help="Invoice image files to process (defaults to the 4 task images).",
    )
    parser.add_argument("--db", default="invoices.db", help="Path to SQLite database.")
    parser.add_argument("--out", default="output.json", help="Path to output JSON file.")
    args = parser.parse_args()

    run_pipeline(args.images, db_path=args.db, output_path=args.out)


if __name__ == "__main__":
    main()
