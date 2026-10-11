"""Native ACOS envelope; structured evidence is not verified document extraction."""
from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any
from core.models import DocumentRecord
from .privacy import public_document_id


@dataclass
class EPFOAssessmentContext:
    context: dict[str, Any] = field(default_factory=dict)
    evidence: dict[str, Any] = field(default_factory=dict)
    documents: list = field(default_factory=list)

    @classmethod
    def from_mapping(cls, value):
        if not isinstance(value, dict):
            raise ValueError("EPFO input must be an object with context and evidence objects")
        if set(value) - {"context", "evidence"}:
            raise ValueError("EPFO input accepts only context and evidence")
        context, evidence = value.get("context", {}), value.get("evidence", {})
        if not isinstance(context, dict) or not isinstance(evidence, dict):
            raise ValueError("EPFO context and evidence must be objects")
        documents = []
        raw_documents = evidence.get("_documents", [])
        if isinstance(raw_documents, list):
            for doc in raw_documents:
                if not isinstance(doc, dict) or not isinstance(doc.get("document_type"), str) or not doc.get("document_id"):
                    continue
                role = doc["document_type"].removeprefix("EPFO_")
                from .evidence.document_types import is_supported_document_type
                if is_supported_document_type(role):
                    documents.append(DocumentRecord(
                        document_id=public_document_id(doc["document_id"]), document_type="EPFO_" + role,
                        metadata={"source": "USER_SUPPLIED_STRUCTURED_REFERENCE"}))
        return cls(deepcopy(context), deepcopy(evidence), documents)
