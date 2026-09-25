Agentic Compliance OS — GST Reconciliation SubsystemThe Agentic Compliance OS is a modular, deterministic compliance verification and audit framework tailored for the Indian Goods and Services Tax (GST) jurisdiction. It automates cross-return reconciliations, flags statutory non-compliance with precise legal citations, and outputs actionable remediation strategies.Architectural PrinciplesDeterministic Rule Execution: Core compliance calculations (tax parity, time limitations, DRC-01B/DRC-01C thresholds) operate deterministically without heuristic hallucination.Statutory Traceability: Every validation finding maps directly to primary acts, rules, notifications, or judicial precedents in source_manifest.json.Mandatory Slot Coverage: Audit pipelines enforce full coverage across required evaluation slots to prevent silent omission of statutory checks.Context-Driven Orchestration: Shared taxpayer profiles (GSTRegistrationProfile), return periods (GSTPeriod), and normalized evidence records flow through decoupled pipelines.Module Layoutdomains/gst/
├── compliance/
│   ├── gstr2b_recon/                # Inward ITC Reconciliation Engine
│   │   ├── __init__.py
│   │   ├── applicability.py         # Registration & scope check (Sec 16(2)(aa))
│   │   ├── document_intake.py       # Evidence ingestion (GSTR-2B JSON/PDF, PR)
│   │   ├── document_profiles.json   # Accepted file schemas and aliases
│   │   ├── evidence_extraction.py   # Row extraction and match-tier alignment
│   │   ├── mandatory.py             # Mandatory slot coverage verification
│   │   ├── reconciliation.py        # 3-tier matching engine (Exact, Norm, Fuzzy)
│   │   ├── rule_inventory.json      # Rule catalog for inward credit
│   │   ├── schema.py                # GSTR2BItem, PurchaseRegisterItem data types
│   │   ├── sources.json             # Module-level statutory citations
│   │   └── validators.py            # Sec 16(2)(aa), Sec 16(4), Sec 17(5) checks
│   │
│   └── gstr1_3b_recon/              # Outward Liability Reconciliation Engine
│       ├── __init__.py
│       ├── applicability.py         # Taxpayer applicability (Monthly vs QRMP)
│       ├── document_intake.py       # Evidence ingestion (GSTR-1, IFF, GSTR-3B)
│       ├── document_profiles.json   # Accepted file schemas and aliases
│       ├── evidence_extraction.py   # Outward table parser (Tables 4, 5, 6, 7, 9B, 11 & 3.1)
│       ├── mandatory.py             # Mandatory slot coverage verification
│       ├── reconciliation.py        # Multi-tier head parity and Rule 88C DRC-01B engine
│       ├── rule_inventory.json      # Rule catalog for outward liability
│       ├── schema.py                # GSTR1OutwardDetails, GSTR3BOutwardDetails
│       ├── sources.json             # Module-level statutory citations
│       └── validators.py            # Rule 88C DRC-01B, Sec 75(12), turnover checks
│
├── evidence/                        # Cross-Source Evidence Ingestion & Normalization
│   ├── __init__.py
│   ├── adapters.py                  # Bridges domain models to generic pipelines
│   ├── document_roles.py            # Canonical GST document classifications
│   ├── normalization.py             # GSTIN, Doc No, Date, Period, and Decimal parsers
│   └── reconciliation.py            # GenericReconciliationPipeline & Levenshtein matching
│
└── legal/
    └── source_manifest.json         # Master statutory citations registry
Core Modules1. Inward ITC Reconciliation (GST.GSTR2B_RECON)Reconciles inward supplies between the internal Purchase Register (PR) and auto-drafted Form GSTR-2B.Section 16(2)(aa) Mandate: Blocks ITC claimed in books but absent in Form GSTR-2B.Rule 36(4) Parity: Evaluates value mismatches between tax recorded in ERPs and amounts uploaded by counterparties.Section 16(4) & Section 17(5): Flags time-barred invoices (30th November deadline) and blocked credits.Counterparty Filing Status: Flags supplies where suppliers have not furnished GSTR-1/IFF.2. Outward Liability Reconciliation (GST.GSTR1_3B_RECON)Reconciles outward supply declarations in Form GSTR-1 / IFF against summary tax discharged in Form GSTR-3B.Rule 88C / Form GST DRC-01B: Triggers automated warnings if unpaid tax liability exceeds ₹25,00,000 and 20%.Rule 59(6) Block Prevention: Alerts taxpayers to unresolved liabilities that risk blocking subsequent GSTR-1 filings.Section 75(12) Recovery: Flags self-assessed outward liabilities discharged incorrectly across IGST, CGST, SGST, or Cess heads.Turnover Alignment: Checks consistency between net taxable turnover in Tables 4–11 of GSTR-1 and Table 3.1 of GSTR-3B.3. Shared Evidence & Normalization SubsystemDeterministic Cleaning: clean_gst_doc_number strips punctuation, separators, and leading zeros to eliminate ERP document numbering discrepancies.Monetary Precision: Uses fixed two-decimal Decimal representations to eliminate floating-point rounding errors across lakh/crore scale operations.Multi-Pass Reconciliation Pipeline:Tier 1 (Exact): Exact GSTIN, raw document number, and document nature match.Tier 2 (Normalized): Exact GSTIN and normalized document number match.Tier 3 (Fuzzy Window): Levenshtein distance $\le 2$ on sanitized document numbers within a 30-day date proximity window.