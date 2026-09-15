"""Strict JSON boundary for existing compliance dataclasses, not a new model."""
from dataclasses import MISSING, fields, is_dataclass
from datetime import date, datetime, time
from decimal import Decimal, InvalidOperation
from enum import Enum
import json
from pathlib import Path
import types
from typing import Literal, TypeVar, Union, get_args, get_origin, get_type_hints

from core.models import DocumentRecord
from domains.mca.compliance.aoc4.schema import AOC4Context
from domains.mca.compliance.mgt7.schema import AnnualReturnContext, AnnualReturnForm
from domains.mca.compliance.adt1.schema import ADT1Context
from domains.mca.compliance.adt1.document_intake import DocumentType, intake_document
from domains.mca.compliance.mgt7.document_intake import validate_mgt_document_file
from domains.mca.evidence.document_intake import validate_document_file
from domains.mca.compliance.agm.schema import AGMContext, EvidenceDocument as AGMDocument, Fact as AGMFact, DataState as AGMDataState, Schedule as AGMSchedule, DocumentType as AGMDocumentType
from domains.mca.compliance.agm.document_intake import intake_document as intake_agm
from domains.mca.compliance.moa.schema import (MOAContext, EvidenceDocument as MOADocument,
                                    DocumentType as MOADocumentType, Fact as MOAFact,
                                    DataState as MOADataState, Truth as MOATruth,
                                    Schedule as MOASchedule)
from domains.mca.compliance.aoa.schema import (AOACase, EvidenceDocument as AOADocument,
                                    DocumentType as AOADocumentType, Fact as AOAFact,
                                    DataState as AOADataState, Truth as AOATruth,
                                    Schedule as AOASchedule, Completeness as AOACompleteness,
                                    IndependentEvidence as AOAIndependentEvidence,
                                    EvidenceConflict as AOAEvidenceConflict)
from domains.mca.compliance.aoa.document_intake import intake_document as intake_aoa, IntakeStatus as AOAIntakeStatus
from domains.mca.compliance.aoa.evidence_extraction import extract_document as extract_aoa, merge_evidence as merge_aoa_evidence


class CaseInputError(ValueError):
    """An actionable case-file or declaration error."""


CONTEXT_TYPES = {'aoc4': AOC4Context, 'mgt7': AnnualReturnContext, 'adt1': ADT1Context,
                 'agm': AGMContext, 'moa': MOAContext, 'aoa': AOACase}
INPUT_FIELDS = {
    'agm': {'context_id', 'declared', 'evaluation_date', 'legal_regime_date'},
    'aoc4': {'company', 'filing', 'agm', 'financial_statement_signatories',
             'board_report_signatories', 'auditor', 'group_structure', 'reporting', 'evaluation_date'},
    'mgt7': {'declared', 'requested_form', 'form_version', 'evaluation_date', 'filing_type', 'previous_return_srn'},
    'adt1': {'declared', 'form_version', 'evaluation_date', 'requested_filing_date', 'legal_regime_date'},
    'moa': {'context_id', 'declared', 'evaluation_date', 'legal_regime_date'},
    'aoa': {'case_id', 'declared'},
}
DOCUMENT_TYPES = {
    'agm': {d.value for d in AGMDocumentType},
    'aoc4': {'FINANCIAL_STATEMENTS', 'BOARD_REPORT', 'AUDITORS_REPORT', 'AOC_1',
             'NO_AGM_STATEMENT', 'AGM_EXTENSION_APPROVAL', 'NON_ADOPTION_STATEMENT'},
    'mgt7': {'MGT7_DRAFT', 'MGT7A_DRAFT', 'AGM_RECORDS', 'DIRECTORS_KMP_EVIDENCE',
             'MEMBERS_SHAREHOLDING_EVIDENCE', 'FINANCIAL_STATEMENTS'},
    'adt1': {d.value for d in DocumentType if d != DocumentType.UNKNOWN},
    'moa': {d.value for d in MOADocumentType},
    'aoa': {d.value for d in AOADocumentType},
}
# AOC-4's older schema documents these categorical strings in comments rather
# than Enum types. Enforce that documented vocabulary at the JSON boundary.
AOC4_CHOICES = {
    'company_type': {'PRIVATE', 'PUBLIC', 'OPC'},
    'statement_nature': {'ADOPTED', 'PROVISIONAL_UNADOPTED', 'REVISED_130', 'REVISED_131'},
    'revision_type': {'FINANCIAL_STATEMENTS', 'BOARD_REPORT', 'BOTH'},
    'auditor_type': {'INDIVIDUAL', 'FIRM'},
    'relationship_type': {'SUBSIDIARY', 'ASSOCIATE', 'JOINT_VENTURE'},
}


def iso_date(value, path):
    if not isinstance(value, str):
        raise CaseInputError(f'{path}: expected YYYY-MM-DD string')
    try:
        parsed = date.fromisoformat(value)
        if parsed.isoformat() != value:
            raise ValueError()
        return parsed
    except ValueError:
        raise CaseInputError(f'{path}: invalid ISO date {value!r}') from None


def convert(value, annotation, path='context', bindings=None):
    """Resolve nested dataclasses, generic Fact/Schedule rows and schema enums."""
    bindings = bindings or {}
    if isinstance(annotation, TypeVar):
        annotation = bindings[annotation]
    origin, args = get_origin(annotation), get_args(annotation)
    if origin in (Union, types.UnionType):
        if value is None and type(None) in args:
            return None
        alternatives = [a for a in args if a is not type(None)]
        if len(alternatives) == 1:
            return convert(value, alternatives[0], path, bindings)
        for alternative in alternatives:
            try:
                return convert(value, alternative, path, bindings)
            except CaseInputError:
                pass
        raise CaseInputError(f'{path}: value does not match {annotation}')
    if origin is Literal:
        if value not in args:
            raise CaseInputError(f'{path}: expected one of {args}')
        return value
    cls = origin or annotation
    if is_dataclass(cls):
        if not isinstance(value, dict):
            raise CaseInputError(f'{path}: expected object')
        schema = {f.name: f for f in fields(cls) if f.init}
        unknown = value.keys() - schema.keys()
        if unknown:
            raise CaseInputError(f'{path}: unknown or read-only fields: {sorted(unknown)}')
        # AOC-4 uses default False where newer schemas use UNKNOWN. Require
        # those booleans explicitly instead of silently asserting negative facts.
        required = {f.name for f in schema.values()
                    if (f.default is MISSING and f.default_factory is MISSING)
                    or (cls.__module__ == 'domains.mca.compliance.aoc4.schema' and type(f.default) is bool)}
        if required - value.keys():
            raise CaseInputError(f'{path}: missing required fields: {sorted(required - value.keys())}')
        if cls.__module__ == 'domains.mca.compliance.aoc4.schema':
            for name, choices in AOC4_CHOICES.items():
                if name in value and value[name] is not None:
                    if not isinstance(value[name], str) or value[name] not in choices:
                        raise CaseInputError(f'{path}.{name}: expected one of {sorted(choices)}')
        nested = dict(bindings)
        nested.update(zip(getattr(cls, '__parameters__', ()), args))
        hints = get_type_hints(cls)
        return cls(**{k: convert(v, hints[k], f'{path}.{k}', nested) for k, v in value.items()})
    if origin is list:
        if not isinstance(value, list):
            raise CaseInputError(f'{path}: expected array')
        return [convert(v, args[0], f'{path}[{i}]', bindings) for i, v in enumerate(value)]
    if origin is dict:
        if not isinstance(value, dict):
            raise CaseInputError(f'{path}: expected object')
        return {convert(k, args[0], path, bindings): convert(v, args[1], f'{path}.{k}', bindings)
                for k, v in value.items()}
    if isinstance(cls, type) and issubclass(cls, Enum):
        try:
            return cls(value)
        except (ValueError, TypeError):
            raise CaseInputError(f'{path}: expected one of {[x.value for x in cls]}') from None
    if cls is date:
        return iso_date(value, path)
    if cls in (datetime, time):
        if not isinstance(value, str):
            raise CaseInputError(f'{path}: expected ISO {cls.__name__} string')
        try:
            return cls.fromisoformat(value)
        except ValueError:
            raise CaseInputError(f'{path}: invalid ISO {cls.__name__}') from None
    if cls is Decimal:
        if type(value) not in (str, int):
            raise CaseInputError(f'{path}: use a decimal string or integer (not a float)')
        try:
            result = Decimal(value)
            if not result.is_finite():
                raise InvalidOperation()
            return result
        except InvalidOperation:
            raise CaseInputError(f'{path}: invalid finite decimal') from None
    if cls in (str, int, bool, float):
        if type(value) is not cls:
            raise CaseInputError(f'{path}: expected {cls.__name__}')
        if cls is str and path.rsplit('.', 1)[-1].endswith('_date'):
            iso_date(value, path)
        return value
    raise CaseInputError(f'{path}: unsupported input type {annotation}')


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise CaseInputError(f'Duplicate JSON key: {key}')
        result[key] = value
    return result


def _bad_constant(value):
    raise CaseInputError(f'Invalid JSON numeric constant: {value}')


def discover_documents(case, compliance, manifest):
    directory = (case / 'documents').resolve()
    if not directory.is_dir():
        raise CaseInputError(f'Missing documents folder: {directory}')
    if not isinstance(manifest, list):
        raise CaseInputError('documents: expected array of document descriptors')
    documents, seen_paths, seen_ids = [], set(), set()

    def add(relative, role=None, document_id=None):
        if not isinstance(relative, str) or not relative:
            raise CaseInputError('document path must be a nonempty relative string')
        path = (case / relative).resolve()
        if Path(relative).is_absolute() or not path.is_relative_to(directory):
            raise CaseInputError(f'Document path must stay under documents/: {relative}')
        if path.suffix.lower() != '.pdf':
            raise CaseInputError(f'Expected PDF path: {relative}')
        if path.exists() and not path.is_file():
            raise CaseInputError(f'Expected PDF file, received directory: {relative}')
        document_id = document_id if document_id is not None else path.relative_to(directory).as_posix()
        if not isinstance(document_id, str) or not document_id.strip():
            raise CaseInputError('document_id must be a nonempty string')
        if path in seen_paths or document_id in seen_ids:
            raise CaseInputError(f'Duplicate document path or ID: {relative}')
        if role is not None and (not isinstance(role, str) or role not in DOCUMENT_TYPES[compliance]):
            raise CaseInputError(f'Unknown document_type {role!r}; expected {sorted(DOCUMENT_TYPES[compliance])}')
        doc = DocumentRecord(document_id, role or 'UNKNOWN', file_name=path.name,
                             file_path=str(path), uploaded=True)
        if role is None:
            # Discover roles using real content intake, never the filename.
            # The pipeline will independently recheck the resulting record.
            if compliance in ('adt1', 'agm'):
                intake = (intake_agm if compliance == 'agm' else intake_document)(str(path), document_id)
                detected = intake.document_type.value
                status = intake.status.value
            else:
                (validate_document_file if compliance == 'aoc4' else validate_mgt_document_file)(doc)
                detected = doc.metadata.get('detected_document_type', 'UNKNOWN')
                status = doc.metadata['intake_status']
            if detected == 'UNKNOWN' and compliance != 'agm':
                raise CaseInputError(f'{relative}: {status}; cannot discover document role. '
                                     'Declare its expected document_type in context.json to assess it.')
            doc.document_type = detected
            doc.metadata.clear()
        seen_paths.add(path)
        seen_ids.add(document_id)
        documents.append(doc)

    for item in manifest:
        if not isinstance(item, dict) or item.keys() - {'path', 'document_type', 'document_id'} or 'path' not in item:
            raise CaseInputError('documents entries accept only path, document_type, document_id; path is required')
        add(item['path'], item.get('document_type'), item.get('document_id'))
    for path in sorted(directory.rglob('*')):
        if path.is_file() and path.suffix.lower() == '.pdf' and path.resolve() not in seen_paths:
            add(path.relative_to(case).as_posix())
    return documents


def load_case(case, compliance, form=None):
    if compliance not in CONTEXT_TYPES:
        raise CaseInputError(f'Unsupported compliance: {compliance}')
    case = Path(case).resolve()
    if not case.is_dir():
        raise CaseInputError(f'Missing case folder: {case}')
    try:
        data = json.loads((case / 'context.json').read_text(encoding='utf-8-sig'),
                          object_pairs_hook=_unique_object, parse_constant=_bad_constant)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise CaseInputError(f'Cannot load {case / "context.json"}: {exc}') from None
    if not isinstance(data, dict) or data.keys() - {'context', 'documents'} or 'context' not in data:
        raise CaseInputError('context.json must contain context and optional documents only')
    declaration = data['context']
    if not isinstance(declaration, dict):
        raise CaseInputError('context must be an object')
    unexpected = declaration.keys() - INPUT_FIELDS[compliance]
    if unexpected:
        raise CaseInputError(f'context: unknown or assessment-only fields: {sorted(unexpected)}')
    if compliance != 'aoa' and not declaration.get('evaluation_date'):
        raise CaseInputError('context.evaluation_date is required; no current-date default is inferred')
    if compliance == 'aoc4' and 'group_structure' not in declaration:
        raise CaseInputError('context.group_structure is required; group flags must be explicit')
    if compliance != 'aoc4' and 'declared' not in declaration:
        raise CaseInputError('context.declared is required')
    if form is not None:
        if compliance != 'mgt7' or form not in ('mgt7', 'mgt7a'):
            raise CaseInputError('--form is only supported for mgt7: mgt7 or mgt7a')
        requested = AnnualReturnForm.MGT7.value if form == 'mgt7' else AnnualReturnForm.MGT7A.value
        if declaration.get('requested_form', requested) != requested:
            raise CaseInputError('--form conflicts with context.requested_form')
        declaration['requested_form'] = requested
    context = convert(declaration, CONTEXT_TYPES[compliance])
    if compliance == 'aoa':
        rows, intakes, extracted = [], [], []
        seen_paths, seen_ids = set(), set()
        documents_dir = (case / 'documents').resolve()
        if not documents_dir.is_dir():
            raise CaseInputError(f'Missing documents folder: {documents_dir}')
        manifest = data.get('documents', [])
        if not isinstance(manifest, list):
            raise CaseInputError('documents: expected array of document descriptors')
        for item in manifest:
            if not isinstance(item, dict) or item.keys() - {'path', 'document_type', 'document_id'} or 'path' not in item:
                raise CaseInputError('documents entries accept only path, document_type, document_id; path is required')
            relative = Path(item['path'])
            resolved = (case / relative).resolve()
            if relative.is_absolute() or not resolved.is_relative_to(documents_dir) or relative.suffix.lower() != '.pdf':
                raise CaseInputError('AOA document path must be a relative PDF under documents/')
            document_id = item.get('document_id') or relative.name
            if not isinstance(document_id, str) or not document_id.strip():
                raise CaseInputError('document_id must be a nonempty string')
            if resolved in seen_paths or document_id in seen_ids:
                raise CaseInputError(f'Duplicate document path or ID: {relative}')
            try:
                declared_type = AOADocumentType(item.get('document_type', 'UNKNOWN'))
            except ValueError:
                raise CaseInputError(f'Unknown document_type {item.get("document_type")!r}; expected {sorted(DOCUMENT_TYPES[compliance])}') from None
            intake = intake_aoa(str(resolved), document_id, declared_type)
            extraction = extract_aoa(intake, articles_id=context.declared.articles.articles_id)
            identified = AOATruth.YES if intake.document_type != AOADocumentType.UNKNOWN else AOATruth.UNKNOWN
            supplied = AOATruth.YES if resolved.is_file() else AOATruth.NO
            completeness = (AOACompleteness.COMPLETE if intake.status == AOAIntakeStatus.ACCEPTED
                            and extraction.text_coverage_complete else AOACompleteness.UNKNOWN)
            rows.append(AOADocument(document_id=document_id, declared_type=declared_type,
                identified_type=intake.document_type, identified=identified, supplied=supplied,
                articles_ids=[context.declared.articles.articles_id] if context.declared.articles.articles_id else [],
                file_path=AOAFact(AOADataState.PROVIDED, str(resolved)), sha256=intake.sha256,
                page_count=AOAFact(AOADataState.PROVIDED, len(intake.pages)), completeness=completeness))
            intakes.append(intake)
            extracted.append(extraction.evidence)
            seen_paths.add(resolved)
            seen_ids.add(document_id)
        merged = merge_aoa_evidence(*extracted)
        conflicts = list(merged.parse_conflicts) + [AOAEvidenceConflict(
            field_path=c.field_path, articles_id=c.scope,
            observation_ids=[c.selected.observation_id, c.competing.observation_id], reason=c.reason)
            for c in merged.conflicts]
        context.documents = AOASchedule(rows, AOADataState.PROVIDED, AOACompleteness.COMPLETE, len(rows))
        context.evidence = AOAIndependentEvidence(merged.observations, conflicts)
        context._document_intakes = intakes
    elif compliance == 'moa':
        rows = []
        for item in data.get('documents', []):
            if not isinstance(item, dict) or 'path' not in item:
                raise CaseInputError('MOA documents require path')
            relative = Path(item['path'])
            resolved = (case / relative).resolve()
            documents_dir = (case / 'documents').resolve()
            if relative.is_absolute() or not resolved.is_relative_to(documents_dir) or relative.suffix.lower() != '.pdf':
                raise CaseInputError('MOA document path must be a relative PDF under documents/')
            rows.append(MOADocument(document_id=item.get('document_id') or Path(item['path']).name,
                declared_type=MOADocumentType(item.get('document_type', 'UNKNOWN')),
                file_path=MOAFact(MOADataState.PROVIDED, str(resolved)), supplied=MOATruth.YES))
        context.documents = MOASchedule(rows=rows, state=MOADataState.PROVIDED,
                                        completeness=__import__('domains.mca.compliance.moa.schema', fromlist=['Completeness']).Completeness.COMPLETE,
                                        declared_count=len(rows))
    else:
        context.documents = discover_documents(case, compliance, data.get('documents', []))
    if compliance == 'agm':
        context.documents = AGMSchedule(rows=[AGMDocument(
            document_id=d.document_id, document_type=AGMDocumentType(d.document_type),
            file_path=AGMFact(AGMDataState.PROVIDED, d.file_path),
            event_ids=[context.declared.meeting.event.event_id]) for d in context.documents])
    return context
