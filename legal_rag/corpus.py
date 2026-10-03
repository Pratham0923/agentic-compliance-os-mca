"""Deduplicated ingestion of repository-owned official legal materials."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from typing import Any, Mapping

from legal_rag.chunking import infer_identifier, semantic_chunks
from legal_rag.models import (
    IngestionIssue, LegalChunk, LegalSource, SourceAuthorityClass,
)


class CorpusError(ValueError):
    pass


class MalformedManifestError(CorpusError):
    pass


@dataclass(frozen=True)
class _RawSource:
    module: str
    metadata: Mapping[str, Any]
    manifest_path: Path


@dataclass(frozen=True)
class LegalCorpus:
    sources: tuple[LegalSource, ...]
    chunks: tuple[LegalChunk, ...]
    source_aliases: Mapping[str, str]
    rule_sources: Mapping[str, tuple[str, ...]]
    issues: tuple[IngestionIssue, ...] = ()

    def source(self, source_id: str) -> LegalSource | None:
        canonical = self.source_aliases.get(source_id, source_id)
        return next((item for item in self.sources if item.source_id == canonical), None)

    def chunks_for_source(self, source_id: str) -> tuple[LegalChunk, ...]:
        canonical = self.source_aliases.get(source_id, source_id)
        return tuple(item for item in self.chunks if item.source_id == canonical)


class _TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        if data.strip():
            self.parts.append(data.strip())


class CorpusBuilder:
    MODULES = ("aoc4", "mgt7", "adt1", "agm", "moa", "aoa")

    def __init__(self, root: str | Path):
        self.root = Path(root).resolve()
        self._raw: list[_RawSource] = []
        self._issues: list[IngestionIssue] = []

    def ingest_manifest(self, path: str | Path, *, module: str | None = None) -> None:
        path = Path(path)
        if not path.is_absolute():
            path = self.root / path
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            raise CorpusError(f"Legal source manifest not found: {path}") from None
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise MalformedManifestError(f"Malformed legal source manifest: {path}: {exc}") from None
        if not isinstance(data, Mapping) or not isinstance(data.get("sources"), list):
            raise MalformedManifestError(f"Manifest must contain a sources array: {path}")
        inferred = module or str(data.get("compliance") or path.parent.name).upper().replace("-", "")
        for row in data["sources"]:
            if not isinstance(row, Mapping) or not row.get("source_id") or not row.get("title"):
                raise MalformedManifestError(f"Each source requires source_id and title: {path}")
            self._raw.append(_RawSource(inferred, dict(row), path))

    def ingest_rule_inventory(self, path: str | Path) -> dict[str, tuple[str, ...]]:
        path = Path(path)
        if not path.is_absolute():
            path = self.root / path
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise MalformedManifestError(f"Cannot read rule inventory {path}: {exc}") from None
        rows = data.get("rules", data if isinstance(data, list) else ())
        if not isinstance(rows, list):
            raise MalformedManifestError(f"Rule inventory must contain a rules array: {path}")
        return {str(row["rule_id"]): tuple(map(str, row.get("source_ids", ())))
                for row in rows if isinstance(row, Mapping) and row.get("rule_id")}

    def load_repository_corpus(self) -> LegalCorpus:
        rules = {}
        for module in self.MODULES:
            manifest = self.root / "domains" / "mca" / "legal" / module / "source_manifest.json"
            if manifest.exists():
                self.ingest_manifest(manifest, module=module.upper())
            registry = self.root / "domains" / "mca" / "compliance" / module / "sources.json"
            if registry.exists():
                self.ingest_manifest(registry, module=module.upper())
            inventory = self.root / "domains" / "mca" / "compliance" / module / "rule_inventory.json"
            if inventory.exists():
                rules.update(self.ingest_rule_inventory(inventory))
        esic_manifest = self.root / "domains" / "esic" / "legal" / "source_manifest.json"
        if esic_manifest.exists():
            self.ingest_manifest(esic_manifest, module="ESIC.CONTRIBUTION")
        esic_inventory = (
            self.root
            / "domains"
            / "esic"
            / "compliance"
            / "contribution"
            / "rule_inventory.json"
        )
        if esic_inventory.exists():
            rules.update(self.ingest_rule_inventory(esic_inventory))
        return self.build(rules)

    def _path(self, raw: _RawSource) -> Path | None:
        value = raw.metadata.get("local_file")
        if not value:
            return None
        value = Path(str(value))
        candidates = [self.root / value, raw.manifest_path.parent / value,
                      self.root / "domains" / "mca" / "legal" / raw.module.lower() / value]
        return next((candidate.resolve() for candidate in candidates if candidate.is_file()), None)

    @staticmethod
    def _dedup_key(raw: _RawSource, path: Path | None) -> str:
        metadata = raw.metadata
        if metadata.get("sha256"):
            return f"sha:{str(metadata['sha256']).lower()}"
        url = metadata.get("source_url") or metadata.get("url") or metadata.get("resolved_url")
        if url:
            return "url:" + str(url).strip().lower().replace("www.", "")
        if path:
            return "path:" + str(path).lower()
        return f"logical:{raw.module}:{metadata['source_id']}"

    @staticmethod
    def _authority(rows: list[_RawSource]) -> SourceAuthorityClass:
        statuses = " ".join(str(row.metadata.get("status") or row.metadata.get("retrieval_status") or "")
                            for row in rows).upper()
        authorities = " ".join(str(row.metadata.get("source_authority") or row.metadata.get("authority") or "")
                               for row in rows).upper()
        if any(token in statuses for token in (
                "REJECTED", "NEEDS_LEGAL_REVIEW", "NOT_OPERATIVE", "UNVERIFIED", "HISTORICAL_NOT")):
            return SourceAuthorityClass.UNAVAILABLE_UNVERIFIED
        if any(token in authorities for token in ("MCA", "MINISTRY OF CORPORATE AFFAIRS", "GOVERNMENT OF INDIA",
                                                   "INDIA CODE", "GAZETTE", "ESIC",
                                                   "EMPLOYEES' STATE INSURANCE")):
            return SourceAuthorityClass.AUTHORITATIVE
        return SourceAuthorityClass.EXPLANATORY

    @staticmethod
    def _source_type(title: str) -> str:
        value = title.upper()
        if "ACT" in value:
            return "ACT"
        if "RULE" in value:
            return "RULES"
        if "FORM" in value or "INSTRUCTION" in value:
            return "FORM_OR_INSTRUCTION"
        if "CIRCULAR" in value:
            return "CIRCULAR"
        if "NOTIFICATION" in value or "G.S.R" in value or "GSR" in value:
            return "NOTIFICATION"
        return "OFFICIAL_MATERIAL"

    @staticmethod
    def _date(metadata):
        return (metadata.get("notification_date") or metadata.get("publication_date") or
                metadata.get("source_date") or metadata.get("retrieved_on"))

    def build(self, rule_sources: Mapping[str, tuple[str, ...]] | None = None) -> LegalCorpus:
        paths = {id(raw): self._path(raw) for raw in self._raw}
        # A URL-backed alias without its own local_file may reuse an identical official artifact.
        by_url = {}
        sha_by_url = {}
        for raw in self._raw:
            url = raw.metadata.get("source_url") or raw.metadata.get("url") or raw.metadata.get("resolved_url")
            if url and paths[id(raw)]:
                normalized_url = str(url).strip().lower().replace("www.", "")
                by_url[normalized_url] = paths[id(raw)]
                if raw.metadata.get("sha256"):
                    sha_by_url[normalized_url] = str(raw.metadata["sha256"]).lower()
        for raw in self._raw:
            if paths[id(raw)] is None:
                url = raw.metadata.get("source_url") or raw.metadata.get("url") or raw.metadata.get("resolved_url")
                paths[id(raw)] = by_url.get(str(url).strip().lower().replace("www.", "")) if url else None

        act_artifact = next(((paths[id(raw)], str(raw.metadata.get("sha256") or "").lower())
                             for raw in self._raw
                             if paths[id(raw)] and "COMPANIES ACT, 2013" in str(raw.metadata.get("title", "")).upper()
                             and raw.metadata.get("sha256")), (None, ""))
        fallback_sha = {}
        for raw in self._raw:
            if (paths[id(raw)] is None and act_artifact[0] and
                    "COMPANIES ACT, 2013" in str(raw.metadata.get("title", "")).upper()):
                paths[id(raw)] = act_artifact[0]
                fallback_sha[id(raw)] = act_artifact[1]

        groups: dict[str, list[_RawSource]] = {}
        for raw in self._raw:
            url = raw.metadata.get("source_url") or raw.metadata.get("url") or raw.metadata.get("resolved_url")
            normalized_url = str(url).strip().lower().replace("www.", "") if url else None
            key = (f"sha:{fallback_sha[id(raw)]}" if id(raw) in fallback_sha else
                   f"sha:{sha_by_url[normalized_url]}" if normalized_url in sha_by_url
                   else self._dedup_key(raw, paths[id(raw)]))
            groups.setdefault(key, []).append(raw)

        sources, chunks, aliases = [], [], {}
        for key in sorted(groups):
            rows = groups[key]
            identifiers = tuple(sorted({str(row.metadata["source_id"]) for row in rows}))
            canonical = identifiers[0]
            for identifier in identifiers:
                aliases[identifier] = canonical
            paths_in_group = [paths[id(row)] for row in rows if paths[id(row)]]
            path = paths_in_group[0] if paths_in_group else None
            primary = rows[0].metadata
            title = str(primary["title"])
            authority = str(primary.get("source_authority") or primary.get("authority") or "Unverified authority")
            authority_class = self._authority(rows)
            source = LegalSource(
                canonical, title, self._source_type(title), authority, authority_class,
                str(path.relative_to(self.root)) if path and path.is_relative_to(self.root) else str(path) if path else None,
                str(primary.get("source_url") or primary.get("url") or primary.get("resolved_url") or "") or None,
                identifiers, tuple(sorted({row.module for row in rows})),
                str(primary.get("source_version_or_notification") or primary.get("notification") or "") or None,
                str(self._date(primary) or "") or None,
                str(primary.get("effective_from") or "") or None,
                str(primary.get("effective_to") or "") or None,
                str(primary.get("sha256") or "") or None,
                str(primary.get("status") or primary.get("retrieval_status") or "") or None,
                str(primary.get("limits") or primary.get("supersession_amendment_notes") or "") or None,
                {"dedup_key": key},
            )
            sources.append(source)
            if not path:
                for row in rows:
                    if row.metadata.get("local_file"):
                        self._issues.append(IngestionIssue(
                            "MISSING_SOURCE_FILE", "Manifest source file is missing",
                            str(row.metadata["source_id"]), str(row.metadata["local_file"])))
                continue
            chunks.extend(self._extract_chunks(source, rows, path))

        canonical_rules = {
            rule_id: tuple(dict.fromkeys(aliases.get(source_id, source_id) for source_id in source_ids))
            for rule_id, source_ids in (rule_sources or {}).items()
        }
        unique_chunks = {item.chunk_id: item for item in chunks}
        return LegalCorpus(tuple(sources), tuple(sorted(unique_chunks.values(), key=lambda x: x.chunk_id)),
                           aliases, canonical_rules, tuple(self._issues))

    def _extract_chunks(self, source: LegalSource, rows: list[_RawSource], path: Path):
        suffix = path.suffix.lower()
        if suffix == ".pdf":
            return self._pdf_chunks(source, rows, path)
        if suffix in {".html", ".htm"}:
            parser = _TextExtractor()
            parser.feed(path.read_text(encoding="utf-8", errors="replace"))
            return self._text_chunks(source, "\n\n".join(parser.parts), infer_identifier(source.title), None, path.name)
        if suffix == ".md":
            text = path.read_text(encoding="utf-8", errors="replace")
            sections = re.split(r"(?m)(?=^#{1,6}\s+)", text)
            chunks = []
            for section in sections:
                heading = re.match(r"(?m)^#{1,6}\s+(.+?)\s*$", section)
                if not heading:
                    continue
                body = section[heading.end():].strip()
                if body:
                    title = heading.group(1).strip()
                    chunks.extend(self._text_chunks(
                        source, body, title, None, f"{path.name} § {title}"
                    ))
            if chunks:
                return chunks
            return self._text_chunks(source, text, infer_identifier(source.title), None, path.name)
        if suffix in {".json", ".txt"}:
            text = path.read_text(encoding="utf-8", errors="replace")
            return self._text_chunks(source, text, infer_identifier(source.title), None, path.name)
        self._issues.append(IngestionIssue("UNSUPPORTED_SOURCE_FORMAT", "Source format is not indexed",
                                           source.source_id, str(path)))
        return []

    def _pdf_chunks(self, source, rows, path):
        try:
            from pypdf import PdfReader
            reader = PdfReader(str(path))
            page_text = [(page.extract_text() or "") for page in reader.pages]
        except Exception as exc:
            self._issues.append(IngestionIssue("SOURCE_EXTRACTION_ERROR",
                f"PDF extraction failed: {type(exc).__name__}: {exc}", source.source_id, str(path)))
            return []
        tasks = set()
        for row in rows:
            for locator, pages in (row.metadata.get("locators") or {}).items():
                if isinstance(pages, int):
                    pages = [pages]
                if isinstance(pages, list):
                    for page in pages:
                        if isinstance(page, int) and 1 <= page <= len(page_text):
                            tasks.add((str(locator).replace("_", " "), page))
            identifier = infer_identifier(str(row.metadata.get("title", "")))
            if identifier:
                numbers = re.findall(r"\b\d{1,3}\b", identifier)
                for number in numbers[:4]:
                    pattern = re.compile(rf"(?m)(?:^|\n)\s*{re.escape(number)}\.\s")
                    matches = [index + 1 for index, text in enumerate(page_text) if pattern.search(text)]
                    # Consolidated Acts contain an early table of contents; the
                    # final heading occurrence is the enacted section body.
                    match_page = matches[-1] if matches else None
                    if match_page:
                        tasks.add((identifier, match_page))
        if not tasks and page_text:
            tasks.add((infer_identifier(source.title) or source.title, 1))
        chunks = []
        for identifier, page in sorted(tasks, key=lambda item: (item[1], item[0])):
            chunks.extend(self._text_chunks(source, page_text[page - 1], identifier, page,
                                            f"PDF page {page}"))
        return chunks

    def _text_chunks(self, source, text, identifier, page, location):
        output = []
        for index, passage in enumerate(semantic_chunks(text), 1):
            digest = sha256(f"{source.source_id}|{identifier}|{page}|{passage}".encode()).hexdigest()
            output.append(LegalChunk(
                digest, source.source_id, source.title, source.source_type,
                source.issuing_authority, source.authority_class, passage, identifier,
                page, f"{location}; chunk {index}", source.source_path, source.source_date,
                source.version, source.effective_from, source.effective_to,
                source.modules, source.source_aliases,
            ))
        return output


def build_default_corpus(root: str | Path | None = None) -> LegalCorpus:
    repository = Path(root) if root else Path(__file__).resolve().parents[1]
    return CorpusBuilder(repository).load_repository_corpus()
