"""Orchestration for ESIC contribution evidence extraction."""

from domains.esic.compliance.contribution.evidence_extraction import (
    extract_all_esic_documents,
)


def extract_all_contribution_documents(context):
    """Extract evidence from all ESIC contribution documents."""

    return extract_all_esic_documents(context)