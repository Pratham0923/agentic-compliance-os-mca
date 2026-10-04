"""ESIC compliance registry."""

from core.orchestration_models import ApplicabilityStatus

from domains.esic.compliance.contribution.applicability import (
    ApplicabilityDecision,
    assess_applicability,
)
from domains.esic.compliance.contribution.schema import (
    ContributionContext,
)
from domains.esic.workflows.contribution_pipeline import (
    run_contribution_pipeline,
)
from domains.esic.workflows.document_contribution_pipeline import (
    run_document_contribution_pipeline,
)

from services.compliance_registry import (
    ComplianceModule,
    ComplianceRegistry,
)


def _run_contribution(context):
    """Use the native document workflow whenever ESIC evidence is attached."""

    if isinstance(context, ContributionContext) and context.documents:
        return run_document_contribution_pipeline(context)
    return run_contribution_pipeline(context)


def _contribution_applicability(context, **_):
    """Adapt ESIC contribution applicability to the shared registry."""

    if not isinstance(context, ContributionContext):
        return (
            ApplicabilityStatus.UNRESOLVED,
            "Typed ContributionContext is required",
        )

    try:
        decision = assess_applicability(context)

        if decision.decision is ApplicabilityDecision.SUPPORTED:
            return (
                ApplicabilityStatus.REQUIRED,
                decision.reason,
            )

        if decision.decision is ApplicabilityDecision.NOT_APPLICABLE:
            return (
                ApplicabilityStatus.NOT_REQUIRED,
                decision.reason,
            )

        return (
            ApplicabilityStatus.UNRESOLVED,
            decision.reason,
        )

    except (AttributeError, TypeError, ValueError) as exc:
        return (
            ApplicabilityStatus.UNRESOLVED,
            f"Applicability could not be resolved: "
            f"{type(exc).__name__}",
        )


def build_esic_registry() -> ComplianceRegistry:
    """Build the ESIC compliance registry."""

    modules = (
        ComplianceModule(
            "CONTRIBUTION",
            "ESIC Contribution",
            _run_contribution,
            _contribution_applicability,
            ("ESIC.CONTRIBUTION",),
            (
                "ESIC_EMPLOYEE_REGISTER",
                "ESIC_MONTHLY_CONTRIBUTION",
                "ESIC_CHALLAN",
                "ESIC_PAYMENT_PROOF",
            ),
            domain="ESIC",
        ),
    )

    return ComplianceRegistry(modules)


DEFAULT_REGISTRY = build_esic_registry()