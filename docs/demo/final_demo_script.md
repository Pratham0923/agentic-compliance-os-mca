# Final MCA demo script (2–3 minutes)

## 0:00–0:20 — The problem

“Annual compliance work is fragmented across forms, source documents, review
notes, and legal references. This product brings that workflow together while
keeping legal decisions deterministic and inspectable.”

Open the dashboard. Point out that MCA is implemented today; EPFO, ESIC, and GST
are deliberately separate future domain placeholders.

## 0:20–0:45 — Company and documents

Create the sample company and upload the existing demo PDFs. Show their declared
evidence roles.

“Document AI reads the PDFs, classifies them, extracts key fields, and retains
page-level provenance. Extracted text is evidence—not a license for the chatbot
to infer legal facts.”

## 0:45–1:15 — Deterministic MCA assessment

Run the six-module MCA assessment. Show overall
`NOT_READY_FOR_FILING`, then the module status cards.

“The readiness comes from the MCA pipelines. In this sample, MGT-7 detects a CIN
mismatch between the declared company and annual-return evidence. The finding,
rule ID, evidence, and REVIEW items remain structured and auditable.”

Open Findings / Evidence Gaps and briefly show the missing-evidence list.

## 1:15–1:40 — Critic and remediation

Open the critic result and remediation view.

“The critic checks result quality and workflow consistency. Remediation is
derived from existing findings; it does not create a new legal outcome. Here the
priority action is to verify and resolve the annual-return CIN mismatch, then
reassess.”

## 1:40–2:05 — Chat and legal grounding

Ask: “Why is MGT-7 not ready?”

“The assistant calls the assessment tools and explains the deterministic result.
Gemini can be used for natural language, but it is never the decision engine.”

Then ask: “What is the legal basis for the blocking finding?” Open the returned
Legal Sources entry and citation.

“Legal RAG retrieves repository-held official material. The title, source ID,
rule or location, authority, and passage come from retrieval—not model memory.
If authority is unavailable, the safe answer is insufficient legal source.”

## 2:05–2:30 — Human review and final report

Record the reviewer’s decision and note. Generate the final structured report,
then download both PDF and DOCX.

“SQLite keeps the assessment, chat session, human-review state, and generated
report locally across restarts. The exports render the same authoritative
structured result.”

## 2:30–2:45 — Close

“The architecture is now ready for other teams to add EPFO, ESIC, or GST as
independent domains with their own rules and sources. None of those legal rules
are implemented or simulated here. For MCA, deterministic rules remain
authoritative from evidence through final report.”
