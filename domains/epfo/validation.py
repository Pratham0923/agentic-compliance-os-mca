"""Validate source records without erasing invalid values or echoing personal data."""
from pydantic import ValidationError
from .schemas.context import EPFOContext
from .schemas.registration import RegistrationData
from .schemas.form5a import Form5AData
from .schemas.uan import UANRecord
from .schemas.ecr import ECRData
from .schemas.contribution import ContributionData
from .rules.common import finding, parse_non_negative_number
from .evidence.normalizer import normalize_period, normalize_date

MODELS = {"registration": RegistrationData, "form5a": Form5AData,
          "ecr": ECRData, "contribution": ContributionData}
NUMBERS = {"wages", "epf_wages", "eps_wages", "edli_wages", "employee_share",
           "employer_share", "ecr_total", "employee_total", "employer_total",
           "challan_amount", "paid_amount", "ncp_days", "total_wages",
           "total_employee_share", "total_employer_share", "total_contribution"}
DATES = {"date_of_joining", "date_of_exit", "date_of_birth", "payment_date",
         "registration_date", "effective_from", "filing_date"}


def issue(module, code, message, *, outcome="FAIL", path="input"):
    return finding(f"{module}.{code}", outcome, message, evidence=[path],
                   remediation="Correct the structured input or supply traceable evidence.")


def validate_inputs(module, context, evidence):
    problems = []
    if not isinstance(context, dict) or not isinstance(evidence, dict):
        return [issue(module, "INPUT_SHAPE", "Context and evidence must be objects.")]
    try:
        EPFOContext.model_validate(context)
        for section, model in MODELS.items():
            if section in evidence:
                model.model_validate(evidence[section])
        for section in ("challan", "payment"):
            if section in evidence:
                ContributionData.model_validate(evidence[section])
        if "uan_records" in evidence:
            records = evidence["uan_records"]
            if not isinstance(records, list) or len(records) > 10000:
                raise ValueError("Invalid member collection")
            for row in records:
                UANRecord.model_validate(row)
    except (ValidationError, ValueError, TypeError):
        problems.append(issue(module, "INPUT_SCHEMA", "Invalid structured record, collection or field type."))

    def walk(value, path):
        if isinstance(value, dict):
            for key, item in value.items():
                if not isinstance(key, str):
                    problems.append(issue(module, "INPUT_KEY", "Field names must be strings."))
                    continue
                if key.startswith("_"):
                    continue
                # Paths only contain schema keys, never arbitrary user-supplied identifiers.
                location = f"{path}.{key}" if key in NUMBERS | DATES | {"period", "assessment_period"} else path
                if item is not None and key in NUMBERS and parse_non_negative_number(item) is None:
                    problems.append(issue(module, "INVALID_NUMBER", "Amount must be finite, non-negative and at most 1e15.", path=location))
                if item is not None and key == "ncp_days":
                    number = parse_non_negative_number(item)
                    if number is not None and (number != number.to_integral_value() or number > 31):
                        problems.append(issue(module, "INVALID_NCP", "NCP days must be an integer between 0 and 31.", path=location))
                if item is not None and key in {"period", "assessment_period"} and normalize_period(item) is None:
                    problems.append(issue(module, "INVALID_PERIOD", "A valid wage month is required.", path=location))
                if item is not None and key in DATES and normalize_date(item) is None:
                    problems.append(issue(module, "INVALID_DATE", "A valid calendar date is required.", path=location))
                walk(item, path)
        elif isinstance(value, list):
            if len(value) > 10000:
                problems.append(issue(module, "INPUT_LIMIT", "At most 10000 records are supported."))
            else:
                for item in value:
                    walk(item, path)
    walk(context, "context")
    walk(evidence, "evidence")
    return problems
