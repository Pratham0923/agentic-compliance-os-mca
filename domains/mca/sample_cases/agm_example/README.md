# AGM case input

Run `python scripts/run_case.py --compliance agm --case domains/mca/sample_cases/agm_example`.
This incomplete example intentionally produces REVIEW_REQUIRED. No facts or legal
clearances are inferred. Put PDFs under documents/ and add descriptors with path,
document_id and document_type to context.json; paths must remain under documents/.

Use schema Fact objects as `{"state":"PROVIDED","value":"2026-09-25"}` for dates,
ISO strings for times, explicit Truth enums for legal/class facts, and COMPLETE
only for schedules actually known to be complete. The case loader accepts declared
facts and evaluation/regime dates, not findings, extracted evidence or legal-review
records. It binds each document to the declared primary event; multi-event cases
need the Python API and remain reviewable.

The runtime pipeline re-reads PDFs. Unknown/OCR/malformed files stay reviewable.
For reviewed synthetic examples run `python scripts/run_compliance_demo.py --agm`.
Those examples use explicit test-only case reviews for the ordinary statutory
subset; they do not establish current-law or SS-2 compliance for a real company.
Shared READY_FOR_FILING vocabulary describes this scoped event assessment, not an
AGM form filing. No real-world case review is imported from this JSON boundary.
