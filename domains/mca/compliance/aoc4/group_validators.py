import re
from datetime import datetime
from typing import List

from core.models import Finding
from domains.mca.compliance.aoc4.schema import AOC4Context


PASS = "PASS"
FAIL = "FAIL"
REVIEW = "REVIEW"
NOT_APPLICABLE = "NOT_APPLICABLE"

ERROR = "ERROR"
INFO = "INFO"
REVIEW_SEVERITY = "REVIEW"


# ---------------------------------------------------------
# HELPERS
# ---------------------------------------------------------

def create_finding(
    rule_id: str,
    rule_type: str,
    status: str,
    severity: str,
    title: str,
    message: str,
    evidence=None,
    remediation=None,
    confidence: float = 1.0
):

    return Finding(
        finding_id=f"FIND-{rule_id}",
        compliance="AOC-4",
        rule_id=rule_id,
        rule_type=rule_type,
        status=status,
        severity=severity,
        title=title,
        message=message,
        evidence=evidence or {},
        remediation=remediation,
        confidence=confidence
    )


def get_document(context: AOC4Context, document_type: str):

    for document in context.documents:

        if document.document_type == document_type:
            return document

    return None


def normalize_text(value):

    if value is None:
        return None

    return " ".join(
        str(value).strip().lower().split()
    )


# ---------------------------------------------------------
# GROUP RELATIONSHIP DETECTION
# ---------------------------------------------------------

def has_group_relationship(
    context: AOC4Context
) -> bool:

    group = context.group_structure

    return any([
        group.has_subsidiaries,
        group.has_associates,
        group.has_joint_ventures,
        len(group.subsidiaries) > 0,
        len(group.associates) > 0,
        len(group.joint_ventures) > 0
    ])


def resolve_group_reporting_applicability(context: AOC4Context):
    """Resolve Section 129(3)/Rules 5-6 only from explicit facts."""
    group = context.group_structure
    if not has_group_relationship(context):
        return False, False, "NO_GROUP_RELATIONSHIP", []
    if not group.rule6_exemption_claimed:
        return True, True, "SECTION_129_3_NO_EXEMPTION_CLAIMED", []
    facts = {
        "wholly_owned_or_member_consent": group.rule6_wholly_owned_or_member_consent,
        "securities_unlisted_and_not_listing": group.rule6_securities_unlisted_and_not_listing,
        "parent_files_compliant_cfs": group.rule6_parent_files_compliant_cfs,
    }
    missing = [name for name, value in facts.items() if value is None]
    if missing:
        return None, True, "RULE_6_EXEMPTION_FACTS_INCOMPLETE", missing
    if all(facts.values()):
        return False, True, "RULE_6_EXEMPTION_ESTABLISHED", []
    return True, True, "RULE_6_EXEMPTION_NOT_ESTABLISHED", []


# ---------------------------------------------------------
# CFS / AOC-1 APPLICABILITY CONSISTENCY
# ---------------------------------------------------------

def validate_group_reporting_applicability(
    context: AOC4Context
) -> Finding:
    rule_id = "AOC4-APP-GROUP-001"
    group = context.group_structure
    supplied = {
        "cfs_required": group.cfs_required,
        "aoc1_required": group.aoc1_required,
    }
    cfs_required, aoc1_required, basis, missing = (
        resolve_group_reporting_applicability(context)
    )
    if cfs_required is None:
        group.aoc1_required = aoc1_required
        return create_finding(
            rule_id=rule_id,
            rule_type="APPLICABILITY_RULE",
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Group reporting applicability requires determination",
            message=(
                "A Rule 6 exemption is claimed, but facts needed to "
                "determine CFS applicability are incomplete."
            ),
            evidence={
                "applicability_basis": basis,
                "missing_exemption_facts": missing,
                "derived_aoc1_required": aoc1_required,
                "supplied_flags": supplied,
            },
            remediation=(
                "Provide the explicit ownership/member-consent, listing, "
                "and parent-filing facts required by Rule 6."
            )
        )
    conflicts = {
        name: {"supplied": supplied[name], "derived": derived}
        for name, derived in (
            ("cfs_required", cfs_required),
            ("aoc1_required", aoc1_required),
        )
        if supplied[name] is not None and supplied[name] != derived
    }
    group.cfs_required = cfs_required
    group.aoc1_required = aoc1_required
    if conflicts:
        return create_finding(
            rule_id=rule_id,
            rule_type="APPLICABILITY_RULE",
            status=FAIL,
            severity=ERROR,
            title="Group reporting applicability conflicts with derived result",
            message=(
                "Supplied flags conflict with the applicability derived from "
                "Section 129(3) and the available Rule 6 facts."
            ),
            evidence={
                "applicability_basis": basis,
                "conflicts": conflicts,
                "derived_cfs_required": cfs_required,
                "derived_aoc1_required": aoc1_required,
            },
        )
    return create_finding(
        rule_id=rule_id,
        rule_type="APPLICABILITY_RULE",
        status=PASS,
        severity=INFO,
        title="Group reporting applicability derived",
        message=(
            "CFS and AOC-1 applicability was derived from the group "
            "relationship and available Rule 6 facts."
        ),
        evidence={
            "applicability_basis": basis,
            "derived_cfs_required": cfs_required,
            "derived_aoc1_required": aoc1_required,
            "has_group_relationship": has_group_relationship(context),
        }
    )


# ---------------------------------------------------------
# AOC-1 DOCUMENT REQUIREMENT
# ---------------------------------------------------------

def validate_aoc1_document_requirement(
    context: AOC4Context
) -> Finding:
    rule_id = "AOC4-DOC-AOC1-001"
    _, required, basis, missing = resolve_group_reporting_applicability(context)
    context.group_structure.aoc1_required = required
    if required is False:
        return create_finding(
            rule_id=rule_id,
            rule_type="DOCUMENT_REQUIREMENT",
            status=NOT_APPLICABLE,
            severity=INFO,
            title="AOC-1 not required",
            message=(
                "No subsidiary, associate, or joint venture "
                "relationship is present, so Rule 5 is not activated."
            ),
            evidence={"applicability_basis": basis, "derived_aoc1_required": False},
        )
    if required is None:
        return create_finding(
            rule_id=rule_id,
            rule_type="DOCUMENT_REQUIREMENT",
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="AOC-1 applicability unresolved",
            message=(
                "The system cannot determine whether AOC-1 "
                "is required because applicability has not been resolved."
            ),
            evidence={"applicability_basis": basis, "missing_exemption_facts": missing},
        )
    document = get_document(
        context,
        "AOC_1"
    )

    if document is None or not document.uploaded:
        return create_finding(
            rule_id=rule_id,
            rule_type="DOCUMENT_REQUIREMENT",
            status=FAIL,
            severity=ERROR,
            title="AOC-1 missing",
            message=(
                "AOC-1 is required for this filing context, "
                "but the document has not been provided."
            ),
            evidence={
                "aoc1_required": True,
                "uploaded": False,
                "applicability_basis": basis,
                "group_relationships": {
                    "subsidiaries": len(context.group_structure.subsidiaries),
                    "associates": len(context.group_structure.associates),
                    "joint_ventures": len(context.group_structure.joint_ventures),
                },
            },
            remediation="Provide the applicable Form AOC-1."
        )

    return create_finding(
        rule_id=rule_id,
        rule_type="DOCUMENT_REQUIREMENT",
        status=PASS,
        severity=INFO,
        title="AOC-1 available",
        message="The law-derived required AOC-1 document has been provided.",
        evidence={"aoc1_required": True, "applicability_basis": basis},
    )


# ---------------------------------------------------------
# AOC-1 ENTITY CROSS VALIDATION
# ---------------------------------------------------------

def get_expected_group_entities(
    context: AOC4Context
) -> List[str]:

    group = context.group_structure

    entities = []

    entities.extend(
        entity.name
        for entity in group.subsidiaries
        if entity.name
    )

    entities.extend(
        entity.name
        for entity in group.associates
        if entity.name
    )

    entities.extend(
        entity.name
        for entity in group.joint_ventures
        if entity.name
    )

    return entities


def validate_aoc1_parent_company(
    context: AOC4Context
) -> Finding:
    rule_id = "AOC4-XVAL-AOC1-PARENT-001"
    if context.group_structure.aoc1_required is not True:
        return create_finding(
            rule_id=rule_id,
            rule_type="CROSS_VALIDATION_RULE",
            status=NOT_APPLICABLE,
            severity=INFO,
            title="AOC-1 parent-company validation not applicable",
            message="AOC-1 is not marked as required."
        )

    document = get_document(context, "AOC_1")
    if document is None or not document.uploaded:
        return create_finding(
            rule_id=rule_id,
            rule_type="CROSS_VALIDATION_RULE",
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="AOC-1 parent-company validation unavailable",
            message="AOC-1 has not been uploaded."
        )

    field = document.extracted_fields.get("parent_company_name")
    if (
        field is None
        or field.value is None
        or field.confidence < 0.70
    ):
        return create_finding(
            rule_id=rule_id,
            rule_type="CROSS_VALIDATION_RULE",
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="AOC-1 parent company requires review",
            message=(
                "The parent/company name could not be extracted "
                "from AOC-1 with sufficient confidence."
            ),
            confidence=field.confidence if field else 0.0
        )

    expected = context.company.company_name
    if normalize_text(field.value) != normalize_text(expected):
        return create_finding(
            rule_id=rule_id,
            rule_type="CROSS_VALIDATION_RULE",
            status=FAIL,
            severity=ERROR,
            title="AOC-1 parent-company mismatch",
            message=(
                "The parent/company name in AOC-1 does not match "
                "the AOC-4 filing company."
            ),
            evidence={
                "expected": expected,
                "extracted": field.value,
                "page_number": field.page_number
            },
            remediation=(
                "Verify that AOC-1 belongs to the filing company."
            ),
            confidence=field.confidence
        )

    return create_finding(
        rule_id=rule_id,
        rule_type="CROSS_VALIDATION_RULE",
        status=PASS,
        severity=INFO,
        title="AOC-1 parent company verified",
        message=(
            "The AOC-1 parent/company name matches the "
            "AOC-4 filing company."
        ),
        evidence={
            "company_name": field.value,
            "page_number": field.page_number
        },
        confidence=field.confidence
    )


def _normalize_date(value):
    if not value:
        return None
    text = re.sub(
        r"(\d{1,2})(?:st|nd|rd|th)",
        r"\1",
        str(value).strip(),
        flags=re.IGNORECASE
    )
    for date_format in (
        "%Y-%m-%d",
        "%d/%m/%Y",
        "%d-%m-%Y",
        "%d %B %Y",
        "%B %d, %Y"
    ):
        try:
            return datetime.strptime(
                text,
                date_format
            ).date().isoformat()
        except ValueError:
            continue
    return None


def validate_aoc1_financial_year(
    context: AOC4Context
) -> Finding:
    rule_id = "AOC4-XVAL-AOC1-FY-001"
    if context.group_structure.aoc1_required is not True:
        return create_finding(
            rule_id=rule_id,
            rule_type="CROSS_VALIDATION_RULE",
            status=NOT_APPLICABLE,
            severity=INFO,
            title="AOC-1 financial-year validation not applicable",
            message="AOC-1 is not marked as required."
        )

    document = get_document(context, "AOC_1")
    if document is None or not document.uploaded:
        return create_finding(
            rule_id=rule_id,
            rule_type="CROSS_VALIDATION_RULE",
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="AOC-1 financial-year validation unavailable",
            message="AOC-1 has not been uploaded."
        )

    field = document.extracted_fields.get("financial_year_end")
    extracted = _normalize_date(field.value) if field else None
    expected = (
        _normalize_date(context.company.financial_year.end_date)
        if context.company.financial_year
        else None
    )
    if (
        field is None
        or extracted is None
        or field.confidence < 0.70
        or expected is None
    ):
        return create_finding(
            rule_id=rule_id,
            rule_type="CROSS_VALIDATION_RULE",
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="AOC-1 financial year requires review",
            message=(
                "The AOC-1 financial year or filing financial year "
                "is missing, ambiguous, or low confidence."
            ),
            evidence={
                "expected": expected,
                "extracted": extracted
            },
            confidence=field.confidence if field else 0.0
        )

    if extracted != expected:
        return create_finding(
            rule_id=rule_id,
            rule_type="CROSS_VALIDATION_RULE",
            status=FAIL,
            severity=ERROR,
            title="AOC-1 financial-year mismatch",
            message=(
                "The financial year in AOC-1 does not match "
                "the AOC-4 filing financial year."
            ),
            evidence={
                "expected": expected,
                "extracted": extracted,
                "page_number": field.page_number
            },
            remediation=(
                "Provide AOC-1 for the correct financial year."
            ),
            confidence=field.confidence
        )

    return create_finding(
        rule_id=rule_id,
        rule_type="CROSS_VALIDATION_RULE",
        status=PASS,
        severity=INFO,
        title="AOC-1 financial year verified",
        message=(
            "The AOC-1 financial year matches the AOC-4 filing year."
        ),
        evidence={
            "financial_year_end": extracted,
            "page_number": field.page_number
        },
        confidence=field.confidence
    )


def _expected_relationships(context: AOC4Context):
    relationships = {}
    for relationship_type, entities in (
        ("SUBSIDIARY", context.group_structure.subsidiaries),
        ("ASSOCIATE", context.group_structure.associates),
        ("JOINT_VENTURE", context.group_structure.joint_ventures)
    ):
        for entity in entities:
            if entity.name:
                relationships[
                    normalize_text(entity.name)
                ] = relationship_type
    return relationships


def validate_aoc1_relationship_types(
    context: AOC4Context
) -> Finding:
    rule_id = "AOC4-XVAL-AOC1-RELATIONSHIP-001"
    if context.group_structure.aoc1_required is not True:
        return create_finding(
            rule_id=rule_id,
            rule_type="CROSS_VALIDATION_RULE",
            status=NOT_APPLICABLE,
            severity=INFO,
            title="AOC-1 relationship validation not applicable",
            message="AOC-1 is not marked as required."
        )

    document = get_document(context, "AOC_1")
    if document is None or not document.uploaded:
        return create_finding(
            rule_id=rule_id,
            rule_type="CROSS_VALIDATION_RULE",
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="AOC-1 relationship validation unavailable",
            message="AOC-1 has not been uploaded."
        )

    field = document.extracted_fields.get("group_entity_names")
    if field is None or field.confidence < 0.70:
        return create_finding(
            rule_id=rule_id,
            rule_type="CROSS_VALIDATION_RULE",
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="AOC-1 relationships require review",
            message=(
                "AOC-1 relationship types could not be extracted "
                "with sufficient confidence."
            ),
            confidence=field.confidence if field else 0.0
        )

    extracted = {}
    ambiguous = []
    for candidate in field.candidate_values:
        name = candidate.get("value")
        relationship = candidate.get("relationship_type")
        confidence = candidate.get(
            "confidence",
            field.confidence
        )
        if not name:
            continue
        if not relationship or confidence < 0.70:
            ambiguous.append(name)
            continue
        extracted[normalize_text(name)] = relationship

    expected = _expected_relationships(context)
    mismatches = []
    for name, expected_type in expected.items():
        extracted_type = extracted.get(name)
        if extracted_type and extracted_type != expected_type:
            mismatches.append({
                "entity": name,
                "expected": expected_type,
                "extracted": extracted_type
            })

    if mismatches:
        return create_finding(
            rule_id=rule_id,
            rule_type="CROSS_VALIDATION_RULE",
            status=FAIL,
            severity=ERROR,
            title="AOC-1 relationship-type mismatch",
            message=(
                "One or more AOC-1 entities have a relationship type "
                "that conflicts with the declared group structure."
            ),
            evidence={
                "mismatches": mismatches
            },
            remediation=(
                "Reconcile the AOC-1 relationship classifications "
                "with the declared group structure."
            ),
            confidence=field.confidence
        )

    missing_classifications = [
        name
        for name in expected
        if name not in extracted
    ]
    if ambiguous or missing_classifications:
        return create_finding(
            rule_id=rule_id,
            rule_type="CROSS_VALIDATION_RULE",
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="AOC-1 relationship classification requires review",
            message=(
                "One or more declared entities do not have a clear "
                "AOC-1 relationship classification."
            ),
            evidence={
                "ambiguous_entities": ambiguous,
                "missing_classifications": missing_classifications
            },
            confidence=field.confidence
        )

    return create_finding(
        rule_id=rule_id,
        rule_type="CROSS_VALIDATION_RULE",
        status=PASS,
        severity=INFO,
        title="AOC-1 relationship types verified",
        message=(
            "AOC-1 relationship types match the declared "
            "group structure."
        ),
        evidence={
            "verified_relationships": extracted
        },
        confidence=field.confidence
    )


def validate_aoc1_entities(
    context: AOC4Context
) -> Finding:

    rule_id = "AOC4-XVAL-AOC1-001"

    if context.group_structure.aoc1_required is not True:

        return create_finding(
            rule_id=rule_id,
            rule_type="CROSS_VALIDATION_RULE",
            status=NOT_APPLICABLE,
            severity=INFO,
            title="AOC-1 entity validation not applicable",
            message="AOC-1 is not marked as required."
        )

    document = get_document(
        context,
        "AOC_1"
    )

    if document is None or not document.uploaded:

        return create_finding(
            rule_id=rule_id,
            rule_type="CROSS_VALIDATION_RULE",
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="AOC-1 entity validation unavailable",
            message="AOC-1 has not been uploaded."
        )

    extracted_field = document.extracted_fields.get(
        "group_entity_names"
    )

    if extracted_field is None:

        return create_finding(
            rule_id=rule_id,
            rule_type="CROSS_VALIDATION_RULE",
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="AOC-1 entities could not be extracted",
            message=(
                "The system could not identify group entities "
                "from the uploaded AOC-1."
            )
        )

    if extracted_field.confidence < 0.70:

        return create_finding(
            rule_id=rule_id,
            rule_type="CROSS_VALIDATION_RULE",
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Low-confidence AOC-1 entity extraction",
            message=(
                "Group entities were extracted from AOC-1, "
                "but extraction confidence is too low "
                "for automatic validation."
            ),
            confidence=extracted_field.confidence
        )

    extracted_entities = {
        normalize_text(name)
        for name in extracted_field.value
        if name
    }

    expected_entities = {
        normalize_text(name)
        for name in get_expected_group_entities(context)
        if name
    }

    missing_entities = (
        expected_entities - extracted_entities
    )

    unexpected_entities = (
        extracted_entities - expected_entities
    )

    if missing_entities:

        return create_finding(
            rule_id=rule_id,
            rule_type="CROSS_VALIDATION_RULE",
            status=FAIL,
            severity=ERROR,
            title="AOC-1 group entity mismatch",
            message=(
                "One or more group entities declared in the "
                "AOC-4 context were not identified in AOC-1."
            ),
            evidence={
                "missing_entities": sorted(missing_entities),
                "unexpected_entities": sorted(unexpected_entities)
            },
            remediation=(
                "Review the group structure and AOC-1 disclosures "
                "for consistency."
            ),
            confidence=extracted_field.confidence
        )

    if unexpected_entities:

        return create_finding(
            rule_id=rule_id,
            rule_type="CROSS_VALIDATION_RULE",
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Additional entities detected in AOC-1",
            message=(
                "AOC-1 contains one or more group entities "
                "that are not present in the supplied company profile."
            ),
            evidence={
                "unexpected_entities": sorted(
                    unexpected_entities
                )
            },
            confidence=extracted_field.confidence
        )

    return create_finding(
        rule_id=rule_id,
        rule_type="CROSS_VALIDATION_RULE",
        status=PASS,
        severity=INFO,
        title="AOC-1 group entities verified",
        message=(
            "The group entities identified in AOC-1 "
            "match the supplied AOC-4 group structure."
        ),
        evidence={
            "verified_entities": sorted(expected_entities)
        },
        confidence=extracted_field.confidence
    )


# ---------------------------------------------------------
# MASTER GROUP VALIDATOR
# ---------------------------------------------------------

def validate_aoc4_group_rules(
    context: AOC4Context
) -> List[Finding]:

    return [
        validate_group_reporting_applicability(context),
        validate_aoc1_document_requirement(context),
        validate_aoc1_entities(context),
        validate_aoc1_parent_company(context),
        validate_aoc1_financial_year(context),
        validate_aoc1_relationship_types(context)
    ]
