"""
domains/gst/evidence/reconciliation.py

Unified cross-source reconciliation abstraction layer for GST compliance modules.
Provides standardized matching passes, variance metrics, threshold calculations,
and discrepancy classification shared across:
- Inward ITC reconciliation (GSTR-2B vs Purchase Register)
- Outward liability reconciliation (GSTR-1 / IFF vs GSTR-3B)
- Multi-document ledger reconciliation (ERP Purchase/Sales Registers vs Portal JSON extractions)
"""

from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum
from typing import Any, Callable, Dict, Generic, List, Optional, Set, Tuple, TypeVar

from domains.gst.evidence.normalization import (
    clean_gst_doc_number,
    parse_gst_date,
    parse_gst_monetary_value,
)

T = TypeVar("T")
U = TypeVar("U")

DEFAULT_TOLERANCE = Decimal("1.00")
DEFAULT_DATE_WINDOW_DAYS = 30


class MatchTier(str, Enum):
    """Hierarchy of deterministic and heuristic matching passes."""

    EXACT = "EXACT"                # Exact GSTIN + Clean Document No + Doc Type
    NORMALIZED = "NORMALIZED"      # Exact GSTIN + Normalization (stripped symbols/leading zeros)
    FUZZY_WINDOW = "FUZZY_WINDOW"  # Levenshtein distance <= 2 within date window (+/- 30 days)
    UNMATCHED = "UNMATCHED"        # Item exists in one register only
    TIER_1_EXACT = "EXACT"
    TIER_2_NORMALIZED = "NORMALIZED"
    TIER_3_FUZZY = "FUZZY_WINDOW"


class ReconciliationOutcome(str, Enum):
    """Final reconciliation evaluation status for aligned pairs."""

    MATCHED = "MATCHED"                            # Completely aligned within tolerances
    TAX_MISMATCH = "TAX_MISMATCH"                  # Taxable value or tax head variance exceeds tolerance
    INELIGIBLE = "INELIGIBLE"                      # Blocked, time-barred, or restricted by statutory flags
    UNFILED_SUPPLIER = "UNFILED_SUPPLIER"          # Counterparty return unsubmitted/unfiled
    SINGLE_SIDED_SOURCE_A = "SINGLE_SIDED_SOURCE_A" # Present in A, missing in B
    SINGLE_SIDED_SOURCE_B = "SINGLE_SIDED_SOURCE_B" # Present in B, missing in A
    EXACT_MATCH = "MATCHED"
    NORMALIZED_MATCH = "MATCHED"
    FUZZY_MATCH = "MATCHED"


@dataclass
class ReconciledPair(Generic[T, U]):
    """Encapsulates a paired match or orphan record across two comparative sources."""

    pair_id: str
    match_tier: MatchTier
    outcome: ReconciliationOutcome
    item_a: Optional[T] = None
    item_b: Optional[U] = None
    taxable_diff: Decimal = Decimal("0.00")
    tax_diff: Decimal = Decimal("0.00")
    explanation: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def tier(self) -> MatchTier:
        return self.match_tier


@dataclass
class VarianceMetrics:
    """Summary differential metrics between Source A (e.g. PR / GSTR-1) and Source B (e.g. 2B / 3B)."""

    total_records_a: int = 0
    total_records_b: int = 0
    exact_matches_count: int = 0
    normalized_matches_count: int = 0
    fuzzy_matches_count: int = 0
    unmatched_a_count: int = 0
    unmatched_b_count: int = 0

    total_taxable_a: Decimal = Decimal("0.00")
    total_taxable_b: Decimal = Decimal("0.00")
    taxable_variance: Decimal = Decimal("0.00")  # A - B

    total_tax_a: Decimal = Decimal("0.00")
    total_tax_b: Decimal = Decimal("0.00")
    tax_variance: Decimal = Decimal("0.00")      # A - B
    tax_variance_percentage: Decimal = Decimal("0.00")


def compute_levenshtein_distance(s1: str, s2: str) -> int:
    """Dynamic programming implementation of Levenshtein string distance."""
    if len(s1) < len(s2):
        return compute_levenshtein_distance(s2, s1)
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


class GenericReconciliationPipeline(Generic[T, U]):
    """
    Modular, deterministic cross-register reconciliation pipeline.
    Executes tiered matching and applies evaluation predicates to identify variances.
    """

    def __init__(
        self,
        items_a: List[T],
        items_b: List[U],
        key_extractor_a: Callable[[T], Tuple[str, str, str]],  # (Party ID, Doc No, Doc Type)
        key_extractor_b: Callable[[U], Tuple[str, str, str]],
        date_extractor_a: Optional[Callable[[T], Any]] = None,
        date_extractor_b: Optional[Callable[[U], Any]] = None,
        taxable_extractor_a: Optional[Callable[[T], Decimal]] = None,
        taxable_extractor_b: Optional[Callable[[U], Decimal]] = None,
        tax_extractor_a: Optional[Callable[[T], Decimal]] = None,
        tax_extractor_b: Optional[Callable[[U], Decimal]] = None,
        tolerance: Decimal = DEFAULT_TOLERANCE,
    ):
        self.items_a = items_a
        self.items_b = items_b
        self.key_a = key_extractor_a
        self.key_b = key_extractor_b
        self.date_a = date_extractor_a
        self.date_b = date_extractor_b
        self.taxable_a = taxable_extractor_a or (lambda _: Decimal("0.00"))
        self.taxable_b = taxable_extractor_b or (lambda _: Decimal("0.00"))
        self.tax_a = tax_extractor_a or (lambda _: Decimal("0.00"))
        self.tax_b = tax_extractor_b or (lambda _: Decimal("0.00"))
        self.tolerance = tolerance

        self.matched_a_indices: Set[int] = set()
        self.matched_b_indices: Set[int] = set()
        self.pairs: List[ReconciledPair[T, U]] = []

    def _match_exact(self) -> None:
        """Pass 1: Exact raw document key matching."""
        lookup_b: Dict[Tuple[str, str, str], int] = {}
        for idx, item in enumerate(self.items_b):
            if idx in self.matched_b_indices:
                continue
            party, doc_no, doc_type = self.key_b(item)
            key = (party.strip().upper(), doc_no.strip().upper(), doc_type.strip().upper())
            if key not in lookup_b:
                lookup_b[key] = idx

        for idx, item in enumerate(self.items_a):
            if idx in self.matched_a_indices:
                continue
            party, doc_no, doc_type = self.key_a(item)
            key = (party.strip().upper(), doc_no.strip().upper(), doc_type.strip().upper())
            if key in lookup_b:
                b_idx = lookup_b[key]
                self._record_match(idx, b_idx, MatchTier.EXACT)
                del lookup_b[key]

    def _match_normalized(self) -> None:
        """Pass 2: Sanitized/normalized document number matching."""
        lookup_b: Dict[Tuple[str, str, str], int] = {}
        for idx, item in enumerate(self.items_b):
            if idx in self.matched_b_indices:
                continue
            party, doc_no, doc_type = self.key_b(item)
            norm_doc = clean_gst_doc_number(doc_no)
            if not norm_doc:
                continue
            key = (party.strip().upper(), norm_doc, doc_type.strip().upper())
            if key not in lookup_b:
                lookup_b[key] = idx

        for idx, item in enumerate(self.items_a):
            if idx in self.matched_a_indices:
                continue
            party, doc_no, doc_type = self.key_a(item)
            norm_doc = clean_gst_doc_number(doc_no)
            if not norm_doc:
                continue
            key = (party.strip().upper(), norm_doc, doc_type.strip().upper())
            if key in lookup_b:
                b_idx = lookup_b[key]
                self._record_match(idx, b_idx, MatchTier.NORMALIZED)
                del lookup_b[key]

    def _match_fuzzy(self) -> None:
        """Pass 3: Levenshtein distance <= 2 with date proximity window."""
        if not self.date_a or not self.date_b:
            return

        for idx_a, item_a in enumerate(self.items_a):
            if idx_a in self.matched_a_indices:
                continue

            party_a, doc_a, type_a = self.key_a(item_a)
            norm_doc_a = clean_gst_doc_number(doc_a)
            raw_date_a = parse_gst_date(self.date_a(item_a))
            if not norm_doc_a or not raw_date_a:
                continue

            best_b_idx: Optional[int] = None
            min_dist = 3

            for idx_b, item_b in enumerate(self.items_b):
                if idx_b in self.matched_b_indices:
                    continue

                party_b, doc_b, type_b = self.key_b(item_b)
                if party_a.strip().upper() != party_b.strip().upper():
                    continue
                if type_a.strip().upper() != type_b.strip().upper():
                    continue

                raw_date_b = parse_gst_date(self.date_b(item_b))
                if raw_date_b and abs((raw_date_a - raw_date_b).days) > DEFAULT_DATE_WINDOW_DAYS:
                    continue

                norm_doc_b = clean_gst_doc_number(doc_b)
                dist = compute_levenshtein_distance(norm_doc_a, norm_doc_b)
                if dist < min_dist:
                    min_dist = dist
                    best_b_idx = idx_b

            if best_b_idx is not None:
                self._record_match(idx_a, best_b_idx, MatchTier.FUZZY_WINDOW)

    def _record_match(self, idx_a: int, idx_b: int, tier: MatchTier) -> None:
        """Records a bilateral match and calculates variance differences."""
        self.matched_a_indices.add(idx_a)
        self.matched_b_indices.add(idx_b)

        item_a = self.items_a[idx_a]
        item_b = self.items_b[idx_b]

        tx_a = self.taxable_a(item_a)
        tx_b = self.taxable_b(item_b)
        tax_a = self.tax_a(item_a)
        tax_b = self.tax_b(item_b)

        diff_tx = abs(tx_a - tx_b)
        diff_tax = abs(tax_a - tax_b)

        if diff_tx <= self.tolerance and diff_tax <= self.tolerance:
            outcome = ReconciliationOutcome.MATCHED
            exp = f"Values aligned within ₹{self.tolerance:.2f} tolerance."
        else:
            outcome = ReconciliationOutcome.TAX_MISMATCH
            exp = f"Value variance: Taxable diff = ₹{diff_tx:.2f}, Tax diff = ₹{diff_tax:.2f}."

        self.pairs.append(
            ReconciledPair(
                pair_id=f"REC-PAIR-{len(self.pairs) + 1:05d}",
                match_tier=tier,
                outcome=outcome,
                item_a=item_a,
                item_b=item_b,
                taxable_diff=diff_tx,
                tax_diff=diff_tax,
                explanation=exp,
            )
        )

    def _process_orphans(self) -> None:
        """Processes records that exist only in Source A or Source B."""
        for idx_a, item_a in enumerate(self.items_a):
            if idx_a not in self.matched_a_indices:
                self.pairs.append(
                    ReconciledPair(
                        pair_id=f"REC-ORPHAN-A-{len(self.pairs) + 1:05d}",
                        match_tier=MatchTier.UNMATCHED,
                        outcome=ReconciliationOutcome.SINGLE_SIDED_SOURCE_A,
                        item_a=item_a,
                        item_b=None,
                        taxable_diff=self.taxable_a(item_a),
                        tax_diff=self.tax_a(item_a),
                        explanation="Record present in Source A only.",
                    )
                )

        for idx_b, item_b in enumerate(self.items_b):
            if idx_b not in self.matched_b_indices:
                self.pairs.append(
                    ReconciledPair(
                        pair_id=f"REC-ORPHAN-B-{len(self.pairs) + 1:05d}",
                        match_tier=MatchTier.UNMATCHED,
                        outcome=ReconciliationOutcome.SINGLE_SIDED_SOURCE_B,
                        item_a=None,
                        item_b=item_b,
                        taxable_diff=self.taxable_b(item_b),
                        tax_diff=self.tax_b(item_b),
                        explanation="Record present in Source B only.",
                    )
                )

    def compute_metrics(self) -> VarianceMetrics:
        """Aggregates variance and match metrics across all evaluated pairs."""
        total_tx_a = sum((self.taxable_a(it) for it in self.items_a), Decimal("0.00"))
        total_tx_b = sum((self.taxable_b(it) for it in self.items_b), Decimal("0.00"))
        total_tax_a = sum((self.tax_a(it) for it in self.items_a), Decimal("0.00"))
        total_tax_b = sum((self.tax_b(it) for it in self.items_b), Decimal("0.00"))

        tax_diff = total_tax_a - total_tax_b
        pct = Decimal("0.00")
        if total_tax_a > Decimal("0.00"):
            pct = ((tax_diff / total_tax_a) * Decimal("100.00")).quantize(Decimal("0.01"))

        metrics = VarianceMetrics(
            total_records_a=len(self.items_a),
            total_records_b=len(self.items_b),
            total_taxable_a=total_tx_a,
            total_taxable_b=total_tx_b,
            taxable_variance=total_tx_a - total_tx_b,
            total_tax_a=total_tax_a,
            total_tax_b=total_tax_b,
            tax_variance=tax_diff,
            tax_variance_percentage=pct,
        )

        for pair in self.pairs:
            if pair.match_tier == MatchTier.EXACT:
                metrics.exact_matches_count += 1
            elif pair.match_tier == MatchTier.NORMALIZED:
                metrics.normalized_matches_count += 1
            elif pair.match_tier == MatchTier.FUZZY_WINDOW:
                metrics.fuzzy_matches_count += 1
            elif pair.outcome == ReconciliationOutcome.SINGLE_SIDED_SOURCE_A:
                metrics.unmatched_a_count += 1
            elif pair.outcome == ReconciliationOutcome.SINGLE_SIDED_SOURCE_B:
                metrics.unmatched_b_count += 1

        return metrics

    def execute(self) -> Tuple[List[ReconciledPair[T, U]], VarianceMetrics]:
        """Runs all multi-pass reconciliation stages sequentially."""
        self._match_exact()
        self._match_normalized()
        self._match_fuzzy()
        self._process_orphans()
        metrics = self.compute_metrics()
        return self.pairs, metrics