"""MCA module registrations for the shared compliance registry contract."""

from copy import deepcopy

from core.orchestration_models import ApplicabilityStatus
from domains.mca.compliance.adt1.applicability import assess_applicability as assess_adt1_applicability
from domains.mca.compliance.adt1.schema import ADT1Context
from domains.mca.compliance.agm.applicability import assess_applicability as assess_agm_applicability
from domains.mca.compliance.agm.schema import AGMContext
from domains.mca.compliance.aoa.applicability import assess_applicability as assess_aoa_applicability
from domains.mca.compliance.aoa.schema import AOACase
from domains.mca.compliance.aoc4.schema import AOC4Context
from domains.mca.compliance.mgt7.applicability import determine_applicability
from domains.mca.compliance.mgt7.schema import AnnualReturnContext, Scope
from domains.mca.compliance.moa.applicability import assess_applicability as assess_moa_applicability
from domains.mca.compliance.moa.schema import MOAContext
from domains.mca.workflows.adt1_pipeline import run_adt1_pipeline
from domains.mca.workflows.agm_pipeline import run_agm_pipeline
from domains.mca.workflows.aoa_pipeline import run_aoa_pipeline
from domains.mca.workflows.aoc4_pipeline import run_aoc4_pipeline
from domains.mca.workflows.mgt7_pipeline import run_mgt7_pipeline
from domains.mca.workflows.moa_pipeline import run_moa_pipeline
from services.compliance_registry import ComplianceModule, ComplianceRegistry


def _typed(context, expected, evaluator, mapper):
    if not isinstance(context, expected):
        return ApplicabilityStatus.UNRESOLVED, f"Typed {expected.__name__} context is required"
    try:
        decision = evaluator(context)
        return mapper(decision)
    except (AttributeError, TypeError, ValueError) as exc:
        return ApplicabilityStatus.UNRESOLVED, f"Applicability could not be resolved: {type(exc).__name__}"


def _aoc4(context, **_):
    if not isinstance(context, AOC4Context):
        return ApplicabilityStatus.UNRESOLVED, "Typed AOC4Context is required"
    return ApplicabilityStatus.REQUIRED, "Explicit AOC-4 assessment requested; pipeline retains legal scope checks"


def _mgt(context, **_):
    return _typed(context, AnnualReturnContext, lambda c: determine_applicability(deepcopy(c)),
                  lambda d: (ApplicabilityStatus.UNRESOLVED, d.decision_basis)
                  if d.scope is Scope.UNRESOLVED else (ApplicabilityStatus.REQUIRED, d.decision_basis))


def _adt1(context, branch_clearance=None, **_):
    return _typed(context, ADT1Context, lambda c: assess_adt1_applicability(c, branch_clearance),
                  lambda d: (ApplicabilityStatus(d.status.value), d.decision_reason))


def _agm(context, **_):
    return _typed(context, AGMContext, assess_agm_applicability,
                  lambda d: (ApplicabilityStatus(d.status.value), d.reason))


def _structural(context, expected, evaluator):
    def map_result(decision):
        if decision.decision.value == "NOT_APPLICABLE":
            status = ApplicabilityStatus.NOT_REQUIRED
        elif decision.decision.value == "SUPPORTED":
            status = ApplicabilityStatus.REQUIRED
        else:
            status = ApplicabilityStatus.UNRESOLVED
        return status, decision.reason
    return _typed(context, expected, evaluator, map_result)


def _moa(context, **_):
    return _structural(context, MOAContext, assess_moa_applicability)


def _aoa(context, **_):
    return _structural(context, AOACase, assess_aoa_applicability)


def build_mca_registry() -> ComplianceRegistry:
    shared_agm = ("AGM_NOTICE", "AGM_MINUTES", "ATTENDANCE_REGISTER", "AGM_RECORDS")
    modules = (
        ComplianceModule("AOC4", "AOC-4", run_aoc4_pipeline, _aoc4, ("AOC-4",),
                         ("AOC4", "FINANCIAL_STATEMENTS", "BOARD_REPORT", "AUDITOR_REPORT", "AUDITORS_REPORT",
                          "AOC_1", "NO_AGM_STATEMENT", "AGM_EXTENSION_APPROVAL", "NON_ADOPTION_STATEMENT") + shared_agm),
        ComplianceModule("MGT7", "MGT-7 / MGT-7A", run_mgt7_pipeline, _mgt, ("MGT-7", "MGT-7A"),
                         ("MGT7", "MGT7A", "MGT7_DRAFT", "MGT7A_DRAFT", "FINANCIAL_STATEMENTS",
                          "DIRECTORS_KMP_EVIDENCE", "MEMBERS_SHAREHOLDING_EVIDENCE") + shared_agm,
                         aliases=("MGT7A",)),
        ComplianceModule("ADT1", "ADT-1", run_adt1_pipeline, _adt1, ("ADT-1",),
                         ("ADT1", "AUDITOR_CONSENT", "AUDITOR_ELIGIBILITY_CERTIFICATE", "MEMBER_AGM_RESOLUTION",
                          "BOARD_RESOLUTION", "RESOLUTION", "AGM_MINUTES", "GOVERNMENT_ORDER")),
        ComplianceModule("AGM", "Annual General Meeting", run_agm_pipeline, _agm, ("ORDINARY_SECTION_96",),
                         shared_agm + ("NOTICE_DISPATCH_PROOF", "SHORTER_NOTICE_CONSENT", "BOARD_NOTICE_APPROVAL",
                                       "EXTENSION_ORDER", "RESOLUTION", "FINANCIAL_STATEMENTS")),
        ComplianceModule("MOA", "Memorandum of Association", run_moa_pipeline, _moa, ("SCHEDULE_I_BASELINE",),
                         ("MOA", "ALTERED_MOA", "AMENDED_MOA", "RESOLUTION", "GOVERNMENT_ORDER")),
        ComplianceModule("AOA", "Articles of Association", run_aoa_pipeline, _aoa, ("SCHEDULE_I_BASELINE",),
                         ("AOA", "ALTERED_AOA", "AMENDED_AOA", "MOA", "ALTERED_MOA", "AMENDED_MOA",
                          "RESOLUTION", "GOVERNMENT_ORDER")),
    )
    return ComplianceRegistry(modules)


DEFAULT_REGISTRY = build_mca_registry()
