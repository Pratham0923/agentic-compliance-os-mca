"""Orchestration for ESIC contribution document intake."""

from domains.esic.compliance.contribution.document_intake import (
    validate_document_file,
)


def process_document_intake(context):
    """Validate every uploaded ESIC contribution document."""

    for document in context.documents:
        if not document.uploaded:
            continue

        validate_document_file(document)

    return context