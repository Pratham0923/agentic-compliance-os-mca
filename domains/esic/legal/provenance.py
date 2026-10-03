"""Rule-to-source and remediation references for ESIC contribution findings."""

from types import MappingProxyType


RULE_PROVENANCE = MappingProxyType(
    {
        "ESIC-CONT-APP-001": {
            "source_ids": ("ESIC-ACT-1948",),
            "location": "Act sections 1 and 2; applicability facts require separate verification",
        },
        "ESIC-CONT-DOC-001": {
            "source_ids": ("ESIC-OFFICIAL-EMPLOYER-GUIDE",),
            "location": "Records to be maintained for ESI purposes",
        },
        "ESIC-CONT-DOC-002": {
            "source_ids": ("ESIC-OFFICIAL-EMPLOYER-GUIDE",),
            "location": "Monthly contribution records",
        },
        "ESIC-CONT-DOC-003": {
            "source_ids": ("ESIC-OFFICIAL-EMPLOYER-GUIDE",),
            "location": "Online contribution challan",
        },
        "ESIC-CONT-DOC-004": {
            "source_ids": ("ESIC-OFFICIAL-EMPLOYER-GUIDE",),
            "location": "Payment evidence",
        },
        "ESIC-CONT-DOC-005": {
            "source_ids": ("ESIC-OFFICIAL-EMPLOYER-GUIDE",),
            "location": "Extracted contribution evidence",
        },
        "ESIC-CONT-DOC-006": {
            "source_ids": ("ESIC-OFFICIAL-EMPLOYER-GUIDE",),
            "location": "Extracted contribution evidence",
        },
        "ESIC-CONT-EMP-001": {
            "source_ids": ("ESIC-ACT-1948", "ESIC-OFFICIAL-EMPLOYER-GUIDE"),
            "location": "Act section 39; employer guide, contribution records",
        },
        "ESIC-CONT-WAGE-001": {
            "source_ids": ("ESIC-ACT-1948", "ESIC-OFFICIAL-EMPLOYER-GUIDE"),
            "location": "Act section 2(22); employer guide, ESIC Contributions",
        },
        "ESIC-CONT-WAGE-002": {
            "source_ids": ("ESIC-OFFICIAL-EMPLOYER-GUIDE",),
            "location": "Employer guide, employee contribution wage inputs",
        },
        "ESIC-CONT-CALC-001": {
            "source_ids": ("ESIC-ACT-1948", "ESIC-CONTRIBUTION-RATES"),
            "location": "Act sections 39 and 40; official ESIC contribution page, contribution rates",
        },
        "ESIC-CONT-CALC-002": {
            "source_ids": ("ESIC-CONTRIBUTION-RATES",),
            "location": "Official ESIC contribution page, contribution rates and employee-share exemption",
        },
        "ESIC-CONT-CALC-003": {
            "source_ids": ("ESIC-CONTRIBUTION-RATES",),
            "location": "Official ESIC contribution page, contribution rates",
        },
        "ESIC-CONT-EMP-002": {
            "source_ids": ("ESIC-CONTRIBUTION-RATES",),
            "location": "Official ESIC contribution page, contribution rates and employee-share exemption",
        },
        "ESIC-CONT-EMP-003": {
            "source_ids": ("ESIC-CONTRIBUTION-RATES",),
            "location": "Official ESIC contribution page, contribution rates",
        },
        "ESIC-CONT-EMP-004": {
            "source_ids": ("ESIC-OFFICIAL-EMPLOYER-GUIDE",),
            "location": "Employer guide, records to be maintained",
        },
        "ESIC-CONT-TOTAL-001": {
            "source_ids": ("ESIC-OFFICIAL-EMPLOYER-GUIDE",),
            "location": "Employer guide, contribution amounts",
        },
        "ESIC-CONT-TOTAL-002": {
            "source_ids": ("ESIC-CONTRIBUTION-RATES",),
            "location": "Official ESIC contribution page, contribution rates and employee-share exemption",
        },
        "ESIC-CONT-TOTAL-003": {
            "source_ids": ("ESIC-CONTRIBUTION-RATES",),
            "location": "Official ESIC contribution page, contribution rates",
        },
        "ESIC-CONT-TOTAL-004": {
            "source_ids": ("ESIC-CONTRIBUTION-RATES",),
            "location": "Official ESIC contribution page, contribution rates",
        },
        "ESIC-CONT-TOTAL-005": {
            "source_ids": ("ESIC-OFFICIAL-EMPLOYER-GUIDE",),
            "location": "Employer guide, employee contribution records",
        },
        "ESIC-CONT-TOTAL-006": {
            "source_ids": ("ESIC-OFFICIAL-EMPLOYER-GUIDE",),
            "location": "Employer guide, employer contribution records",
        },
        "ESIC-CONT-TOTAL-007": {
            "source_ids": ("ESIC-OFFICIAL-EMPLOYER-GUIDE",),
            "location": "Employer guide, total contribution",
        },
        "ESIC-CONT-XDOC-001": {
            "source_ids": ("ESIC-ACT-1948", "ESIC-OFFICIAL-EMPLOYER-GUIDE"),
            "location": "Act section 44; employer guide, records to be maintained",
        },
        "ESIC-CONT-XDOC-002": {
            "source_ids": ("ESIC-ACT-1948", "ESIC-OFFICIAL-EMPLOYER-GUIDE"),
            "location": "Act section 44; employer guide, records to be maintained",
        },
        "ESIC-CONT-XDOC-003": {
            "source_ids": ("ESIC-OFFICIAL-EMPLOYER-GUIDE",),
            "location": "Employer guide, wage and contribution records",
        },
        "ESIC-CONT-XDOC-004": {
            "source_ids": ("ESIC-OFFICIAL-EMPLOYER-GUIDE",),
            "location": "Employer guide, records to be maintained",
        },
        "ESIC-CONT-XDOC-005": {
            "source_ids": ("ESIC-ACT-1948",),
            "location": "Act section 44, contribution records",
        },
        "ESIC-CONT-XDOC-006": {
            "source_ids": ("ESIC-OFFICIAL-EMPLOYER-GUIDE",),
            "location": "Employer guide, monthly contribution records",
        },
        "ESIC-CONT-CHALLAN-001": {
            "source_ids": ("ESIC-OFFICIAL-EMPLOYER-GUIDE",),
            "location": "Employer guide, online contribution payment",
        },
        "ESIC-CONT-CHALLAN-002": {
            "source_ids": ("ESIC-OFFICIAL-EMPLOYER-GUIDE",),
            "location": "Employer guide, online contribution payment",
        },
        "ESIC-CONT-CHALLAN-003": {
            "source_ids": ("ESIC-CONTRIBUTION-RATES",),
            "location": "Official ESIC contribution page, contribution rates",
        },
        "ESIC-CONT-PAYMENT-001": {
            "source_ids": ("ESIC-OFFICIAL-EMPLOYER-GUIDE",),
            "location": "Employer guide, online contribution payment",
        },
        "ESIC-CONT-PAYMENT-002": {
            "source_ids": ("ESIC-OFFICIAL-EMPLOYER-GUIDE",),
            "location": "Employer guide, online contribution payment",
        },
        "ESIC-CONT-PAYMENT-003": {
            "source_ids": ("ESIC-OFFICIAL-EMPLOYER-GUIDE",),
            "location": "Employer guide, payment against challan",
        },
        "ESIC-CONT-PAYMENT-004": {
            "source_ids": ("ESIC-OFFICIAL-EMPLOYER-GUIDE",),
            "location": "Employer guide, payment amount",
        },
        "ESIC-CONT-PAYMENT-005": {
            "source_ids": ("ESIC-OFFICIAL-EMPLOYER-GUIDE",),
            "location": "Employer guide, payment against challan",
        },
        "ESIC-CONT-TIMING-001": {
            "source_ids": ("ESIC-CONTRIBUTION-RATES",),
            "location": "Official ESIC contribution page, Collection of Contribution; Regulations 29 and 31",
        },
        "ESIC-CONT-TIMING-002": {
            "source_ids": ("ESIC-ACT-1948", "ESIC-CONTRIBUTION-RATES"),
            "location": "Act section 85B and employer guide, delayed payment",
        },
    }
)


REMEDIATION_BY_RULE = MappingProxyType(
    {
        "ESIC-CONT-DOC-001": "Provide readable and complete evidence for the contribution period.",
        "ESIC-CONT-TIMING-001": "Verify the contribution month, payment date, and successful payment evidence.",
        "ESIC-CONT-TIMING-002": "Obtain legal review of potential additional statutory exposure; no amount is calculated.",
    }
)


def provenance_for_rule(rule_id: str) -> dict[str, object]:
    """Return a JSON-safe source and locator record for a rule."""

    item = RULE_PROVENANCE.get(rule_id, {})
    return {
        "source_ids": list(item.get("source_ids", ())),
        "location": item.get("location"),
        "source_status": "OFFICIAL_REFERENCE_CURRENTNESS_NOT_EXHAUSTIVELY_REVIEWED",
    }


def remediation_for_rule(rule_id: str) -> str | None:
    return REMEDIATION_BY_RULE.get(rule_id)
