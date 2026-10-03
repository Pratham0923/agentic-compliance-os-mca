# ESIC contribution domain

This domain contains a decision-support pipeline for monthly ESIC contribution
evidence. Its workflow maps extracted document fields into a typed context,
applies deterministic contribution and reconciliation checks, and aggregates
the findings through the platform's shared readiness model.

The current implementation includes employee and monthly-total validation,
employee-register/challan/payment reconciliation, and contribution due-date
checks. A late payment or missing payment evidence after the due date blocks
filing readiness; incomplete or not-yet-overdue timing evidence requires review.
Pass findings are informational, deterministic failures are blocking errors,
and unresolved evidence is routed for review.

The platform exposes ESIC in the compliance catalog, API assessment flow,
frontend domain selector, and conversational tools. Three synthetic cases are
available for demonstration: a consistent assessment, a contribution mismatch,
and a payment/challan mismatch. Uploaded ESIC PDFs are routed through document
intake, extraction, evidence mapping, and the same deterministic pipeline.

## Limitations

- The official ESIC contribution page states 0.75% employee and 3.25% employer
  rates effective 2019-07-01, the INR 176 average-daily-wage employee-share
  exemption, and payment within 15 days after the wage-month end. The module
  stores short source excerpts for retrieval and requires rechecking against
  subsequent notifications.
- Legal RAG retrieves ESIC source passages and rule links. Historical
  requirements not present in the indexed excerpts remain insufficient-source
  cases and must not be inferred.
- Extraction is heuristic and confidence-gated, not a substitute for checking
  original records. Conflicts and incomplete evidence remain review findings.
- This prototype supports pre-filing decision support only. It does not approve
  filings or provide legal certification or production legal advice.

Run focused tests with:

```bash
python -m pytest tests/test_esic_contribution.py -q
```
