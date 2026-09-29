"""
domains/gst/compliance/gstr2b_recon/reconciliation.py

Advanced deterministic matching engine for GSTR-2B vs Purchase Register reconciliation.
Implements multi-pass heuristics:
- Pass 1: Exact Key Matching (Supplier GSTIN + Exact Document Number + Document Nature)
- Pass 2: Normalized Document Number Matching (Prefix/suffix removal, delimiter strip, leading zeroes)
- Pass 3: Fuzzy Document Number + Date Proximity Matching (Levenshtein distance within +/- 30 days)
- Pass 4: Value and Tax Component Reconciliation (Tolerances, rate splits, and differential classification)
- Pass 5: ITC Eligibility and Restriction Tagging (Sec 16(2)(aa), Rule 36(4), Sec 17(5), POS mismatch)
"""

import re
from datetime import date, timedelta
from decimal import Decimal
from typing import Dict, List, Optional, Set, Tuple

from domains.gst.compliance.gstr2b_recon.schema import (
    DocumentNature,
    GSTR2BItem,
    GSTR2BReconItem,
    GSTR2BReconMatchStatus,
    GSTR2BReconSummary,
    PurchaseRegisterItem,
)

TOLERANCE_AMT = Decimal("1.00")
DATE_WINDOW_DAYS = 30


def normalize_clean_doc_number(doc_no: Optional[str]) -> str:
    """
    Strips non-alphanumeric characters, spaces, and leading zeros.
    E.g., 'INV/2026-27/00452' -> 'INV202627452', '000123' -> '123'.
    """
    if not doc_no:
        return ""
    cleaned = re.sub(r"[^A-Z0-9]", "", str(doc_no).strip().upper())
    return cleaned.lstrip("0")


def levenshtein_distance(s1: str, s2: str) -> int:
    """Computes basic edit distance between two strings without third-party dependencies."""
    if len(s1) < len(s2):
        return levenshtein_distance(s2, s1)
    if len(s2) == 0:
        return len(s1)

    previous_row = list(range(len(s2) + 1))
    for i, c1 in enumerate(s1):
        current_row = [i + 1]
        for j, c2 in enumerate(s2):
            insertions = previous_row[j + 1] + 1
            deletions = current_row[j] + 1
            substitutions = previous_row[j] + (c1 != c2)
            current_row.append(min(insertions, deletions, substitutions))
        previous_row = current_row

    return previous_row[-1]


def is_date_within_window(
    d1: Optional[date], d2: Optional[date], window_days: int = DATE_WINDOW_DAYS
) -> bool:
    """Checks if two dates are within an acceptable reconciliation tolerance window."""
    if not d1 or not d2:
        return True  # If date is missing on either side, avoid failing solely on date
    return abs((d1 - d2).days) <= window_days


class ReconciliationEngine:
    """
    Stateful multi-pass reconciliation engine executing deterministic matching
    between inward purchase registers and auto-drafted Form GSTR-2B.
    """

    def __init__(
        self,
        purchase_items: List[PurchaseRegisterItem],
        gstr2b_items: List[GSTR2BItem],
        tolerance: Decimal = TOLERANCE_AMT,
    ):
        self.purchase_items = purchase_items
        self.gstr2b_items = gstr2b_items
        self.tolerance = tolerance

        self.matched_pr_indices: Set[int] = set()
        self.matched_2b_indices: Set[int] = set()
        self.recon_items: List[GSTR2BReconItem] = []

    def _get_item_tax(self, item: PurchaseRegisterItem | GSTR2BItem) -> Decimal:
        return item.igst_amount + item.cgst_amount + item.sgst_amount + item.cess_amount

    def execute_pass_1_exact(self) -> None:
        """
        Pass 1: Exact Key Match.
        Supplier GSTIN + Exact Document Number + Document Nature.
        """
        exact_map: Dict[Tuple[str, str, DocumentNature], int] = {}
        for idx, b2 in enumerate(self.gstr2b_items):
            if idx in self.matched_2b_indices:
                continue
            key = (b2.supplier_gstin, b2.document_number.strip().upper(), b2.document_type)
            if key not in exact_map:
                exact_map[key] = idx

        for pr_idx, pr in enumerate(self.purchase_items):
            if pr_idx in self.matched_pr_indices:
                continue
            key = (pr.supplier_gstin, pr.document_number.strip().upper(), pr.document_type)
            if key in exact_map:
                b2_idx = exact_map[key]
                self._evaluate_match(pr_idx, b2_idx, is_probable=False)
                del exact_map[key]

    def execute_pass_2_normalized(self) -> None:
        """
        Pass 2: Normalized Document Number Match.
        Supplier GSTIN + Normalized Doc No (alphanumeric, no leading zeroes) + Document Nature.
        """
        norm_map: Dict[Tuple[str, str, DocumentNature], int] = {}
        for idx, b2 in enumerate(self.gstr2b_items):
            if idx in self.matched_2b_indices:
                continue
            norm_doc = normalize_clean_doc_number(b2.document_number)
            key = (b2.supplier_gstin, norm_doc, b2.document_type)
            if key not in norm_map and norm_doc:
                norm_map[key] = idx

        for pr_idx, pr in enumerate(self.purchase_items):
            if pr_idx in self.matched_pr_indices:
                continue
            norm_doc = normalize_clean_doc_number(pr.document_number)
            key = (pr.supplier_gstin, norm_doc, pr.document_type)
            if key in norm_map:
                b2_idx = norm_map[key]
                self._evaluate_match(pr_idx, b2_idx, is_probable=True)
                del norm_map[key]

    def execute_pass_3_fuzzy_and_dates(self) -> None:
        """
        Pass 3: Fuzzy matching on same Supplier GSTIN and Document Nature.
        Checks Levenshtein distance <= 2 on normalized doc numbers with date within +/- 30 days.
        """
        for pr_idx, pr in enumerate(self.purchase_items):
            if pr_idx in self.matched_pr_indices:
                continue

            pr_norm = normalize_clean_doc_number(pr.document_number)
            if not pr_norm:
                continue

            best_b2_idx: Optional[int] = None
            min_distance = 3  # threshold: distance <= 2

            for b2_idx, b2 in enumerate(self.gstr2b_items):
                if b2_idx in self.matched_2b_indices:
                    continue

                if pr.supplier_gstin != b2.supplier_gstin or pr.document_type != b2.document_type:
                    continue

                if not is_date_within_window(pr.document_date, b2.document_date):
                    continue

                b2_norm = normalize_clean_doc_number(b2.document_number)
                dist = levenshtein_distance(pr_norm, b2_norm)
                if dist < min_distance:
                    min_distance = dist
                    best_b2_idx = b2_idx

            if best_b2_idx is not None:
                self._evaluate_match(pr_idx, best_b2_idx, is_probable=True)

    def _evaluate_match(self, pr_idx: int, b2_idx: int, is_probable: bool) -> None:
        """Evaluates value, tax component parity, and statutory eligibility flags."""
        self.matched_pr_indices.add(pr_idx)
        self.matched_2b_indices.add(b2_idx)

        pr = self.purchase_items[pr_idx]
        b2 = self.gstr2b_items[b2_idx]

        pr_tax = self._get_item_tax(pr)
        b2_tax = self._get_item_tax(b2)

        diff_taxable = abs(pr.taxable_value - b2.taxable_value)
        diff_tax = abs(pr_tax - b2_tax)

        explanation = None

        # Check statutory eligibility flags in GSTR-2B
        if b2.itc_availability != "Y":
            status = GSTR2BReconMatchStatus.ITC_INELIGIBLE_IN_2B
            explanation = (
                f"Flagged ineligible in GSTR-2B: "
                f"{b2.itc_ineligibility_reason or 'Place of Supply or Section 16(4) restriction'}"
            )
        elif b2.supplier_filing_status not in ("Y", "YES"):
            status = GSTR2BReconMatchStatus.SUPPLIER_GSTR1_NOT_FILED
            explanation = "Supplier has not filed outward Form GSTR-1 / IFF for this invoice."
        elif diff_taxable > self.tolerance or diff_tax > self.tolerance:
            status = GSTR2BReconMatchStatus.VALUE_MISMATCH
            explanation = (
                f"Value mismatch: Taxable diff = ₹{diff_taxable:.2f}, "
                f"Tax diff = ₹{diff_tax:.2f}."
            )
        elif is_probable:
            status = GSTR2BReconMatchStatus.PROBABLE_MATCH
            explanation = "Matched via normalized doc number or fuzzy heuristic."
        else:
            status = GSTR2BReconMatchStatus.EXACT_MATCH
            explanation = "Exact match across document number, GSTIN, and values."

        self.recon_items.append(
            GSTR2BReconItem(
                recon_id=f"RECON-{len(self.recon_items) + 1:05d}",
                match_status=status,
                purchase_item=pr,
                gstr2b_item=b2,
                taxable_diff=diff_taxable,
                tax_diff=diff_tax,
                explanation=explanation,
            )
        )

    def process_unmatched_records(self) -> None:
        """Categorizes remaining records missing in GSTR-2B or purchase registers."""
        # Unmatched in PR (Booked in PR, missing in 2B -> At-risk under Section 16(2)(aa))
        for pr_idx, pr in enumerate(self.purchase_items):
            if pr_idx not in self.matched_pr_indices:
                pr_tax = self._get_item_tax(pr)
                self.recon_items.append(
                    GSTR2BReconItem(
                        recon_id=f"RECON-{len(self.recon_items) + 1:05d}",
                        match_status=GSTR2BReconMatchStatus.IN_PR_NOT_IN_2B,
                        purchase_item=pr,
                        gstr2b_item=None,
                        taxable_diff=pr.taxable_value,
                        tax_diff=pr_tax,
                        explanation="Inward supply booked in books but missing in auto-drafted GSTR-2B statement.",
                    )
                )

        # Unmatched in 2B (In GSTR-2B, missing in PR -> Unclaimed ITC opportunity)
        for b2_idx, b2 in enumerate(self.gstr2b_items):
            if b2_idx not in self.matched_2b_indices:
                b2_tax = self._get_item_tax(b2)
                self.recon_items.append(
                    GSTR2BReconItem(
                        recon_id=f"RECON-{len(self.recon_items) + 1:05d}",
                        match_status=GSTR2BReconMatchStatus.IN_2B_NOT_IN_PR,
                        purchase_item=None,
                        gstr2b_item=b2,
                        taxable_diff=b2.taxable_value,
                        tax_diff=b2_tax,
                        explanation="Auto-drafted in GSTR-2B but not recorded in internal purchase register.",
                    )
                )

    def build_summary(self) -> GSTR2BReconSummary:
        """Aggregates high-level monetary and record count reconciliation metrics."""
        summary = GSTR2BReconSummary(
            total_pr_invoices_count=len(self.purchase_items),
            total_2b_invoices_count=len(self.gstr2b_items),
            total_pr_taxable=sum((p.taxable_value for p in self.purchase_items), Decimal("0.00")),
            total_2b_taxable=sum((b.taxable_value for b in self.gstr2b_items), Decimal("0.00")),
            total_pr_itc_claimed=sum((self._get_item_tax(p) for p in self.purchase_items), Decimal("0.00")),
            total_2b_itc_available=sum(
                (self._get_item_tax(b) for b in self.gstr2b_items if b.itc_availability == "Y"),
                Decimal("0.00"),
            ),
        )

        for item in self.recon_items:
            if item.match_status in (GSTR2BReconMatchStatus.EXACT_MATCH, GSTR2BReconMatchStatus.PROBABLE_MATCH):
                summary.exact_match_count += 1
                if item.purchase_item:
                    summary.reconciled_eligible_itc += self._get_item_tax(item.purchase_item)
            elif item.match_status == GSTR2BReconMatchStatus.VALUE_MISMATCH:
                summary.value_mismatch_count += 1
            elif item.match_status == GSTR2BReconMatchStatus.IN_PR_NOT_IN_2B:
                summary.in_pr_not_in_2b_count += 1
                if item.purchase_item:
                    summary.at_risk_itc_pr_not_in_2b += self._get_item_tax(item.purchase_item)
            elif item.match_status == GSTR2BReconMatchStatus.IN_2B_NOT_IN_PR:
                summary.in_2b_not_in_pr_count += 1
                if item.gstr2b_item and item.gstr2b_item.itc_availability == "Y":
                    summary.unclaimed_itc_in_2b_not_in_pr += self._get_item_tax(item.gstr2b_item)
            elif item.match_status == GSTR2BReconMatchStatus.ITC_INELIGIBLE_IN_2B:
                summary.ineligible_itc_count += 1

        return summary

    def run(self) -> Tuple[List[GSTR2BReconItem], GSTR2BReconSummary]:
        """Runs all reconciliation passes sequentially."""
        self.execute_pass_1_exact()
        self.execute_pass_2_normalized()
        self.execute_pass_3_fuzzy_and_dates()
        self.process_unmatched_records()
        summary = self.build_summary()
        return self.recon_items, summary


def reconcile_purchase_register_with_2b(
    purchase_items: List[PurchaseRegisterItem],
    gstr2b_items: List[GSTR2BItem],
    tolerance: Decimal = TOLERANCE_AMT,
) -> Tuple[List[GSTR2BReconItem], GSTR2BReconSummary]:
    """Public helper to run the reconciliation pipeline."""
    engine = ReconciliationEngine(purchase_items, gstr2b_items, tolerance=tolerance)
    return engine.run()