"""Lightweight trusted-local persistence for the Phase L product shell.

SQLite stores inspectable JSON snapshots alongside Python object blobs needed
to restore the existing typed deterministic workflow without reconstructing or
re-evaluating legal decisions.
"""

from __future__ import annotations

from dataclasses import asdict, is_dataclass
from datetime import date, datetime, timezone
from enum import Enum
from contextlib import contextmanager
import json
from pathlib import Path
import pickle
import sqlite3
from typing import Any, Mapping


SCHEMA_VERSION = 1


def _jsonable(value: Any):
    if is_dataclass(value):
        return _jsonable(asdict(value))
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Mapping):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_jsonable(item) for item in value]
    if isinstance(value, (date, datetime, Path)):
        return str(value)
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


class LocalPersistence:
    """SQLite repository for one trusted local application installation."""

    def __init__(self, directory: str | Path):
        self.directory = Path(directory).resolve()
        self.directory.mkdir(parents=True, exist_ok=True)
        self.database_path = self.directory / "compliance_os.sqlite3"
        self.upload_root = self.directory / "uploads"
        self.export_root = self.directory / "exports"
        self.upload_root.mkdir(exist_ok=True)
        self.export_root.mkdir(exist_ok=True)
        self._initialize()

    @contextmanager
    def _connect(self):
        connection = sqlite3.connect(self.database_path, timeout=10)
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _initialize(self):
        with self._connect() as connection:
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS metadata (
                    key TEXT PRIMARY KEY, value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS workspaces (
                    workspace_id TEXT PRIMARY KEY,
                    company_json TEXT NOT NULL,
                    documents_json TEXT NOT NULL,
                    current_assessment_id TEXT,
                    session_blob BLOB NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS assessments (
                    assessment_id TEXT PRIMARY KEY,
                    workflow_blob BLOB NOT NULL,
                    snapshot_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS reports (
                    assessment_id TEXT PRIMARY KEY,
                    report_id TEXT NOT NULL,
                    report_json TEXT NOT NULL,
                    pdf_path TEXT,
                    docx_path TEXT,
                    updated_at TEXT NOT NULL
                );
            """)
            connection.execute(
                "INSERT OR REPLACE INTO metadata(key, value) VALUES('schema_version', ?)",
                (str(SCHEMA_VERSION),))

    @staticmethod
    def _now():
        return datetime.now(timezone.utc).isoformat()

    def save_workspace(self, workspace, *, connection=None) -> None:
        if connection is None:
            with self._connect() as connection:
                self.save_workspace(workspace, connection=connection)
            return
        documents = _jsonable(workspace.documents)
        connection.execute("""
                INSERT OR REPLACE INTO workspaces
                (workspace_id, company_json, documents_json, current_assessment_id, session_blob, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (workspace.workspace_id, json.dumps(_jsonable(workspace.company), sort_keys=True),
                  json.dumps(documents, sort_keys=True), workspace.current_assessment_id,
                  sqlite3.Binary(pickle.dumps(workspace.session, protocol=pickle.HIGHEST_PROTOCOL)), self._now()))

    def save_document_removal(self, workspace, workflows) -> None:
        """Commit the active list and invalidation/audit snapshots together."""
        with self._connect() as connection:
            self.save_workspace(workspace, connection=connection)
            for assessment_id, workflow in workflows.items():
                connection.execute("""
                    INSERT OR REPLACE INTO assessments
                    (workflow_blob, snapshot_json, updated_at, assessment_id) VALUES (?, ?, ?, ?)
                """, (sqlite3.Binary(pickle.dumps(workflow, protocol=pickle.HIGHEST_PROTOCOL)),
                      json.dumps(_jsonable(workflow), sort_keys=True), self._now(), assessment_id))

    def load_workspaces(self) -> tuple[dict[str, Any], ...]:
        with self._connect() as connection:
            rows = connection.execute("""
                SELECT workspace_id, company_json, documents_json, current_assessment_id, session_blob
                FROM workspaces ORDER BY updated_at
            """).fetchall()
        return tuple({"workspace_id": row[0], "company": json.loads(row[1]),
                      "documents": json.loads(row[2]), "current_assessment_id": row[3],
                      "session": pickle.loads(row[4])} for row in rows)

    def save_workflow(self, assessment_id: str, workflow) -> None:
        with self._connect() as connection:
            connection.execute("""
                INSERT OR REPLACE INTO assessments
                (assessment_id, workflow_blob, snapshot_json, updated_at) VALUES (?, ?, ?, ?)
            """, (assessment_id, sqlite3.Binary(pickle.dumps(workflow, protocol=pickle.HIGHEST_PROTOCOL)),
                  json.dumps(_jsonable(workflow), sort_keys=True), self._now()))
        if workflow.report is not None:
            self.save_report(assessment_id, workflow.report)
        else:
            with self._connect() as connection:
                connection.execute("DELETE FROM reports WHERE assessment_id = ?", (assessment_id,))

    def load_workflows(self) -> dict[str, Any]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT assessment_id, workflow_blob FROM assessments ORDER BY updated_at").fetchall()
        return {row[0]: pickle.loads(row[1]) for row in rows}

    def save_report(self, assessment_id: str, report, *, pdf_path=None, docx_path=None) -> None:
        existing = self.report_record(assessment_id)
        pdf_path = str(pdf_path) if pdf_path else (existing or {}).get("pdf_path")
        docx_path = str(docx_path) if docx_path else (existing or {}).get("docx_path")
        with self._connect() as connection:
            connection.execute("""
                INSERT OR REPLACE INTO reports
                (assessment_id, report_id, report_json, pdf_path, docx_path, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (assessment_id, report.report_id, json.dumps(_jsonable(report), sort_keys=True),
                  pdf_path, docx_path, self._now()))

    def report_record(self, assessment_id: str) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute("""
                SELECT report_id, report_json, pdf_path, docx_path, updated_at
                FROM reports WHERE assessment_id = ?
            """, (assessment_id,)).fetchone()
        if not row:
            return None
        return {"report_id": row[0], "report": json.loads(row[1]), "pdf_path": row[2],
                "docx_path": row[3], "updated_at": row[4]}

    def export_path(self, assessment_id: str, report_id: str, extension: str, *, domain: str = "MCA") -> Path:
        directory = self.export_root / assessment_id
        directory.mkdir(parents=True, exist_ok=True)
        prefix = domain.lower() if domain in {"MCA", "GST", "ESIC", "EPFO"} else "compliance"
        return directory / f"{prefix}-compliance-{report_id[:16]}.{extension}"
