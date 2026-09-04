from typing import List, Optional

from core.models import Finding
from compliances.aoc4.schema import AOC4Context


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


# ---------------------------------------------------------
# CFS / AOC-1 APPLICABILITY CONSISTENCY
# ---------------------------------------------------------

def validate_group_reporting_applicability(
    context: AOC4Context
) -> Finding:

    rule_id = "AOC4-APP-GROUP-001"

    relationship_exists = has_group_relationship(
        context
    )

    group = context.group_structure

    if not relationship_exists:

        if (
            group.cfs_required is True
            or group.aoc1_required is True
        ):

            return create_finding(
                rule_id=rule_id,
                rule_type="APPLICABILITY_RULE",
                status=REVIEW,
                severity=REVIEW_SEVERITY,
                title="Group reporting applicability inconsistent",
                message=(
                    "CFS or AOC-1 has been marked as required, "
                    "but no subsidiary, associate, or joint venture "
                    "relationship has been supplied."
                ),
                evidence={
                    "cfs_required": group.cfs_required,
                    "aoc1_required": group.aoc1_required
                }
            )

        return create_finding(
            rule_id=rule_id,
            rule_type="APPLICABILITY_RULE",
            status=NOT_APPLICABLE,
            severity=INFO,
            title="Group reporting branch not activated",
            message=(
                "No subsidiary, associate, or joint venture "
                "relationship has been supplied."
            )
        )

    # Group relationship exists but user/system has not
    # determined applicability yet.

    if (
        group.cfs_required is None
        or group.aoc1_required is None
    ):

        return create_finding(
            rule_id=rule_id,
            rule_type="APPLICABILITY_RULE",
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Group reporting applicability requires determination",
            message=(
                "A subsidiary, associate, or joint venture relationship "
                "exists, but CFS/AOC-1 applicability has not yet "
                "been determined."
            ),
            evidence={
                "has_subsidiaries": group.has_subsidiaries,
                "has_associates": group.has_associates,
                "has_joint_ventures": group.has_joint_ventures
            },
            remediation=(
                "Evaluate the current Section 129(3) and applicable "
                "Companies (Accounts) Rules requirements."
            )
        )

    return create_finding(
        rule_id=rule_id,
        rule_type="APPLICABILITY_RULE",
        status=PASS,
        severity=INFO,
        title="Group reporting applicability determined",
        message=(
            "The CFS and AOC-1 applicability fields "
            "have been determined for the supplied group structure."
        ),
        evidence={
            "cfs_required": group.cfs_required,
            "aoc1_required": group.aoc1_required
        }
    )


# ---------------------------------------------------------
# AOC-1 DOCUMENT REQUIREMENT
# ---------------------------------------------------------

def validate_aoc1_document_requirement(
    context: AOC4Context
) -> Finding:

    rule_id = "AOC4-DOC-AOC1-001"

    # No group relationship = AOC-1 branch not activated
    if not has_group_relationship(context):
        return create_finding(
            rule_id=rule_id,
            rule_type="DOCUMENT_REQUIREMENT",
            status=NOT_APPLICABLE,
            severity=INFO,
            title="AOC-1 not applicable",
            message=(
                "No subsidiary, associate, or joint venture "
                "relationship has been supplied, so the "
                "AOC-1 document requirement branch is not activated."
            )
        )

    required = context.group_structure.aoc1_required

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
            )
        )

    if required is False:
        return create_finding(
            rule_id=rule_id,
            rule_type="DOCUMENT_REQUIREMENT",
            status=NOT_APPLICABLE,
            severity=INFO,
            title="AOC-1 not required",
            message="AOC-1 is not required for this filing context."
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
                "uploaded": False
            },
            remediation="Provide the applicable Form AOC-1."
        )

    return create_finding(
        rule_id=rule_id,
        rule_type="DOCUMENT_REQUIREMENT",
        status=PASS,
        severity=INFO,
        title="AOC-1 available",
        message="The required AOC-1 document has been provided."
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
            status=NOT_APPLICABLE,
            severity=INFO,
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
        validate_aoc1_entities(context)
    ]