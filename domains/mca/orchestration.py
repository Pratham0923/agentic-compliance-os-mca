"""MCA-specific document aliases and cross-module fact projections."""

DOCUMENT_TYPE_ALIASES = {
    "AOC_4": "AOC4", "ADT_1": "ADT1", "MGT_7": "MGT7", "MGT_7A": "MGT7A",
    "AUDITORS_REPORT": "AUDITORS_REPORT", "AUDITOR_REPORT": "AUDITOR_REPORT",
    "AMENDED_MOA": "ALTERED_MOA", "AMENDED_AOA": "ALTERED_AOA",
}


CONTEXT_FACTS = {
    "AOC4": {
        "COMPANY_IDENTITY": ("company.cin", "company.company_name"),
        "FINANCIAL_YEAR": ("company.financial_year.start_date", "company.financial_year.end_date"),
        "AGM_DATE": ("agm.actual_date",),
    },
    "MGT7": {
        "COMPANY_IDENTITY": ("declared.company.cin", "declared.company.name_at_fy_end"),
        "FINANCIAL_YEAR": ("declared.financial_year.period.start", "declared.financial_year.period.end"),
        "AGM_DATE": ("declared.agm.actual_date",),
    },
    "ADT1": {
        "COMPANY_IDENTITY": ("declared.company.cin", "declared.company.name"),
        "FINANCIAL_YEAR": ("declared.financial_year.start", "declared.financial_year.end"),
        "AGM_DATE": ("declared.event.meetings.agm_date",),
    },
    "AGM": {
        "COMPANY_IDENTITY": ("declared.company.cin", "declared.company.name"),
        "FINANCIAL_YEAR": ("declared.financial_year.start", "declared.financial_year.end"),
        "AGM_DATE": ("declared.meeting.event.actual_date",),
    },
    "MOA": {"COMPANY_IDENTITY": ("declared.company.cin", "declared.company.existing_name",
                                     "declared.company.proposed_name")},
    "AOA": {"COMPANY_IDENTITY": ("declared.company.cin", "declared.company.name")},
}

