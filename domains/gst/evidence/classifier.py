"""Document-role classification helpers for GST evidence intake."""

from domains.gst.evidence.document_roles import GSTDocumentRole, normalize_role_name


def classify_gst_document(raw_role: str | GSTDocumentRole) -> GSTDocumentRole:
    """Return the canonical GST role for a document role or portal label."""
    return normalize_role_name(raw_role)