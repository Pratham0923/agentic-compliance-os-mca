# Master Rule Registry & Statutory Governance

This directory contains the unified statutory rule catalog and metadata specifications for the **Agentic Compliance OS** GST domain. It consolidates deterministic compliance rules across inward ITC, outward liability reconciliation, and pipeline evaluation integrity.

---

## Directory Overview

* **`gst_rules.json`**: Consolidated rule registry compiling all active rules across modules, their runtime evaluator paths, target inputs, severity profiles, and statutory legal citations.

---

## Architecture & Rule Taxonomy

Each rule is categorized into a functional statutory family:

| Category | Primary Scope | Primary Legal Basis |
| --- | --- | --- |
| `INWARD_ITC` | Inward credit reconciliation (PR vs. GSTR-2B) | CGST Act § 16, 17(5); CGST Rules Rule 36(4) |
| `OUTWARD_LIABILITY` | Outward supply reconciliation (GSTR-1 vs. GSTR-3B) | CGST Act § 37, 39, 75(12); CGST Rules Rule 88C |
| `META_COVERAGE` | Pipeline evaluation invariants & execution audits | Compliance OS Precedence Policy v1.0 |

---

## Rule Inventory Summary

### 1. Inward ITC Module (`GST.GSTR2B_RECON`)

| Rule ID | Severity | Statutory Focus | Evaluator Function |
| --- | --- | --- | --- |
| `GST.GSTR2B_RECON.SEC16_2_AA.MISSING_IN_2B` | `HIGH` | Sec 16(2)(aa) 2B reflection mandate | `gstr2b_recon.validators.validate_missing_in_2b_itc_risk` |
| `GST.GSTR2B_RECON.VALUE_MISMATCH` | `HIGH` | Rule 36(4) tax amount variance | `gstr2b_recon.validators.validate_itc_value_mismatches` |
| `GST.GSTR2B_RECON.INELIGIBLE_ITC` | `HIGH` | Sec 16(4), Sec 17(5), POS restrictions | `gstr2b_recon.validators.validate_ineligible_itc_flags` |
| `GST.GSTR2B_RECON.SUPPLIER_GSTR1_UNFILED` | `HIGH` | Supplier outward filing verification | `gstr2b_recon.validators.validate_supplier_filing_status` |
| `GST.GSTR2B_RECON.UNCLAIMED_IN_PR` | `LOW` | Unavailed eligible credit opportunities | `gstr2b_recon.validators.validate_unclaimed_gstr2b_supplies` |

### 2. Outward Liability Module (`GST.GSTR1_3B_RECON`)

| Rule ID | Severity | Statutory Focus | Evaluator Function |
| --- | --- | --- | --- |
| `GST.GSTR1_3B_RECON.RULE88C.DRC01B_THRESHOLD` | `HIGH` | Rule 88C DRC-01B limits (>₹25L & >20%) | `gstr1_3b_recon.validators.validate_rule_88c_drc_01b_variance` |
| `GST.GSTR1_3B_RECON.HEAD_VARIANCE` | `HIGH` | Head-wise parity (IGST/CGST/SGST/Cess) | `gstr1_3b_recon.validators.validate_individual_tax_head_variances` |
| `GST.GSTR1_3B_RECON.TURNOVER_VARIANCE` | `MEDIUM` | Net taxable turnover consistency | `gstr1_3b_recon.validators.validate_taxable_turnover_variance` |
| `GST.GSTR1_3B_RECON.EXCESS_TAX_PAID_3B` | `LOW` | Overpayment / unmapped invoice detection | `gstr1_3b_recon.validators.validate_excess_tax_paid_in_3b` |

### 3. Pipeline Coverage & Integrity (`META_COVERAGE`)

| Rule ID | Severity | Scope | Evaluator Function |
| --- | --- | --- | --- |
| `*.MANDATORY.DUPLICATE_EVALUATION` | `HIGH` | Detects redundant executions of the same rule | `*.mandatory.verify_mandatory_*_coverage` |
| `*.MANDATORY.MISSING_SLOTS` | `HIGH` | Ensures all mandatory statutory evaluation slots ran | `*.mandatory.verify_mandatory_*_coverage` |

---

## Schema Structure for `gst_rules.json`

Every rule definition conforms to the following schema contract:

```typescript
interface GSTRuleDefinition {
  rule_id: string;               // Unique hierarchical identifier (DOMAIN.MODULE.SUB_RULE)
  module_id: string;             // Parent compliance module identifier
  category: "INWARD_ITC" | "OUTWARD_LIABILITY" | "META_COVERAGE";
  name: string;                  // Human-readable title
  description: string;           // Statutory and functional operational summary
  inputs: string[];              // Dot-notation fact paths required for evaluation
  condition: string;             // Deterministic boolean logic condition
  outcome: "PASS" | "FAIL" | "REVIEW" | "INFO";
  severity: "HIGH" | "MEDIUM" | "LOW" | "INFO";
  legal_source_ids: string[];    // Pointers to source_manifest.json keys
  evaluator: string;             // Import path to Python validation function
}

```

---

## Maintenance & Ingestion Protocol

1. **Adding New Rules**:
* Register the rule with its parent module in `domains/gst/compliance/<module>/rule_inventory.json`.
* Update `gst/rules/gst_rules.json` to maintain a single source of truth across modules.
* Verify that all referenced `legal_source_ids` exist in `domains/gst/legal/source_manifest.json`.


2. **Evaluator Signature**:
All evaluators must accept a typed domain context (`GSTR2BReconContext` or `GSTR1To3BReconContext`) and return a `List[Finding]`.