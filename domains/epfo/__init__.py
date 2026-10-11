"""
EPFO Compliance Domain.

Employer-side EPFO compliance V1.

Supported compliance modules:
- EPFO.REGISTRATION
- EPFO.FORM5A
- EPFO.UAN
- EPFO.ECR
- EPFO.CONTRIBUTION
"""

__all__ = [
    "EPFO_COMPLIANCE_REGISTRY",
    "get_compliance",
    "list_compliances",
    "assess_epfo",
]


def __getattr__(name):
    # Reading the feature switch must not import optional execution code.
    if name == "assess_epfo":
        from .orchestration import assess_epfo
        return assess_epfo
    if name in __all__:
        from . import registry
        return getattr(registry, name)
    raise AttributeError(name)
