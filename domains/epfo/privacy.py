"""Sanitize EPFO output at the domain boundary, before storage or presentation."""
import re
from hashlib import sha256
from decimal import Decimal

SENSITIVE = {
    "uan", "previous_uan", "pan", "member_id", "aadhaar", "aadhaar_number",
    "employee_name", "member_name", "employer_name", "date_of_birth", "dob",
    "address", "email", "phone", "bank_account", "account_number",
    "trrn", "transaction_reference", "challan_reference", "establishment_code",
}


def public_document_id(value):
    return "epfo-document-" + sha256(str(value).encode()).hexdigest()[:20]


def redact_known(value, *records):
    secrets = set()
    def collect(record):
        if isinstance(record, dict):
            for key, item in record.items():
                if str(key).lower() in SENSITIVE and isinstance(item, (str, int)) and not isinstance(item, bool):
                    if len(str(item)) >= 3:
                        secrets.add(str(item))
                collect(item)
        elif isinstance(record, (tuple, list)):
            for item in record:
                collect(item)
    for record in records:
        collect(record)
    def clean(item):
        if isinstance(item, dict):
            return {k: clean(v) for k, v in item.items()}
        if isinstance(item, (tuple, list)):
            return [clean(v) for v in item]
        if isinstance(item, str):
            for secret in sorted(secrets, key=len, reverse=True):
                item = re.sub(re.escape(secret), "[REDACTED]", item, flags=re.IGNORECASE)
            return safe_text(item)
        return item
    return clean(redact(value))


def safe_text(value: str) -> str:
    value = re.sub(r"(?i)\b[A-Z]{5}\s*\d{4}\s*[A-Z]\b", "[PAN REDACTED]", value)
    value = re.sub(r"(?<!\d)(?:\d[ \t-]*){12}(?!\d)", "[IDENTIFIER REDACTED]", value)
    return value


def redact(value, key=""):
    if key.lower() in SENSITIVE and value is not None:
        return "[REDACTED]"
    if isinstance(value, dict):
        return {safe_text(str(k)): redact(v, str(k)) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact(v) for v in value]
    if isinstance(value, str):
        return safe_text(value)
    if isinstance(value, Decimal):
        return str(value) if value.is_finite() else "[INVALID NUMBER]"
    if isinstance(value, float):
        import math
        return value if math.isfinite(value) else "[INVALID NUMBER]"
    return value
