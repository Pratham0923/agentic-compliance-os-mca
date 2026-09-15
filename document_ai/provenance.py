"""Helpers for attaching location provenance to extracted layout objects."""

from .models import BoundingBox, Provenance


def native_provenance(
    document_sha256: str,
    page_number: int,
    bounding_box: BoundingBox,
    block_index: int,
) -> Provenance:
    return Provenance(
        document_sha256=document_sha256,
        page_number=page_number,
        bounding_box=bounding_box,
        block_index=block_index,
        extraction_method="PYMUPDF_NATIVE",
    )
