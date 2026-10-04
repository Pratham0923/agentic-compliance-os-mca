"""Platform-wide compliance registry combining implemented domains."""

from __future__ import annotations

from domains.esic.registry import DEFAULT_REGISTRY as ESIC_REGISTRY
from domains.gst.registry import DEFAULT_REGISTRY as GST_REGISTRY
from domains.mca.registry import DEFAULT_REGISTRY as MCA_REGISTRY
from services.compliance_registry import ComplianceModule, ComplianceRegistry


def build_platform_registry() -> ComplianceRegistry:
    """Build one collision-checked registry for every implemented domain."""

    modules: list[ComplianceModule] = []
    modules.extend(MCA_REGISTRY.all())
    modules.extend(GST_REGISTRY.all())
    modules.extend(ESIC_REGISTRY.all())
    return ComplianceRegistry(modules)


DEFAULT_REGISTRY = build_platform_registry()
