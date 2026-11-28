import re
from datetime import datetime
from decimal import Decimal, InvalidOperation


def extract_field(pattern, text):
    """Search text for a regex pattern and return the cleaned first capture group."""
    match = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
    if match:
        return match.group(1).strip()
    return None


def parse_amount(value_str):
    """Convert an amount string like '1,200.50' into a Decimal, or None if invalid."""
    if not value_str:
        return None
    try:
        # Remove commas and extra spaces before converting to Decimal
        cleaned = value_str.replace(",", "").strip()
        return Decimal(cleaned)
    except InvalidOperation:
        return None


def to_paise(amount_dec):
    """Convert a Decimal amount (e.g. 1200.50) into exact integer paise (120050)."""
    return int((amount_dec * 100).quantize(Decimal("1")))


def parse_date(date_str):
    """Normalize YYYY-MM-DD or DD/MM/YYYY date strings into YYYY-MM-DD."""
    if not date_str:
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            dt = datetime.strptime(date_str.strip(), fmt)
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None


def process_ocr_text(raw_text, source_filename):
    """Extract, normalize, and validate all required fields from raw OCR text."""
    reasons = []

    invoice_no   = extract_field(r"^Invoice:\s*(.+)", raw_text)
    vendor       = extract_field(r"^Vendor:\s*(.+)", raw_text)
    raw_date     = extract_field(r"^Date:\s*(.+)", raw_text)
    currency     = extract_field(r"^Currency:\s*(.+)", raw_text)
    raw_subtotal = extract_field(r"^Subtotal:\s*(.+)", raw_text)
    raw_tax      = extract_field(r"^Tax:\s*(.+)", raw_text)
    raw_total    = extract_field(r"^Total:\s*(.+)", raw_text)

    # Check required text fields
    if not invoice_no:
        reasons.append("Missing invoice_number")
    if not vendor:
        reasons.append("Missing vendor")
    if not currency:
        reasons.append("Missing currency")

    # Normalize and validate date
    clean_date = parse_date(raw_date)
    if not clean_date:
        reasons.append(f"Invalid or missing date: '{raw_date}'")

    # Parse amounts as Decimal (never float)
    subtotal_dec = parse_amount(raw_subtotal)
    tax_dec      = parse_amount(raw_tax)
    total_dec    = parse_amount(raw_total)

    if subtotal_dec is None:
        reasons.append(f"Invalid or missing subtotal: '{raw_subtotal}'")
    if tax_dec is None:
        reasons.append(f"Invalid or missing tax: '{raw_tax}'")
    if total_dec is None:
        reasons.append(f"Invalid or missing total: '{raw_total}'")

    # Validate math: subtotal + tax == total
    if subtotal_dec is not None and tax_dec is not None and total_dec is not None:
        if subtotal_dec + tax_dec != total_dec:
            reasons.append(
                f"Total mismatch: {subtotal_dec} + {tax_dec} = {subtotal_dec + tax_dec}, "
                f"but invoice shows {total_dec}"
            )

    status = "needs_review" if reasons else "valid"

    return {
        "source_filename": source_filename,
        "raw_ocr_text": raw_text,
        "invoice_number": invoice_no,
        "vendor": vendor,
        "vendor_normalized": vendor.strip().upper() if vendor else None,
        "invoice_date": clean_date,
        "currency": currency.upper() if currency else None,
        "subtotal": str(subtotal_dec) if subtotal_dec is not None else None,
        "tax": str(tax_dec) if tax_dec is not None else None,
        "total": str(total_dec) if total_dec is not None else None,
        "subtotal_paise": to_paise(subtotal_dec) if subtotal_dec is not None else None,
        "tax_paise": to_paise(tax_dec) if tax_dec is not None else None,
        "total_paise": to_paise(total_dec) if total_dec is not None else None,
        "status": status,
        "review_reasons": reasons,
    }
