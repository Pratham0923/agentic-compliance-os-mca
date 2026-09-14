"""Central catalog of existing deterministic compliance pipelines.

The registry contains coordination metadata only. It deliberately owns no
statutory tests, thresholds, deadlines, or evidence sufficiency rules.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Iterable

from core.orchestration_models import ApplicabilityStatus


Pipeline = Callable[..., Any]
Applicability = Callable[..., tuple[ApplicabilityStatus, str]]


class RegistryError(ValueError):
    pass


class DuplicateComplianceError(RegistryError):
    pass


class UnknownComplianceError(RegistryError):
    pass


@dataclass(frozen=True)
class ComplianceModule:
    compliance_id: str
    display_name: str
    pipeline: Pipeline
    applicability: Applicability
    supported_branches: tuple[str, ...]
    accepted_evidence_types: tuple[str, ...]
    aliases: tuple[str, ...] = ()
    module_version: str = "1"


class ComplianceRegistry:
    def __init__(self, modules: Iterable[ComplianceModule] = ()):
        self._modules: dict[str, ComplianceModule] = {}
        self._lookup: dict[str, str] = {}
        for module in modules:
            self.register(module)

    @staticmethod
    def normalize(compliance_id: str) -> str:
        if not isinstance(compliance_id, str) or not compliance_id.strip():
            raise UnknownComplianceError("Compliance ID must be a non-empty string")
        return compliance_id.upper().replace("-", "").replace("_", "").strip()

    def register(self, module: ComplianceModule) -> None:
        canonical = self.normalize(module.compliance_id)
        keys = (canonical,) + tuple(self.normalize(alias) for alias in module.aliases)
        if canonical in self._modules or any(key in self._lookup for key in keys):
            raise DuplicateComplianceError(f"Compliance already registered: {module.compliance_id}")
        if len(set(keys)) != len(keys):
            raise DuplicateComplianceError(f"Duplicate aliases for: {module.compliance_id}")
        self._modules[canonical] = module
        for key in keys:
            self._lookup[key] = canonical

    def get(self, compliance_id: str) -> ComplianceModule:
        key = self.normalize(compliance_id)
        try:
            return self._modules[self._lookup[key]]
        except KeyError:
            raise UnknownComplianceError(f"Unsupported compliance: {compliance_id}") from None

    def resolve_pipeline(self, compliance_id: str) -> Pipeline:
        return self.get(compliance_id).pipeline

    def all(self) -> tuple[ComplianceModule, ...]:
        return tuple(self._modules[key] for key in sorted(self._modules))

    @property
    def supported_ids(self) -> tuple[str, ...]:
        return tuple(module.compliance_id for module in self.all())


def _typed(context, expected, evaluator, mapper):
    if not isinstance(context, expected):
        return ApplicabilityStatus.UNRESOLVED, f"Typed {expected.__name__} context is required"
    try:
        decision = evaluator(context)
        return mapper(decision)
    except (AttributeError, TypeError, ValueError) as exc:
        return ApplicabilityStatus.UNRESOLVED, f"Applicability could not be resolved: {type(exc).__name__}"


def _aoc4(context, **_):
    from compliances.aoc4.schema import AOC4Context
    if not isinstance(context, AOC4Context):
        return ApplicabilityStatus.UNRESOLVED, "Typed AOC4Context is required"
    return ApplicabilityStatus.REQUIRED, "Explicit AOC-4 assessment requested; pipeline retains legal scope checks"


def _mgt(context, **_):
    from copy import deepcopy
    from compliances.mgt7.schema import AnnualReturnContext, Scope
    from compliances.mgt7.applicability import determine_applicability
    return _typed(context, AnnualReturnContext, lambda c: determine_applicability(deepcopy(c)),
                  lambda d: (ApplicabilityStatus.UNRESOLVED, d.decision_basis)
                  if d.scope is Scope.UNRESOLVED else (ApplicabilityStatus.REQUIRED, d.decision_basis))


def _adt1(context, branch_clearance=None, **_):
    from compliances.adt1.schema import ADT1Context
    from compliances.adt1.applicability import assess_applicability
    return _typed(context, ADT1Context, lambda c: assess_applicability(c, branch_clearance),
                  lambda d: (ApplicabilityStatus(d.status.value), d.decision_reason))


def _agm(context, **_):
    from compliances.agm.schema import AGMContext
    from compliances.agm.applicability import assess_applicability
    return _typed(context, AGMContext, assess_applicability,
                  lambda d: (ApplicabilityStatus(d.status.value), d.reason))


def _structural(context, expected, evaluator):
    def map_result(d):
        value = d.decision.value
        if value == "NOT_APPLICABLE":
            status = ApplicabilityStatus.NOT_REQUIRED
        elif value == "SUPPORTED":
            status = ApplicabilityStatus.REQUIRED
        else:
            status = ApplicabilityStatus.UNRESOLVED
        return status, d.reason
    return _typed(context, expected, evaluator, map_result)


def _moa(context, **_):
    from compliances.moa.schema import MOAContext
    from compliances.moa.applicability import assess_applicability
    return _structural(context, MOAContext, assess_applicability)


def _aoa(context, **_):
    from compliances.aoa.schema import AOACase
    from compliances.aoa.applicability import assess_applicability
    return _structural(context, AOACase, assess_applicability)


def build_default_registry() -> ComplianceRegistry:
    from services.aoc4_pipeline import run_aoc4_pipeline
    from services.mgt7_pipeline import run_mgt7_pipeline
    from services.adt1_pipeline import run_adt1_pipeline
    from services.agm_pipeline import run_agm_pipeline
    from services.moa_pipeline import run_moa_pipeline
    from services.aoa_pipeline import run_aoa_pipeline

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


DEFAULT_REGISTRY = build_default_registry()
