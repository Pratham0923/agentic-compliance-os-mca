"""
domains/gst/compliance/gstr1/__init__.py

GST GSTR-1 Compliance Module.
Validates outward supplies evidence, B2B/B2C line-item invoices, credit/debit notes,
tax rate calculations, and summary versus detailed liability totals.
"""

from domains.gst.compliance.gstr1.applicability import assess_gstr1_applicability
from domains.gst.compliance.gstr1.schema import (
    GSTR1Context,
    GSTR1Evidence,
    GSTR1Facts,
    GSTR1InvoiceItem,
    GSTR1SummaryTotals,
)
from domains.gst.compliance.gstr1.validators import run_gstr1_validators

__all__ = [
    "GSTR1Context",
    "GSTR1Evidence",
    "GSTR1Facts",
    "GSTR1InvoiceItem",
    "GSTR1SummaryTotals",
    "assess_gstr1_applicability",
    "run_gstr1_validators",
]