"""Schemas for ESIC contribution compliance."""

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Mapping, Optional, Sequence

from core.models import DocumentRecord


@dataclass
class ESICEmployee:
    """Employee contribution record."""

    ip_number: str = ""
    employee_name: str = ""
    wage: Decimal | None = None
    days_worked: int | None = None
    employee_contribution: Decimal | None = None
    employer_contribution: Decimal | None = None
    total_contribution: Decimal | None = None
    employer_code: str | None = None
    contribution_month: str | None = None


@dataclass
class ESICEmployeeRegisterRecord:
    """Employee record originating from the ESIC employee register."""

    ip_number: str = ""
    employee_name: str = ""
    wage: Decimal | None = None
    days_worked: int | None = None
    employer_code: str | None = None
    contribution_month: str | None = None


@dataclass
class ContributionContext:
    """Input context for ESIC contribution compliance."""

    employer_code: str = ""
    contribution_month: str = ""

    employees: list[ESICEmployee] = field(
        default_factory=list
    )

    employee_register: list[ESICEmployeeRegisterRecord] = field(
        default_factory=list
    )

    employee_register_employer_code: Optional[str] = None
    challan_employer_code: Optional[str] = None
    payment_employer_code: Optional[str] = None
    challan_contribution_month: Optional[str] = None
    payment_contribution_month: Optional[str] = None

    challan_number: Optional[str] = None
    challan_amount: Optional[Decimal] = None
    challan_payment_status: Optional[str] = None

    payment_reference: Optional[str] = None
    payment_amount: Optional[Decimal] = None
    payment_date: Optional[date] = None
    payment_challan_number: Optional[str] = None
    payment_status: Optional[str] = None

    declared_employee_contribution_total: Optional[Decimal] = None
    declared_employer_contribution_total: Optional[Decimal] = None
    declared_total_contribution: Optional[Decimal] = None

    documents: list[DocumentRecord] = field(
        default_factory=list
    )

    evaluation_date: Optional[date | str] = None

    evidence_available: bool = True
    validation_issues: list[dict[str, str]] = field(
        default_factory=list
    )

    @classmethod
    def from_mapping(
        cls,
        values: Mapping[str, Any],
        *,
        documents: Sequence[DocumentRecord] = (),
    ) -> "ContributionContext":
        """Parse untrusted API-shaped input without leaving nested dictionaries."""

        if not isinstance(values, Mapping):
            raise TypeError("ESIC contribution context must be an object")

        allowed = {
            "employer_code",
            "contribution_month",
            "employees",
            "employee_register",
            "employee_register_employer_code",
            "challan_employer_code",
            "payment_employer_code",
            "challan_contribution_month",
            "payment_contribution_month",
            "challan_number",
            "challan_amount",
            "challan_payment_status",
            "payment_reference",
            "payment_amount",
            "payment_date",
            "payment_challan_number",
            "payment_status",
            "declared_employee_contribution_total",
            "declared_employer_contribution_total",
            "declared_total_contribution",
            "evaluation_date",
            "evidence_available",
            "validation_issues",
        }
        unknown = set(values) - allowed
        if unknown:
            raise ValueError(
                f"Unknown ESIC context fields: {', '.join(sorted(unknown))}"
            )

        issues: list[dict[str, str]] = []

        def rows(name: str, parser):
            source = values.get(name, ())
            if not isinstance(source, (list, tuple)):
                raise ValueError(f"{name} must be an array")
            result = []
            for index, row in enumerate(source):
                if not isinstance(row, Mapping):
                    issues.append({
                        "rule_id": "ESIC-CONT-DOC-001",
                        "status": "REVIEW",
                        "message": f"{name} row {index + 1} is not an object.",
                    })
                    continue
                result.append(parser(row, index))
            return result

        def parse_decimal(row, field_name: str, label: str, index: int):
            raw = row.get(field_name)
            if raw is None or raw == "":
                return None
            try:
                if isinstance(raw, bool):
                    raise InvalidOperation
                result = Decimal(str(raw).replace(",", "").replace("₹", "").strip())
                if not result.is_finite():
                    raise InvalidOperation
                return result
            except (InvalidOperation, ValueError, TypeError):
                issues.append({
                    "rule_id": "ESIC-CONT-WAGE-001" if field_name == "wage"
                    else "ESIC-CONT-CALC-001",
                    "status": "FAIL",
                    "message": f"{label} in row {index + 1} is not a finite number.",
                })
                return None

        def parse_days(row, index: int):
            raw = row.get("days_worked")
            if raw is None or raw == "":
                return None
            try:
                if isinstance(raw, bool):
                    raise ValueError
                days = int(raw)
                if str(raw).strip() not in {str(days), f"{days}.0"}:
                    raise ValueError
                return days
            except (ValueError, TypeError):
                issues.append({
                    "rule_id": "ESIC-CONT-WAGE-002",
                    "status": "FAIL",
                    "message": f"Days worked in row {index + 1} is not an integer.",
                })
                return None

        def parse_employee(row, index: int) -> ESICEmployee:
            return ESICEmployee(
                ip_number=str(row.get("ip_number") or "").strip(),
                employee_name=str(row.get("employee_name") or "").strip(),
                wage=parse_decimal(row, "wage", "Wage", index),
                days_worked=parse_days(row, index),
                employee_contribution=parse_decimal(
                    row, "employee_contribution", "Employee contribution", index
                ),
                employer_contribution=parse_decimal(
                    row, "employer_contribution", "Employer contribution", index
                ),
                total_contribution=parse_decimal(
                    row, "total_contribution", "Total contribution", index
                ),
                employer_code=_optional_text(row.get("employer_code")),
                contribution_month=_optional_text(row.get("contribution_month")),
            )

        def parse_register(row, index: int) -> ESICEmployeeRegisterRecord:
            return ESICEmployeeRegisterRecord(
                ip_number=str(row.get("ip_number") or "").strip(),
                employee_name=str(row.get("employee_name") or "").strip(),
                wage=parse_decimal(row, "wage", "Register wage", index),
                days_worked=parse_days(row, index),
                employer_code=_optional_text(row.get("employer_code")),
                contribution_month=_optional_text(row.get("contribution_month")),
            )

        def decimal_field(name: str):
            return parse_decimal(
                values, name, name.replace("_", " ").title(), 0
            )

        def date_field(name: str):
            raw = values.get(name)
            if raw in (None, ""):
                return None
            if isinstance(raw, datetime):
                return raw.date()
            if isinstance(raw, date):
                return raw
            if isinstance(raw, str):
                try:
                    return date.fromisoformat(raw)
                except ValueError:
                    pass
            issues.append({
                "rule_id": "ESIC-CONT-TIMING-001",
                "status": "REVIEW",
                "message": f"{name.replace('_', ' ').title()} is not a valid ISO date.",
            })
            return None

        supplied_issues = values.get("validation_issues", ())
        if not isinstance(supplied_issues, (list, tuple)):
            raise ValueError("validation_issues must be an array")
        issues.extend(item for item in supplied_issues if isinstance(item, dict))

        return cls(
            employer_code=str(values.get("employer_code") or "").strip(),
            contribution_month=str(values.get("contribution_month") or "").strip(),
            employees=rows("employees", parse_employee),
            employee_register=rows("employee_register", parse_register),
            employee_register_employer_code=_optional_text(
                values.get("employee_register_employer_code")
            ),
            challan_employer_code=_optional_text(values.get("challan_employer_code")),
            payment_employer_code=_optional_text(values.get("payment_employer_code")),
            challan_contribution_month=_optional_text(
                values.get("challan_contribution_month")
            ),
            payment_contribution_month=_optional_text(
                values.get("payment_contribution_month")
            ),
            challan_number=_optional_text(values.get("challan_number")),
            challan_amount=decimal_field("challan_amount"),
            challan_payment_status=_optional_text(values.get("challan_payment_status")),
            payment_reference=_optional_text(values.get("payment_reference")),
            payment_amount=decimal_field("payment_amount"),
            payment_date=date_field("payment_date"),
            payment_challan_number=_optional_text(values.get("payment_challan_number")),
            payment_status=_optional_text(values.get("payment_status")),
            declared_employee_contribution_total=decimal_field(
                "declared_employee_contribution_total"
            ),
            declared_employer_contribution_total=decimal_field(
                "declared_employer_contribution_total"
            ),
            declared_total_contribution=decimal_field("declared_total_contribution"),
            documents=list(documents),
            evaluation_date=date_field("evaluation_date"),
            evidence_available=bool(values.get("evidence_available", True)),
            validation_issues=issues,
        )


def _optional_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None