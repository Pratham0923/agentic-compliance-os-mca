from domains.mca.compliance.aoc4.schema import AOC4Context

from domains.mca.evidence.document_intake import (
    validate_document_file
)


def process_document_intake(
    context: AOC4Context
) -> AOC4Context:
    """
    Process every uploaded document before extraction.
    """

    for document in context.documents:

        if not document.uploaded:
            continue

        validate_document_file(
            document
        )

    return context