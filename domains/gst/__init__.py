"""
GST Domain Package.

Provides domain definitions, shared context structures, and module registries
for deterministic GST compliance evaluations.
"""

from domains.gst.context import GSTContext
from domains.gst.registry import DEFAULT_REGISTRY, build_gst_registry

__all__ = [
    "GSTContext",
    "build_gst_registry",
    "DEFAULT_REGISTRY",
]