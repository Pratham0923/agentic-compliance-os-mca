"""Bounded, process-local extraction cache.

Only structured extraction results are cached. Compliance decisions are never
cached, and the key includes the document digest, engine version and config.
"""
from __future__ import annotations

from dataclasses import asdict
import hashlib
import json
from threading import RLock
from typing import Any

from .ingestion import ExtractionConfig, validate_and_hash
from .models import DocumentExtractionResult


class ExtractionCache:
    def __init__(self, max_entries: int = 128):
        self.max_entries = max_entries
        self._items: dict[str, DocumentExtractionResult] = {}
        self._lock = RLock()

    def key_for(self, path: str, config: ExtractionConfig) -> str:
        _, metadata = validate_and_hash(path, config)
        payload = {"sha256": metadata.sha256, "engine": config.engine_version,
                   "config": asdict(config)}
        return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()

    def get(self, key: str) -> DocumentExtractionResult | None:
        with self._lock:
            return self._items.get(key)

    def put(self, key: str, result: DocumentExtractionResult) -> None:
        with self._lock:
            if len(self._items) >= self.max_entries:
                self._items.pop(next(iter(self._items)))
            self._items[key] = result

    def clear(self) -> None:
        with self._lock:
            self._items.clear()


def extract_document_cached(path: str, *, config: ExtractionConfig | None = None,
                            ocr_provider: Any = None, cache: ExtractionCache | None = None) -> DocumentExtractionResult:
    from .pipeline import extract_document
    config = config or ExtractionConfig()
    cache = cache or ExtractionCache()
    try:
        key = cache.key_for(path, config)
    except Exception:
        return extract_document(path, config=config, ocr_provider=ocr_provider)
    cached = cache.get(key)
    if cached is not None:
        return cached
    result = extract_document(path, config=config, ocr_provider=ocr_provider)
    if result.succeeded:
        cache.put(key, result)
    return result
