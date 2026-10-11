"""Cross-check independent structured records; never infer statutory amounts."""
from decimal import Decimal
from .rules.common import normalize_identifier, normalize_pan, normalize_uan, numbers_equal
from .validation import issue


def reconcile(module, context, evidence):
    findings = []
    def conflict(code, message):
        findings.append(issue(module, code, message))
    def missing(code, message):
        findings.append(issue(module, code, message, outcome="REVIEW"))
    sections = [context] + [evidence.get(k, {}) for k in ("registration", "form5a", "ecr", "contribution")]
    for key, normal in (("establishment_code", normalize_identifier), ("pan", normalize_pan)):
        values = {normal(row[key]) for row in sections if row.get(key)}
        if len(values) > 1:
            conflict("CROSS_IDENTITY", "Establishment identity conflicts across supplied records.")
    periods = {context.get("assessment_period")} | {row.get("period") for row in sections}
    periods.discard(None)
    periods.discard("")
    if len(periods) > 1:
        conflict("CROSS_PERIOD", "Wage periods conflict across supplied records.")
    if not context.get("establishment_code") or not context.get("assessment_period"):
        missing("CONTEXT_UNVERIFIED", "Establishment identity and assessment period require confirmation.")

    rows = evidence.get("ecr", {}).get("rows", [])
    members = evidence.get("uan_records", [])
    if module in {"EPFO.UAN", "EPFO.ECR", "EPFO.CONTRIBUTION"}:
        if not rows or not members:
            missing("MEMBER_RECON_INCOMPLETE", "ECR rows and member records are needed for reconciliation.")
        else:
            master = {normalize_uan(r.get("uan")): r for r in members}
            filed = {normalize_uan(r.get("uan")): r for r in rows}
            if set(master) != set(filed):
                missing("MEMBER_SET_MISMATCH", "Member and ECR populations differ; verify period eligibility.")
            for uan in master.keys() & filed.keys():
                for key in ("employee_name", "establishment_code", "member_id"):
                    a, b = master[uan].get(key), filed[uan].get(key)
                    if a and b and normalize_identifier(a) != normalize_identifier(b):
                        conflict("MEMBER_IDENTITY", "A member identity differs between ECR and member records.")
            for row in rows + members:
                code = row.get("establishment_code")
                if code and context.get("establishment_code") and normalize_identifier(code) != normalize_identifier(context["establishment_code"]):
                    conflict("MEMBER_ESTABLISHMENT", "A member row belongs to a different establishment.")

    if module in {"EPFO.ECR", "EPFO.CONTRIBUTION"}:
        contribution = evidence.get("contribution", {})
        if rows and all(r.get("employee_share") is not None and r.get("employer_share") is not None for r in rows):
            employee = sum((Decimal(str(r["employee_share"])) for r in rows), Decimal(0))
            employer = sum((Decimal(str(r["employer_share"])) for r in rows), Decimal(0))
            for key, expected in (("employee_total", employee), ("employer_total", employer), ("ecr_total", employee + employer)):
                if contribution.get(key) is None:
                    missing("TOTAL_RECON_INCOMPLETE", "Contribution totals are required to reconcile ECR rows.")
                elif not numbers_equal(contribution[key], expected):
                    conflict("ECR_TOTAL_MISMATCH", "Contribution totals do not match ECR member-row totals.")
            for key, expected in (("total_employee_share", employee), ("total_employer_share", employer), ("total_contribution", employee + employer)):
                declared = evidence.get("ecr", {}).get(key)
                if declared is not None and not numbers_equal(declared, expected):
                    conflict("DECLARED_TOTAL_MISMATCH", "Declared ECR total differs from its rows.")
            declared_wages = evidence.get("ecr", {}).get("total_wages")
            if declared_wages is not None and all(r.get("wages") is not None for r in rows):
                wages = sum((Decimal(str(r["wages"])) for r in rows), Decimal(0))
                if not numbers_equal(declared_wages, wages):
                    conflict("DECLARED_TOTAL_MISMATCH", "Declared ECR wages differ from member-row wages.")
        else:
            missing("TOTAL_RECON_INCOMPLETE", "Complete ECR contribution rows are needed for reconciliation.")
        challan, payment = evidence.get("challan"), evidence.get("payment")
        if not isinstance(challan, dict) or not isinstance(payment, dict):
            missing("PAYMENT_LINK_UNVERIFIED", "Independent challan and payment records are needed to verify payment linkage.")
        else:
            for key in ("trrn", "establishment_code", "period"):
                values = [contribution.get(key), challan.get(key), payment.get(key)]
                if not all(isinstance(v, str) and v.strip() for v in values):
                    missing("PAYMENT_LINK_INCOMPLETE", "Payment reference, establishment and period must be present in each record.")
                elif len({normalize_identifier(v) for v in values}) > 1:
                    conflict("PAYMENT_LINK_MISMATCH", "Payment reference, establishment or period differs across records.")
            for record, key in ((challan, "challan_amount"), (payment, "paid_amount")):
                if record.get(key) is None or contribution.get(key) is None:
                    missing("PAYMENT_AMOUNT_UNVERIFIED", "Independent payment amounts are required.")
                elif not numbers_equal(record[key], contribution[key]):
                    conflict("PAYMENT_AMOUNT_MISMATCH", "Independent payment amount differs from contribution data.")
            if str(payment.get("payment_status", "")).upper() != "PAID":
                missing("PAYMENT_STATUS_UNVERIFIED", "Payment settlement is not confirmed by the supplied record.")
    return findings
