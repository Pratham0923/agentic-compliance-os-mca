"""
domains/gst/compliance/gstr1_3b_recon/reconciliation.py

Deterministic outward liability reconciliation engine between Form GSTR-1 / IFF and Form GSTR-3B.
Executes multi-tier outward tax variance calculations, checks individual head parity (IGST, CGST, SGST, Cess),
and evaluates Rule 88C statutory thresholds for system-generated Form GST DRC-01B notices.
"""

from decimal import Decimal
from typing import Dict, List, Optional, Tuple

from domains.gst.compliance.gstr1_3b_recon.schema import (
    GSTR1OutwardDetails,
    GSTR1To3BTableVariance,
    GSTR1To3BVarianceSummary,
    GSTR3BOutwardDetails,
    TaxBreakupValues,
)

# Rule 88C of the CGST Rules: Part A of Form GST DRC-01B is generated when
# liability in GSTR-1/IFF exceeds GSTR-3B by more than ₹25,00,000 AND 20%.
DRC_01B_MONETARY_LIMIT = Decimal("2500000.00")
DRC_01B_PERCENT_LIMIT = Decimal("20.00")
TOLERANCE_AMT = Decimal("1.00")


def compute_tax_head_variance(
    head_name: str,
    gstr1_amount: Decimal,
    gstr3b_amount: Decimal,
    tolerance: Decimal = TOLERANCE_AMT,
) -> GSTR1To3BTableVariance:
    """
    Computes absolute and percentage variance for an individual tax head.
    Determines if excess liability is declared in GSTR-1 over GSTR-3B.
    """
    diff = gstr1_amount - gstr3b_amount
    pct = Decimal("0.00")

    if gstr1_amount > Decimal("0.00"):
        pct = ((diff / gstr1_amount) * Decimal("100.00")).quantize(Decimal("0.01"))
    elif gstr3b_amount > Decimal("0.00"):
        pct = Decimal("-100.00")

    is_excess = diff > tolerance

    return GSTR1To3BTableVariance(
        head_name=head_name,
        gstr1_amount=gstr1_amount,
        gstr3b_amount=gstr3b_amount,
        variance=diff,
        variance_percentage=pct,
        is_excess_liability_in_gstr1=is_excess,
    )


class OutwardLiabilityReconciliationEngine:
    """
    Executes table-level and consolidated outward tax liability reconciliation
    between Form GSTR-1 (invoices, advances, credit/debit notes) and Form GSTR-3B Table 3.1.
    """

    def __init__(
        self,
        gstr1_outward: GSTR1OutwardDetails,
        gstr3b_outward: GSTR3BOutwardDetails,
        tolerance: Decimal = TOLERANCE_AMT,
    ):
        self.gstr1_outward = gstr1_outward
        self.gstr3b_outward = gstr3b_outward
        self.tolerance = tolerance

    def reconcile_heads(
        self,
        g1_net: TaxBreakupValues,
        g3b_total: TaxBreakupValues,
    ) -> Dict[str, GSTR1To3BTableVariance]:
        """Calculates variance across all individual tax components."""
        return {
            "IGST": compute_tax_head_variance(
                "IGST", g1_net.igst, g3b_total.igst, self.tolerance
            ),
            "CGST": compute_tax_head_variance(
                "CGST", g1_net.cgst, g3b_total.cgst, self.tolerance
            ),
            "SGST": compute_tax_head_variance(
                "SGST", g1_net.sgst, g3b_total.sgst, self.tolerance
            ),
            "CESS": compute_tax_head_variance(
                "CESS", g1_net.cess, g3b_total.cess, self.tolerance
            ),
        }

    def evaluate_drc_01b_rule_88c(
        self,
        net_tax_diff: Decimal,
        diff_percentage: Decimal,
    ) -> Tuple[bool, List[str]]:
        """
        Evaluates Rule 88C statutory criteria for automated DRC-01B notice generation:
        1. Differential tax liability (GSTR-1 minus GSTR-3B) > ₹25 Lakhs
        2. Percentage differential > 20%
        """
        triggers: List[str] = []
        is_triggered = False

        if (
            net_tax_diff > DRC_01B_MONETARY_LIMIT
            and diff_percentage > DRC_01B_PERCENT_LIMIT
        ):
            is_triggered = True
            triggers.append(
                f"Rule 88C threshold breached: Unpaid liability of ₹{net_tax_diff:,.2f} "
                f"({diff_percentage:.2f}%) exceeds statutory limits (₹25,00,000 and 20%). "
                "Automated notice Form GST DRC-01B Part A is mandated."
            )
        elif net_tax_diff > DRC_01B_MONETARY_LIMIT:
            triggers.append(
                f"Monetary variance exceeds ₹25,00,000 (₹{net_tax_diff:,.2f}), "
                f"but percentage variance ({diff_percentage:.2f}%) is below 20% threshold."
            )
        elif diff_percentage > DRC_01B_PERCENT_LIMIT and net_tax_diff > self.tolerance:
            triggers.append(
                f"Percentage variance ({diff_percentage:.2f}%) exceeds 20%, "
                f"but monetary variance (₹{net_tax_diff:,.2f}) is below ₹25,00,000 threshold."
            )

        return is_triggered, triggers

    def run(self) -> GSTR1To3BVarianceSummary:
        """Executes full outward reconciliation pipeline."""
        g1_net = self.gstr1_outward.net_taxable_outward()
        g3b_total = self.gstr3b_outward.total_taxable_outward()

        head_variances = self.reconcile_heads(g1_net, g3b_total)

        g1_tax = g1_net.total_tax
        g3b_tax = g3b_total.total_tax
        net_tax_var = g1_tax - g3b_tax
        net_taxable_var = g1_net.taxable_value - g3b_total.taxable_value

        pct = Decimal("0.00")
        if g1_tax > Decimal("0.00"):
            pct = ((net_tax_var / g1_tax) * Decimal("100.00")).quantize(Decimal("0.01"))

        drc_triggered, drc_reasons = self.evaluate_drc_01b_rule_88c(net_tax_var, pct)

        return GSTR1To3BVarianceSummary(
            gstr1_total_tax=g1_tax,
            gstr3b_total_tax=g3b_tax,
            net_tax_variance=net_tax_var,
            variance_percentage=pct,
            gstr1_taxable_total=g1_net.taxable_value,
            gstr3b_taxable_total=g3b_total.taxable_value,
            net_taxable_variance=net_taxable_var,
            igst_variance=head_variances["IGST"],
            cgst_variance=head_variances["CGST"],
            sgst_variance=head_variances["SGST"],
            cess_variance=head_variances["CESS"],
            drc_01b_triggered=drc_triggered,
            drc_01b_reasons=drc_reasons,
        )


def reconcile_gstr1_with_gstr3b(
    gstr1_outward: GSTR1OutwardDetails,
    gstr3b_outward: GSTR3BOutwardDetails,
    tolerance: Decimal = TOLERANCE_AMT,
) -> GSTR1To3BVarianceSummary:
    """Public helper function to execute GSTR-1 vs GSTR-3B outward liability reconciliation."""
    engine = OutwardLiabilityReconciliationEngine(
        gstr1_outward, gstr3b_outward, tolerance=tolerance
    )
    return engine.run()