"""Map extracted ESIC evidence into deterministic compliance context."""

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Mapping, Optional, Sequence

from core.models import DocumentRecord
from domains.esic.compliance.contribution.schema import (
    ContributionContext,
    ESICEmployee,
    ESICEmployeeRegisterRecord,
)


def _value(document: Optional[DocumentRecord], field_name: str):
    if document is None:
        return None
    field = document.extracted_fields.get(field_name)
    return getattr(field, "value", None)


def _decimal(value) -> Optional[Decimal]:
    if value is None or isinstance(value, bool):
        return None
    try:
        result = value if isinstance(value, Decimal) else Decimal(
            str(value).replace(",", "").replace("₹", "").strip()
        )
    except (InvalidOperation, ValueError, TypeError):
        return None
    return result if result.is_finite() else None


def _integer(value) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        result = int(value)
    except (ValueError, TypeError, OverflowError):
        return None
    if str(value).strip() not in {str(result), f"{result}.0"}:
        return None
    return result


def _date(value) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value.strip())
        except ValueError:
            return None
    return None


def _month(value) -> str | None:
    if not isinstance(value, str):
        return None
    normalized = value.strip().replace("/", "-")
    parts = normalized.split("-")
    if len(parts) != 2 or not parts[0].isdigit() or not parts[1].isdigit():
        return None
    year, month = int(parts[0]), int(parts[1])
    if year < 1 or not 1 <= month <= 12:
        return None
    return f"{year:04d}-{month:02d}"


def _row_issue(
    issues: list[dict[str, str]] | None,
    *,
    rule_id: str,
    status: str,
    message: str,
    document: DocumentRecord,
) -> None:
    if issues is not None:
        issues.append(
            {
                "rule_id": rule_id,
                "status": status,
                "message": message,
                "document_id": document.document_id,
            }
        )


def _documents(value: DocumentRecord | Sequence[DocumentRecord] | None):
    if value is None:
        return []
    if isinstance(value, DocumentRecord):
        return [value]
    return list(value)


def map_employee_register(
    document: Optional[DocumentRecord | Sequence[DocumentRecord]],
    *,
    issues: list[dict[str, str]] | None = None,
) -> list[ESICEmployeeRegisterRecord]:
    """Map one or more employee-register documents, preserving bad-row findings."""

    records: list[ESICEmployeeRegisterRecord] = []
    for source in _documents(document):
        rows_field = source.extracted_fields.get("employee_register_rows")
        rows = rows_field.value if rows_field is not None else None
        if rows is not None and not isinstance(rows, list):
            _row_issue(
                issues,
                rule_id="ESIC-CONT-DOC-001",
                status="REVIEW",
                message="Employee register rows are not in a supported structure.",
                document=source,
            )
            continue
        if isinstance(rows, list):
            for index, row in enumerate(rows, 1):
                if not isinstance(row, Mapping):
                    _row_issue(
                        issues,
                        rule_id="ESIC-CONT-DOC-001",
                        status="REVIEW",
                        message=f"Employee register row {index} is not an object.",
                        document=source,
                    )
                    continue
                ip = str(row.get("ip_number") or "").strip()
                wage = _decimal(row.get("wage"))
                days = _integer(row.get("days_worked"))
                if not ip:
                    _row_issue(
                        issues,
                        rule_id="ESIC-CONT-EMP-001",
                        status="REVIEW",
                        message=f"Employee register row {index} is missing its IP number.",
                        document=source,
                    )
                if row.get("wage") is not None and wage is None:
                    _row_issue(
                        issues,
                        rule_id="ESIC-CONT-WAGE-001",
                        status="FAIL",
                        message=f"Employee register row {index} has a non-numeric wage.",
                        document=source,
                    )
                if row.get("days_worked") is not None and days is None:
                    _row_issue(
                        issues,
                        rule_id="ESIC-CONT-WAGE-002",
                        status="FAIL",
                        message=f"Employee register row {index} has invalid days worked.",
                        document=source,
                    )
                if not ip or wage is None or days is None:
                    if issues is not None and (wage is None or days is None):
                        _row_issue(
                            issues,
                            rule_id="ESIC-CONT-DOC-001",
                            status="REVIEW",
                            message=f"Employee register row {index} is incomplete.",
                            document=source,
                        )
                    continue
                records.append(
                    ESICEmployeeRegisterRecord(
                        ip,
                        str(row.get("employee_name") or "").strip(),
                        wage,
                        days,
                        _string_or_none(row.get("employer_code")),
                        _month(row.get("contribution_month")),
                    )
                )
            continue

        ip = str(_value(source, "ip_number") or "").strip()
        wage_value = _value(source, "wage")
        wage = _decimal(wage_value)
        days = _integer(_value(source, "days_worked"))
        if not ip:
            _row_issue(
                issues,
                rule_id="ESIC-CONT-EMP-001",
                status="REVIEW",
                message="Employee register IP number is missing.",
                document=source,
            )
        if wage_value is not None and wage is None:
            _row_issue(
                issues,
                rule_id="ESIC-CONT-WAGE-001",
                status="FAIL",
                message="Employee register wage is not numeric.",
                document=source,
            )
        if _value(source, "days_worked") is not None and days is None:
            _row_issue(
                issues,
                rule_id="ESIC-CONT-WAGE-002",
                status="FAIL",
                message="Employee register days worked is invalid.",
                document=source,
            )
        if ip and wage is not None and days is not None:
            records.append(
                ESICEmployeeRegisterRecord(
                    ip,
                    str(_value(source, "employee_name") or "").strip(),
                    wage,
                    days,
                    _string_or_none(_value(source, "employer_code")),
                    _month(_value(source, "contribution_month")),
                )
            )
    return records


def map_monthly_contribution(
    document: Optional[DocumentRecord | Sequence[DocumentRecord]],
    *,
    issues: list[dict[str, str]] | None = None,
) -> list[ESICEmployee]:
    """Map employee contribution rows from all supplied monthly statements."""

    employees: list[ESICEmployee] = []
    for source in _documents(document):
        rows_field = source.extracted_fields.get("employee_contribution_rows")
        rows = rows_field.value if rows_field is not None else None
        if rows is not None and not isinstance(rows, list):
            _row_issue(
                issues,
                rule_id="ESIC-CONT-DOC-001",
                status="REVIEW",
                message="Monthly contribution rows are not in a supported structure.",
                document=source,
            )
            continue
        if isinstance(rows, list):
            for index, row in enumerate(rows, 1):
                if not isinstance(row, Mapping):
                    _row_issue(
                        issues,
                        rule_id="ESIC-CONT-DOC-001",
                        status="REVIEW",
                        message=f"Contribution row {index} is not an object.",
                        document=source,
                    )
                    continue
                ip = str(row.get("ip_number") or "").strip()
                raw_wage = row.get("wage")
                wage = _decimal(raw_wage)
                raw_days = row.get("days_worked")
                days = _integer(raw_days)
                raw_employee = row.get("employee_contribution")
                employee_amount = _decimal(raw_employee)
                raw_employer = row.get("employer_contribution")
                employer_amount = _decimal(raw_employer)
                raw_total = row.get("total_contribution")
                total = _decimal(raw_total)

                if not ip:
                    _row_issue(
                        issues,
                        rule_id="ESIC-CONT-EMP-001",
                        status="FAIL",
                        message=f"Contribution row {index} is missing its IP number.",
                        document=source,
                    )
                for raw, parsed, rule_id, label in (
                    (raw_wage, wage, "ESIC-CONT-WAGE-001", "wage"),
                    (raw_days, days, "ESIC-CONT-WAGE-002", "days worked"),
                    (
                        raw_employee,
                        employee_amount,
                        "ESIC-CONT-CALC-001",
                        "employee contribution",
                    ),
                    (
                        raw_employer,
                        employer_amount,
                        "ESIC-CONT-CALC-001",
                        "employer contribution",
                    ),
                ):
                    if raw is not None and parsed is None:
                        _row_issue(
                            issues,
                            rule_id=rule_id,
                            status="FAIL",
                            message=f"Contribution row {index} has a non-numeric or invalid {label}.",
                            document=source,
                        )
                if not ip or any(
                    value is None
                    for value in (wage, days, employee_amount, employer_amount)
                ):
                    _row_issue(
                        issues,
                        rule_id="ESIC-CONT-DOC-001",
                        status="REVIEW",
                        message=f"Contribution row {index} is incomplete.",
                        document=source,
                    )
                    continue
                employees.append(
                    ESICEmployee(
                        ip_number=ip,
                        employee_name=str(row.get("employee_name") or "").strip(),
                        wage=wage,
                        days_worked=days,
                        employee_contribution=employee_amount,
                        employer_contribution=employer_amount,
                        total_contribution=total,
                        employer_code=_string_or_none(row.get("employer_code")),
                        contribution_month=_month(row.get("contribution_month")),
                    )
                )
            continue

        ip = str(_value(source, "ip_number") or "").strip()
        raw_values = {
            "wage": _value(source, "wage"),
            "days_worked": _value(source, "days_worked"),
            "employee_contribution": _value(source, "employee_contribution"),
            "employer_contribution": _value(source, "employer_contribution"),
        }
        wage = _decimal(raw_values["wage"])
        days = _integer(raw_values["days_worked"])
        employee_amount = _decimal(raw_values["employee_contribution"])
        employer_amount = _decimal(raw_values["employer_contribution"])
        if not ip:
            _row_issue(
                issues,
                rule_id="ESIC-CONT-EMP-001",
                status="FAIL",
                message="Contribution record IP number is missing.",
                document=source,
            )
        parsers = {
            "wage": (wage, "ESIC-CONT-WAGE-001"),
            "days_worked": (days, "ESIC-CONT-WAGE-002"),
            "employee_contribution": (employee_amount, "ESIC-CONT-CALC-001"),
            "employer_contribution": (employer_amount, "ESIC-CONT-CALC-001"),
        }
        for name, (parsed, rule_id) in parsers.items():
            if raw_values[name] is not None and parsed is None:
                _row_issue(
                    issues,
                    rule_id=rule_id,
                    status="FAIL",
                    message=f"Contribution record {name.replace('_', ' ')} is invalid.",
                    document=source,
                )
        if ip and all(parsed is not None for parsed, _ in parsers.values()):
            employees.append(
                ESICEmployee(
                    ip_number=ip,
                    employee_name=str(_value(source, "employee_name") or "").strip(),
                    wage=wage,
                    days_worked=days,
                    employee_contribution=employee_amount,
                    employer_contribution=employer_amount,
                    total_contribution=_decimal(_value(source, "total_contribution")),
                    employer_code=_string_or_none(_value(source, "employer_code")),
                    contribution_month=_month(_value(source, "contribution_month")),
                )
            )
        elif issues is not None:
            _row_issue(
                issues,
                rule_id="ESIC-CONT-DOC-001",
                status="REVIEW",
                message="Monthly contribution record is incomplete.",
                document=source,
            )
    return employees


def _string_or_none(value) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _first_non_empty(documents, field_name):
    for document in documents:
        value = _value(document, field_name)
        if value not in (None, ""):
            return value
    return None


def _consistent_value(documents, field_name, issues, label):
    values = {
        str(value).strip()
        for document in documents
        if (value := _value(document, field_name)) not in (None, "")
    }
    if len(values) > 1:
        issues.append(
            {
                "rule_id": "ESIC-CONT-XDOC-005" if field_name == "employer_code"
                else "ESIC-CONT-XDOC-006",
                "status": "FAIL",
                "message": f"Conflicting {label} values were extracted from ESIC documents.",
            }
        )
    return sorted(values)[0] if values else ""


def _single_document_value(documents, field_name, issues, rule_id, label):
    values = [
        _value(document, field_name)
        for document in documents
        if _value(document, field_name) not in (None, "")
    ]
    normalized = {str(value).strip() for value in values}
    if len(normalized) > 1:
        issues.append(
            {
                "rule_id": rule_id,
                "status": "REVIEW",
                "message": f"Multiple conflicting {label} values were found; evidence requires reconciliation.",
            }
        )
    return values[0] if values else None


def build_contribution_context(
    documents: list[DocumentRecord],
) -> ContributionContext:
    """Build context from all ESIC documents without silently dropping conflicts."""

    esic_documents = [
        document
        for document in documents
        if document.document_type
        in {
            "ESIC_EMPLOYEE_REGISTER",
            "ESIC_MONTHLY_CONTRIBUTION",
            "ESIC_CHALLAN",
            "ESIC_PAYMENT_PROOF",
        }
    ]
    by_type = {
        document_type: [
            document
            for document in esic_documents
            if document.document_type == document_type
        ]
        for document_type in {
            "ESIC_EMPLOYEE_REGISTER",
            "ESIC_MONTHLY_CONTRIBUTION",
            "ESIC_CHALLAN",
            "ESIC_PAYMENT_PROOF",
        }
    }
    issues: list[dict[str, str]] = []
    employees = map_monthly_contribution(
        by_type["ESIC_MONTHLY_CONTRIBUTION"], issues=issues
    )
    employee_register = map_employee_register(
        by_type["ESIC_EMPLOYEE_REGISTER"], issues=issues
    )

    employer_code = _consistent_value(
        esic_documents, "employer_code", issues, "employer code"
    )
    month_values = {
        normalized
        for document in esic_documents
        if (normalized := _month(_value(document, "contribution_month")))
    }
    if len(month_values) > 1:
        issues.append(
            {
                "rule_id": "ESIC-CONT-XDOC-006",
                "status": "FAIL",
                "message": "Conflicting contribution month values were extracted from ESIC documents.",
            }
        )
    contribution_month = next(iter(month_values), "")

    challan_amount = _decimal(
        _single_document_value(
            by_type["ESIC_CHALLAN"],
            "challan_amount",
            issues,
            "ESIC-CONT-CHALLAN-002",
            "challan amount",
        )
    )
    payment_amount = _decimal(
        _single_document_value(
            by_type["ESIC_PAYMENT_PROOF"],
            "payment_amount",
            issues,
            "ESIC-CONT-PAYMENT-004",
            "payment amount",
        )
    )
    payment_date_value = _single_document_value(
        by_type["ESIC_PAYMENT_PROOF"],
        "payment_date",
        issues,
        "ESIC-CONT-TIMING-001",
        "payment date",
    )
    payment_date = _date(payment_date_value)
    if payment_date_value is not None and payment_date is None:
        issues.append(
            {
                "rule_id": "ESIC-CONT-TIMING-001",
                "status": "REVIEW",
                "message": "Payment date could not be parsed from payment evidence.",
            }
        )

    return ContributionContext(
        employer_code=employer_code,
        contribution_month=contribution_month,
        employees=employees,
        employee_register=employee_register,
        employee_register_employer_code=_string_or_none(
            _first_non_empty(by_type["ESIC_EMPLOYEE_REGISTER"], "employer_code")
        ),
        challan_employer_code=_string_or_none(
            _first_non_empty(by_type["ESIC_CHALLAN"], "employer_code")
        ),
        payment_employer_code=_string_or_none(
            _first_non_empty(by_type["ESIC_PAYMENT_PROOF"], "employer_code")
        ),
        challan_contribution_month=_month(
            _first_non_empty(by_type["ESIC_CHALLAN"], "contribution_month")
        ),
        payment_contribution_month=_month(
            _first_non_empty(by_type["ESIC_PAYMENT_PROOF"], "contribution_month")
        ),
        challan_number=_string_or_none(
            _single_document_value(
                by_type["ESIC_CHALLAN"],
                "challan_number",
                issues,
                "ESIC-CONT-CHALLAN-001",
                "challan number",
            )
        ),
        challan_amount=challan_amount,
        challan_payment_status=_string_or_none(
            _first_non_empty(by_type["ESIC_CHALLAN"], "payment_status")
        ),
        payment_reference=_string_or_none(
            _single_document_value(
                by_type["ESIC_PAYMENT_PROOF"],
                "payment_reference",
                issues,
                "ESIC-CONT-PAYMENT-002",
                "payment reference",
            )
        ),
        payment_amount=payment_amount,
        payment_date=payment_date,
        payment_challan_number=_string_or_none(
            _first_non_empty(by_type["ESIC_PAYMENT_PROOF"], "challan_number")
        ),
        payment_status=_string_or_none(
            _first_non_empty(by_type["ESIC_PAYMENT_PROOF"], "payment_status")
        ),
        declared_employee_contribution_total=_decimal(
            _single_document_value(
                by_type["ESIC_MONTHLY_CONTRIBUTION"],
                "employee_contribution_total",
                issues,
                "ESIC-CONT-TOTAL-005",
                "employee contribution total",
            )
        ),
        declared_employer_contribution_total=_decimal(
            _single_document_value(
                by_type["ESIC_MONTHLY_CONTRIBUTION"],
                "employer_contribution_total",
                issues,
                "ESIC-CONT-TOTAL-006",
                "employer contribution total",
            )
        ),
        declared_total_contribution=_decimal(
            _single_document_value(
                by_type["ESIC_MONTHLY_CONTRIBUTION"],
                "grand_total",
                issues,
                "ESIC-CONT-TOTAL-007",
                "monthly grand total",
            )
        ),
        documents=documents,
        evidence_available=bool(esic_documents),
        validation_issues=issues,
    )
