"""Domain-neutral compliance registry contracts.

Concrete registrations live under their domain package. MCA registrations are
provided by :mod:`domains.mca.registry`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Iterable

from core.compliance_domains import ComplianceDomain


Pipeline = Callable[..., Any]
Applicability = Callable[..., tuple[Any, str]]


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
    domain: ComplianceDomain | str = ComplianceDomain.MCA
    canonical_local_id: str | None = None

    @property
    def canonical_id(self) -> str:
        domain = ComplianceDomain.parse(self.domain)
        return f"{domain.value}.{ComplianceRegistry.normalize_local(self.canonical_local_id or self.compliance_id)}"

    @property
    def supported_evidence_roles(self) -> tuple[str, ...]:
        return self.accepted_evidence_types

    @property
    def version(self) -> str:
        return self.module_version


class ComplianceRegistry:
    def __init__(self, modules: Iterable[ComplianceModule] = ()):
        self._modules: dict[str, ComplianceModule] = {}
        self._lookup: dict[str, str] = {}
        for module in modules:
            self.register(module)

    @staticmethod
    def normalize_local(compliance_id: str) -> str:
        if not isinstance(compliance_id, str) or not compliance_id.strip():
            raise UnknownComplianceError("Compliance ID must be a non-empty string")
        return compliance_id.upper().replace("-", "").replace("_", "").strip()

    @classmethod
    def normalize(cls, compliance_id: str) -> str:
        if not isinstance(compliance_id, str) or not compliance_id.strip():
            raise UnknownComplianceError("Compliance ID must be a non-empty string")
        value = compliance_id.strip()
        if "." not in value:
            return cls.normalize_local(value)
        domain, local = value.split(".", 1)
        try:
            parsed = ComplianceDomain.parse(domain)
        except ValueError as exc:
            raise UnknownComplianceError(str(exc)) from None
        return f"{parsed.value}.{cls.normalize_local(local)}"

    def register(self, module: ComplianceModule) -> None:
        domain = ComplianceDomain.parse(module.domain)
        local = self.normalize_local(module.compliance_id)
        canonical = module.canonical_id
        aliases = tuple(self.normalize_local(alias) for alias in module.aliases)
        qualified_aliases = tuple(f"{domain.value}.{alias}" for alias in aliases)
        local_keys = (local,) + aliases
        keys = (canonical,) + qualified_aliases + local_keys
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

    @property
    def canonical_ids(self) -> tuple[str, ...]:
        return tuple(module.canonical_id for module in self.all())

    def for_domain(self, domain: ComplianceDomain | str) -> tuple[ComplianceModule, ...]:
        parsed = ComplianceDomain.parse(domain)
        return tuple(module for module in self.all()
                     if ComplianceDomain.parse(module.domain) is parsed)
