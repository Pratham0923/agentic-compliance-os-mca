from typing import Tuple


def normalize_text(text: str) -> str:
    if not text:
        return ""

    replacements = {
        "ﬁ": "fi",
        "ﬂ": "fl",
        "ﬀ": "ff",
        "ﬃ": "ffi",
        "ﬄ": "ffl"
    }

    for old, new in replacements.items():
        text = text.replace(old, new)

    return " ".join(
        text.lower().split()
    )


def detect_document_type(
    text: str
) -> Tuple[str, float]:
    """
    Detect broad document identity from PDF text.

    Returns:
        (document_type, confidence)
    """

    normalized = normalize_text(text)

    # -----------------------------------------------------
    # AUDITOR'S REPORT
    # -----------------------------------------------------

    auditor_indicators = [
        "independent auditor's report",
        "independent auditors report"
    ]

    if any(
        indicator in normalized
        for indicator in auditor_indicators
    ):
        return "AUDITORS_REPORT", 0.98

    # -----------------------------------------------------
    # BOARD'S REPORT
    # -----------------------------------------------------

    board_indicators = [
        "board's report",
        "boards report",
        "directors' report",
        "directors report"
    ]

    if any(
        indicator in normalized
        for indicator in board_indicators
    ):
        return "BOARD_REPORT", 0.97

    # -----------------------------------------------------
    # FINANCIAL STATEMENTS
    # -----------------------------------------------------

    has_balance_sheet = (
        "balance sheet" in normalized
    )

    has_profit_loss = any([
        "statement of profit and loss" in normalized,
        "profit and loss account" in normalized
    ])

    if (
        has_balance_sheet
        and has_profit_loss
    ):
        return "FINANCIAL_STATEMENTS", 0.95

    # -----------------------------------------------------
    # AOC-1
    # -----------------------------------------------------

    aoc1_indicators = [
        "form aoc-1",
        "statement containing salient features of the financial statement of subsidiaries"
    ]

    if any(
        indicator in normalized
        for indicator in aoc1_indicators
    ):
        return "AOC_1", 0.95

    return "UNKNOWN", 0.40