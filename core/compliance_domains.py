"""Stable domain identifiers for the enterprise compliance platform."""

from __future__ import annotations

from enum import Enum


class ComplianceDomain(str, Enum):
    """Known platform domains; only MCA has registered pipelines in Phase I."""

    MCA = "MCA"
    EPFO = "EPFO"
    ESIC = "ESIC"
    GST = "GST"

    @classmethod
    def parse(cls, value: "ComplianceDomain | str | None") -> "ComplianceDomain":
        if value is None:
            return cls.MCA
        if isinstance(value, cls):
            return value
        try:
            return cls(str(value).strip().upper())
        except ValueError:
            raise ValueError(f"Unsupported compliance domain: {value}") from None


IMPLEMENTED_DOMAINS = (ComplianceDomain.MCA,)
FUTURE_DOMAINS = (ComplianceDomain.EPFO, ComplianceDomain.ESIC, ComplianceDomain.GST)
