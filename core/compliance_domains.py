"""Stable domain identifiers for the enterprise compliance platform."""

from __future__ import annotations

from enum import Enum


class ComplianceDomain(str, Enum):
    """Known compliance domains with MCA and ESIC registered pipelines."""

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


IMPLEMENTED_DOMAINS = (ComplianceDomain.MCA, ComplianceDomain.ESIC)
FUTURE_DOMAINS = (ComplianceDomain.EPFO, ComplianceDomain.GST)
