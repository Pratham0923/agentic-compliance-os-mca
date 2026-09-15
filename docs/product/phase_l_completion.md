# Phase L: final MCA product completion

Phase L completes the local demonstration product without changing deterministic MCA rules or readiness aggregation.

## Startup

```text
python -m pip install -r requirements.txt
python -m pip install -r requirements-dev.txt
uvicorn api.main:app --reload
```

Open `http://127.0.0.1:8000`. By default, durable local state is written below `.local_data/`. Set `COMPLIANCE_DATA_DIR` to use another local directory. Gemini remains optional through `GEMINI_API_KEY` and `GEMINI_MODEL`; the product defaults to the local deterministic tool-calling provider.

## Persistence

`LocalPersistence` uses SQLite for workspaces, assessment snapshots, session state, human-review state, and generated-report metadata. Uploaded documents and exported files are stored alongside the database under `uploads/` and `exports/`.

The database retains JSON snapshots for inspection and Python object blobs to restore the existing typed workflow exactly without rerunning or reconstructing legal decisions. Object blobs are appropriate only for this trusted, single-user local prototype; a production migration must use versioned domain serialization and must never load an untrusted database.

## Report export

After `POST /report/{assessment_id}`, either format can be downloaded:

```text
GET /report/{assessment_id}/export/pdf
GET /report/{assessment_id}/export/docx
```

Both formats render the already-generated `AgenticReport`: company details, overall readiness, module results, findings, remediation, human decision, and limitations. Exporters do not assess compliance or alter report content.

## Complete demonstration flow

```text
Company -> PDF upload -> deterministic assessment -> findings/evidence gaps
 -> remediation -> official legal source retrieval -> human review
 -> structured final report -> PDF/DOCX export
```

Run `python scripts/run_final_product_demo.py` for this complete journey. Focused checks are available through `run_report_export_smoke.py` and `run_persistence_smoke.py`.

## Deferred production work

Authentication and authorization, multi-user tenancy, encrypted object storage, malware scanning, backup/restore operations, schema migrations, signed exports, rate limiting, and production deployment remain outside Phase L. EPFO, ESIC, and GST remain empty domain placeholders.

