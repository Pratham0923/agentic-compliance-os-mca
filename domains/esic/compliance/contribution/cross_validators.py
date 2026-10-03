"""Deterministic cross-document validators for ESIC contributions."""

from decimal import Decimal

from domains.esic.compliance.contribution.calculator import (
    calculate_contribution,
)
from domains.esic.compliance.contribution.schema import ContributionContext
from domains.esic.compliance.contribution.validators import ValidationFinding


_DOCUMENT_TYPES = {
    "ESIC_EMPLOYEE_REGISTER",
    "ESIC_MONTHLY_CONTRIBUTION",
    "ESIC_CHALLAN",
    "ESIC_PAYMENT_PROOF",
}


def _text(value) -> str:
    return str(value).strip() if value is not None else ""


def _field_value(document, name):
    field = getattr(document, "extracted_fields", {}).get(name)
    return getattr(field, "value", None)


def _document_values(context, field_name):
    return [
        (document, _field_value(document, field_name))
        for document in (context.documents or ())
        if getattr(document, "document_type", None) in _DOCUMENT_TYPES
    ]


def _validate_context_values(
    context: ContributionContext,
    *,
    field_name: str,
    canonical: str,
    rule_id: str,
    label: str,
    explicit_values: tuple[tuple[str, str | None], ...],
) -> list[ValidationFinding]:
    findings: list[ValidationFinding] = []
    expected = _text(canonical)
    if not expected:
        return [
            ValidationFinding(
                rule_id,
                "REVIEW",
                f"{label} is missing from the assessment context.",
                remediation=f"Provide the verified {label.lower()} and re-run the assessment.",
            )
        ]

    evidence_document_types = {
        "employee register": "ESIC_EMPLOYEE_REGISTER",
        "challan": "ESIC_CHALLAN",
        "payment evidence": "ESIC_PAYMENT_PROOF",
    }
    for evidence_name, raw_value in explicit_values:
        value = _text(raw_value)
        if not value:
            document_type = evidence_document_types.get(evidence_name)
            if document_type and any(
                getattr(document, "document_type", None) == document_type
                for document in (context.documents or ())
            ):
                findings.append(
                    ValidationFinding(
                        rule_id,
                        "REVIEW",
                        f"{label} is missing from {evidence_name}.",
                        remediation=f"Provide the {label.lower()} on {evidence_name}.",
                    )
                )
            continue
        status = "PASS" if value.casefold() == expected.casefold() else "FAIL"
        findings.append(
            ValidationFinding(
                rule_id,
                status,
                (
                    f"{label} matches for {evidence_name}."
                    if status == "PASS"
                    else f"{label} mismatch in {evidence_name}."
                ),
                remediation=(
                    None
                    if status == "PASS"
                    else f"Verify the {label.lower()} in the source documents."
                ),
            )
        )

    for document, raw_value in _document_values(context, field_name):
        document_type = _text(getattr(document, "document_type", None))
        document_id = _text(getattr(document, "document_id", None))
        if raw_value in (None, ""):
            continue
        value = _text(raw_value)
        status = "PASS" if value.casefold() == expected.casefold() else "FAIL"
        findings.append(
            ValidationFinding(
                rule_id,
                status,
                (
                    f"{label} matches in {document_type} evidence."
                    if status == "PASS"
                    else f"{label} mismatch in {document_type} evidence."
                ),
                remediation=(
                    None
                    if status == "PASS"
                    else f"Verify the {label.lower()} in the source documents."
                ),
                evidence={"document_id": document_id} if document_id else None,
            )
        )

    if not findings:
        findings.append(
            ValidationFinding(
                rule_id,
                "REVIEW",
                f"No {label.lower()} value was available to reconcile across evidence.",
                remediation=f"Provide the {label.lower()} on each supporting document.",
            )
        )
    return findings


def validate_employee_register(
    context: ContributionContext,
) -> list[ValidationFinding]:
    """Reconcile the register population with the monthly contribution rows."""

    if not context.employee_register:
        return [
            ValidationFinding(
                "ESIC-CONT-XDOC-001",
                "REVIEW",
                "Employee register evidence is missing or contains no usable IP records.",
                remediation="Provide the employee/IP register for the contribution period.",
            )
        ]
    if not context.employees:
        return [
            ValidationFinding(
                "ESIC-CONT-XDOC-001",
                "REVIEW",
                "Monthly contribution rows are unavailable for register reconciliation.",
                remediation="Provide the monthly contribution statement.",
            )
        ]

    findings: list[ValidationFinding] = []
    register_ips = [
        _text(record.ip_number).upper()
        for record in context.employee_register
        if _text(record.ip_number)
    ]
    contribution_ips = [
        _text(employee.ip_number).upper()
        for employee in context.employees
        if _text(employee.ip_number)
    ]

    if len(register_ips) != len(set(register_ips)):
        findings.append(
            ValidationFinding(
                "ESIC-CONT-XDOC-001",
                "REVIEW",
                "The employee register contains duplicate IP records.",
                remediation="Confirm whether duplicate register rows are explainable before reconciliation.",
            )
        )

    missing_from_contribution = set(register_ips) - set(contribution_ips)
    for ip_number in sorted(missing_from_contribution):
        findings.append(
            ValidationFinding(
                "ESIC-CONT-XDOC-001",
                "FAIL",
                "An IP record in the employee register is missing from monthly contributions.",
                ip_number,
                remediation="Reconcile the registered employee population to the monthly contribution statement.",
            )
        )

    missing_from_register = set(contribution_ips) - set(register_ips)
    for ip_number in sorted(missing_from_register):
        findings.append(
            ValidationFinding(
                "ESIC-CONT-XDOC-002",
                "REVIEW",
                "A contribution IP record is absent from the employee register.",
                ip_number,
                remediation="Verify the employee's registration and the completeness of the employee register.",
            )
        )

    if not findings:
        findings.append(
            ValidationFinding(
                "ESIC-CONT-XDOC-001",
                "PASS",
                "Employee register and contribution rows contain matching IP records.",
            )
        )
    return findings


def validate_employee_details(
    context: ContributionContext,
) -> list[ValidationFinding]:
    """Compare wages and attendance by IP without using names as identity keys."""

    findings: list[ValidationFinding] = []
    register_by_ip = {}
    for record in context.employee_register:
        ip_number = _text(record.ip_number).upper()
        if ip_number and ip_number not in register_by_ip:
            register_by_ip[ip_number] = record

    for employee in context.employees:
        ip_number = _text(employee.ip_number).upper()
        record = register_by_ip.get(ip_number)
        if record is None:
            continue
        if employee.wage is not None and record.wage is not None and employee.wage != record.wage:
            findings.append(
                ValidationFinding(
                    "ESIC-CONT-XDOC-003",
                    "REVIEW",
                    "Contribution wage differs from the employee register.",
                    employee.ip_number,
                    remediation="Verify the contribution wage against payroll and register records.",
                )
            )
        if (
            employee.days_worked is not None
            and record.days_worked is not None
            and employee.days_worked != record.days_worked
        ):
            findings.append(
                ValidationFinding(
                    "ESIC-CONT-XDOC-004",
                    "REVIEW",
                    "Days worked differs from the employee register.",
                    employee.ip_number,
                    remediation="Verify attendance and resolve the difference between source records.",
                )
            )

    if not findings:
        findings.append(
            ValidationFinding(
                "ESIC-CONT-XDOC-003",
                "PASS",
                "Available wage and attendance details are consistent across employee records.",
            )
        )
    return findings


def validate_employer_code(
    context: ContributionContext,
) -> list[ValidationFinding]:
    """Validate employer identity across register, contribution, challan, and payment."""

    explicit_values = (
        ("employee register", context.employee_register_employer_code),
        ("challan", context.challan_employer_code),
        ("payment evidence", context.payment_employer_code),
    )
    findings = _validate_context_values(
        context,
        field_name="employer_code",
        canonical=context.employer_code,
        rule_id="ESIC-CONT-XDOC-005",
        label="Employer code",
        explicit_values=explicit_values,
    )
    expected = _text(context.employer_code).casefold()
    for employee in context.employees:
        value = _text(employee.employer_code)
        if value and expected and value.casefold() != expected:
            findings.append(
                ValidationFinding(
                    "ESIC-CONT-XDOC-005",
                    "FAIL",
                    "Employer code mismatch in a monthly employee record.",
                    employee.ip_number or None,
                    remediation="Verify the employer code in the monthly contribution source.",
                )
            )
    for employee in context.employee_register:
        value = _text(employee.employer_code)
        if value and expected and value.casefold() != expected:
            findings.append(
                ValidationFinding(
                    "ESIC-CONT-XDOC-005",
                    "FAIL",
                    "Employer code mismatch in an employee-register record.",
                    remediation="Verify the employer code in the employee register.",
                )
            )
    return findings


def validate_contribution_month(
    context: ContributionContext,
) -> list[ValidationFinding]:
    """Reconcile the contribution period on all documents and rows."""

    findings = _validate_context_values(
        context,
        field_name="contribution_month",
        canonical=context.contribution_month,
        rule_id="ESIC-CONT-XDOC-006",
        label="Contribution month",
        explicit_values=(
            ("challan", context.challan_contribution_month),
            ("payment evidence", context.payment_contribution_month),
        ),
    )
    expected = _text(context.contribution_month)
    for row in (*context.employees, *context.employee_register):
        value = _text(row.contribution_month)
        if value and expected and value != expected:
            findings.append(
                ValidationFinding(
                    "ESIC-CONT-XDOC-006",
                    "FAIL",
                    "Contribution month mismatch in an employee record.",
                    getattr(row, "ip_number", None) or None,
                    remediation="Verify that all employee records belong to the selected contribution month.",
                )
            )
    return findings


def _expected_contribution_total(context: ContributionContext) -> Decimal | None:
    if not context.employees:
        return None
    total = Decimal("0.00")
    try:
        for employee in context.employees:
            calculation = calculate_contribution(employee, context.contribution_month)
            total += calculation.total_contribution_expected
    except ValueError:
        return None
    return total.quantize(Decimal("0.01"))


def validate_challan(
    context: ContributionContext,
) -> list[ValidationFinding]:
    """Reconcile deterministic contribution amounts with the challan."""

    if not context.challan_number:
        return [
            ValidationFinding(
                "ESIC-CONT-CHALLAN-001",
                "REVIEW",
                "ESIC challan number is missing.",
                remediation="Provide the challan associated with this contribution period.",
            )
        ]
    if context.challan_amount is None:
        return [
            ValidationFinding(
                "ESIC-CONT-CHALLAN-002",
                "REVIEW",
                "ESIC challan amount is missing.",
                remediation="Provide the challan amount so it can be reconciled.",
            )
        ]
    if not isinstance(context.challan_amount, Decimal) or not context.challan_amount.is_finite():
        return [
            ValidationFinding(
                "ESIC-CONT-CHALLAN-002",
                "FAIL",
                "ESIC challan amount must be a finite number.",
                remediation="Correct the challan amount from the source document.",
            )
        ]
    if context.challan_amount < 0:
        return [
            ValidationFinding(
                "ESIC-CONT-CHALLAN-002",
                "FAIL",
                "ESIC challan amount cannot be negative.",
                remediation="Correct the challan amount from the source document.",
            )
        ]

    expected_total = _expected_contribution_total(context)
    actual = context.challan_amount.quantize(Decimal("0.01"))
    if expected_total is None:
        return [
            ValidationFinding(
                "ESIC-CONT-CHALLAN-003",
                "REVIEW",
                "The challan cannot be reconciled because expected contribution could not be calculated.",
                source_ids=("ESIC-CONTRIBUTION-RATES",),
                remediation="Resolve employee-row issues and verify the applicable contribution rule.",
            )
        ]
    matches = actual == expected_total
    return [
        ValidationFinding(
            "ESIC-CONT-CHALLAN-003",
            "PASS" if matches else "FAIL",
            (
                f"Calculated contribution matches challan amount: ₹{actual}."
                if matches
                else f"Calculated contribution ₹{expected_total} does not match challan amount ₹{actual}."
            ),
            source_ids=("ESIC-CONTRIBUTION-RATES",),
            remediation=None if matches else "Reconcile calculated employee records with the ESIC challan.",
        )
    ]


def validate_payment(
    context: ContributionContext,
) -> list[ValidationFinding]:
    """Reconcile payment status, reference, amount, and challan identity."""

    findings: list[ValidationFinding] = []
    status = _text(
        context.payment_status or context.challan_payment_status
    ).upper()
    if status in {"FAILED", "UNPAID", "DECLINED", "CANCELLED"}:
        findings.append(
            ValidationFinding(
                "ESIC-CONT-PAYMENT-001",
                "FAIL",
                "Payment evidence indicates that the challan was not paid successfully.",
                remediation="Complete payment through the official ESIC channel and retain the successful receipt.",
            )
        )
    elif status in {"PENDING", "PROCESSING"}:
        findings.append(
            ValidationFinding(
                "ESIC-CONT-PAYMENT-001",
                "REVIEW",
                "Payment status is pending and does not establish successful payment.",
                remediation="Verify final payment status and attach successful payment evidence.",
            )
        )
    elif status and status not in {"PAID", "SUCCESS", "SUCCESSFUL", "COMPLETED"}:
        findings.append(
            ValidationFinding(
                "ESIC-CONT-PAYMENT-001",
                "REVIEW",
                "Payment status is not recognized as a completed payment.",
                remediation="Verify the payment status against the official receipt or ESIC portal.",
            )
        )

    if not context.payment_reference:
        findings.append(
            ValidationFinding(
                "ESIC-CONT-PAYMENT-002",
                "REVIEW",
                "Payment reference is missing.",
                remediation="Provide the transaction or payment reference from the receipt.",
            )
        )

    if context.payment_challan_number and context.challan_number:
        matches_challan = (
            _text(context.payment_challan_number).casefold()
            == _text(context.challan_number).casefold()
        )
        findings.append(
            ValidationFinding(
                "ESIC-CONT-PAYMENT-003",
                "PASS" if matches_challan else "FAIL",
                (
                    "Payment evidence references the assessment challan."
                    if matches_challan
                    else "Payment evidence references a different challan."
                ),
                remediation=None if matches_challan else "Verify that the payment receipt belongs to this challan.",
            )
        )
    elif context.payment_reference:
        findings.append(
            ValidationFinding(
                "ESIC-CONT-PAYMENT-003",
                "REVIEW",
                "Payment evidence could not be linked to the challan number.",
                remediation="Provide the challan number on the payment proof or verify the reference manually.",
            )
        )

    if context.payment_amount is None:
        findings.append(
            ValidationFinding(
                "ESIC-CONT-PAYMENT-004",
                "REVIEW",
                "Payment amount is missing.",
                remediation="Provide the amount paid from the payment receipt.",
            )
        )
        return findings
    if not isinstance(context.payment_amount, Decimal) or not context.payment_amount.is_finite():
        findings.append(
            ValidationFinding(
                "ESIC-CONT-PAYMENT-004",
                "FAIL",
                "Payment amount must be a finite number.",
                remediation="Correct the payment amount from the source receipt.",
            )
        )
        return findings
    if context.payment_amount < 0:
        findings.append(
            ValidationFinding(
                "ESIC-CONT-PAYMENT-004",
                "FAIL",
                "Payment amount cannot be negative.",
                remediation="Correct the payment amount from the source receipt.",
            )
        )
        return findings
    if context.challan_amount is None:
        findings.append(
            ValidationFinding(
                "ESIC-CONT-PAYMENT-005",
                "REVIEW",
                "Cannot reconcile payment because challan amount is missing.",
                remediation="Provide challan evidence and re-run the assessment.",
            )
        )
        return findings
    amount_matches = (
        context.payment_amount.quantize(Decimal("0.01"))
        == context.challan_amount.quantize(Decimal("0.01"))
    )
    findings.append(
        ValidationFinding(
            "ESIC-CONT-PAYMENT-005",
            "PASS" if amount_matches else "FAIL",
            (
                "Payment amount matches challan amount."
                if amount_matches
                else "Payment amount does not match challan amount."
            ),
            remediation=None if amount_matches else "Reconcile the payment receipt with the challan.",
        )
    )
    return findings


def validate_cross_documents(
    context: ContributionContext,
) -> list[ValidationFinding]:
    """Run all deterministic ESIC cross-document reconciliations."""

    findings: list[ValidationFinding] = []
    findings.extend(validate_employee_register(context))
    findings.extend(validate_employee_details(context))
    findings.extend(validate_employer_code(context))
    findings.extend(validate_contribution_month(context))
    findings.extend(validate_challan(context))
    findings.extend(validate_payment(context))
    return findings
