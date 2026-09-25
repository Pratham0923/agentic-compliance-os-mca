# Phase J: Legal RAG Architecture

## Scope and authority boundary

Legal RAG explains and grounds deterministic MCA results. It is a retrieval and explanation subsystem, not a compliance engine.

```text
Deterministic rule or finding
  -> rule/source metadata lookup
  -> authoritative repository corpus
  -> local hybrid retrieval and ranking
  -> exact retrieved passage
  -> grounded explanation and citations
```

The deterministic compliance engines remain the sole authority for applicability, PASS, FAIL, REVIEW, readiness, critic findings, remediation, and human-review state. Retrieval cannot change those objects. The LLM is never treated as a legal source and cannot add provisions or citations.

If no authoritative repository passage supports a question, the service returns `INSUFFICIENT_LEGAL_SOURCE`. Ambiguous queries and overlapping/conflicting versions return `LEGAL_SOURCE_REVIEW_REQUIRED` instead of selecting a legal answer silently.

## Authoritative corpus policy

The Phase J corpus is built only from source registries, manifests, and files already committed for the six MCA modules:

- Companies Act, 2013 materials from India Code or other government sources
- Companies Rules and official Gazette notifications
- official MCA forms and instruction material when retained and verified
- MCA notifications and circular metadata already present in module inventories
- official source manifests used during module legal verification

Random blogs and secondary legal sites are not ingested. Sources are classified as:

- `AUTHORITATIVE`: verified official government, MCA, Gazette, or India Code material
- `EXPLANATORY`: retained contextual material that is not statutory authority
- `UNAVAILABLE_UNVERIFIED`: missing, rejected, mismatched, historical-not-current, non-operative, or unresolved material

Only `AUTHORITATIVE` chunks are eligible for grounded answers by default. Other classes remain visible for audit and future legal review.

EPFO, ESIC, and GST have no legal corpus or rules in Phase J. Retrieval for those domains returns `INSUFFICIENT_LEGAL_SOURCE`.

## Ingestion and deduplication

`CorpusBuilder` reads each module's `domains/mca/compliance/<module>/sources.json`, available `domains/mca/legal/<module>/source_manifest.json`, and `rule_inventory.json`.

Source files are referenced in place and are not copied. Equivalent artifacts are deduplicated using retained SHA-256 metadata, normalized official URLs, and resolved repository paths. Module-local source IDs are preserved as aliases, so identifiers such as `CA2013-S137`, `ADT-S01`, `AGM-S01`, `MOA-S01`, and `AOA-S01` can resolve to a shared Companies Act artifact without indexing duplicate PDF bytes.

Malformed manifests fail explicitly. A declared local file that does not exist produces a `MISSING_SOURCE_FILE` ingestion issue and no fabricated text chunk.

Each `LegalSource` preserves title, source type, issuing authority, authority classification, local path, official URL, aliases, modules, version/notification, source date, effective dates, status, SHA-256, and limitations when available.

## Extraction and semantic chunking

PDF text is extracted locally with the existing PDF dependency. Manifests' one-based page locators are retained. Section-specific registry entries without a local path reuse the matching retained official Act artifact and locate the enacted section heading; early table-of-contents matches are deliberately skipped.

HTML, JSON, text, and Markdown legal artifacts can also be read locally. Chunking prefers boundaries for sections, rules, provisos, sub-rules, forms, and paragraphs. Large passages are bounded without discarding their exact extracted text.

Every `LegalChunk` retains:

- source ID and all source aliases
- source title, type, authority, and authority class
- exact extracted text
- section/rule/form identifier
- physical page and location
- source path
- version, source date, and effective dates
- associated MCA modules

## Retrieval and ranking

The baseline retriever is entirely local and requires no vector database or paid API. It combines:

1. domain and authoritative-source filtering;
2. exact source-ID resolution;
3. deterministic rule-ID to source-ID links from rule inventories;
4. compliance-module metadata signals;
5. BM25-style keyword scoring over titles, identifiers, and exact text;
6. deterministic reranking and stable chunk-ID tie breaking.

Rule/source links receive much stronger ranking weight than broad text similarity. This makes a finding carrying `rule_id=AOC4-DATE-AGM-001` resolve through its recorded sources before general semantic matches.

General questions use topic terms plus inferred module metadata. A query must match enough distinctive corpus terms to avoid accidental answers based only on generic words such as “law” or “rule.” Very short ambiguous questions are routed to legal-source review.

`EmbeddingProvider` is an optional interface for a future local or hosted embedding implementation. Baseline ingestion, retrieval, tests, and demos do not require embeddings.

## Citations

`LegalCitation` objects are created only from retrieved chunks, never from model output. Each citation exposes:

- real repository source ID
- source title and issuing authority
- authority classification
- section/rule/form identifier
- page and location when available
- retrieved quoted passage
- repository source path
- source/effective dates when available

An exact alias requested by the caller is retained in the citation. Retrieval failure produces no citation. The quoted passage is a bounded substring of the indexed exact text.

## Version ambiguity

Source date, version, effective-from, and effective-to metadata are preserved without inferring missing dates. When a query asks for a current/latest version, amendment, threshold, or effective date and the top results contain different effective versions, the retriever returns `LEGAL_SOURCE_REVIEW_REQUIRED` and lists the conflicting source versions. It does not silently choose the newest document.

## Grounded explanations

`LegalRAGService` supports two modes:

- `DETERMINISTIC_TEMPLATE`: formats the deterministic finding or question with a retrieved official passage and citation metadata; requires no LLM.
- `OPTIONAL_LLM`: asks a Phase I `LLMProvider` to summarize only the retrieved passages. Citation objects still come from retrieval. Provider errors, tool calls, or empty responses fall back to the deterministic template.

Both modes set `deterministic_result_unchanged=true`.

## Conversational integration

The controlled Phase I tool registry now includes:

- `get_legal_basis`
- `search_legal_sources`
- `explain_finding_with_sources`
- `get_rule_source`

For an active assessment, `get_legal_basis` selects an existing deterministic finding—prioritizing FAIL before REVIEW—and retrieves sources using its exact rule ID and any attached source IDs. A general legal question can search without an assessment, but cannot create a compliance result.

The conversational sequence is therefore:

```text
User asks why a result is NOT_READY
  -> Phase I assessment/findings tool
  -> deterministic explanation
User asks for the legal basis
  -> Phase J legal tool
  -> official passage and citation
  -> grounded natural-language explanation
```

Tool-call loop limits, argument validation, session references, privacy-safe audit summaries, and provider failure handling remain inherited from Phase I.

## Benchmark and failure behavior

`legal_rag/benchmark.json` contains three questions for each implemented MCA module plus explicit no-answer cases. It measures:

- top-1 source hit
- top-k source hit
- citation correctness
- no-answer correctness

The benchmark deliberately mixes rule-aware and general retrieval questions. Metrics are computed from actual retrieved source aliases and citation objects; they are not hard-coded.

Phase J intentionally excludes frontend/API product work, authentication, production persistence/vector databases, document export, deployment, and all EPFO/ESIC/GST legal rules.
