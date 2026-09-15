# Agentic Compliance OS — MCA

The implemented legal domain is isolated under [`domains/mca`](domains/mca/README.md).
GST, EPFO, and ESIC directories are reserved extension points and contain no legal rules.

## Final local MCA product

Run the API and responsive dashboard with:

```bash
uvicorn api.main:app --reload
```

Then open `http://127.0.0.1:8000`, or run the in-process end-to-end check with
`python scripts/run_final_product_demo.py`. The default chat path is local and
deterministic; Gemini is optional. Assessments, sessions, human-review state,
reports, and PDF/DOCX exports persist locally under `.local_data/` unless
`COMPLIANCE_DATA_DIR` is set. See
[`docs/product/phase_l_completion.md`](docs/product/phase_l_completion.md).
