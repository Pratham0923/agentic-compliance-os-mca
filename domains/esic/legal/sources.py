"""Official ESIC legal references used by deterministic contribution rules."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ESICLegalSource:
    source_id: str
    title: str
    authority: str
    source_type: str
    publication_or_effective_date: str | None
    url: str
    version: str
    status: str
    limits: str


SOURCES = (
    ESICLegalSource(
        source_id="ESIC-ACT-1948",
        title="Employees' State Insurance Act, 1948",
        authority="Employees' State Insurance Corporation",
        source_type="ACT",
        publication_or_effective_date="1948-04-19",
        url="https://esic.gov.in/Publications/ESIAct1948Amendedupto010610.htm",
        version="Official ESIC-hosted consolidated Act page",
        status="OFFICIAL_REFERENCE_RETRIEVED_2026-10-03",
        limits="The hosted consolidation's amendment cut-off must be checked for later amendments.",
    ),
    ESICLegalSource(
        source_id="ESIC-OFFICIAL-EMPLOYER-GUIDE",
        title="A Guide for Employers",
        authority="Employees' State Insurance Corporation",
        source_type="OFFICIAL_GUIDANCE",
        publication_or_effective_date=None,
        url="https://www.esic.gov.in/attachments/publicationfile/6f673bcd3d6110170f790d2909767b4f.pdf",
        version="Official ESIC-hosted PDF; retrieved 2026-10-03",
        status="OFFICIAL_REFERENCE_RETRIEVED_2026-10-03",
        limits="The PDF's publication date and exhaustive currentness were not established; obtain legal review before production use.",
    ),
    ESICLegalSource(
        source_id="ESIC-CONTRIBUTION-RATES",
        title="ESIC Official Contribution Rates and Collection Guidance",
        authority="Employees' State Insurance Corporation",
        source_type="OFFICIAL_GUIDANCE",
        publication_or_effective_date="2019-07-01",
        url="https://www.esic.gov.in/contribution",
        version="Official ESIC contribution page; retrieved 2026-10-03",
        status="VERIFIED_WITH_LIMITS",
        limits="ESIC states rates are revised from time to time. Recheck this official page and subsequent notifications for periods or decisions after retrieval.",
    ),
)

SOURCES_BY_ID = {source.source_id: source for source in SOURCES}
