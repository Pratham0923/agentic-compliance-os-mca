"""Annual-return data contracts only; no operational compliance evaluation."""

from .schema import AnnualReturnContext
from .applicability import determine_applicability, compare_requested_form
from .deadlines import assess_deadline

__all__ = ["AnnualReturnContext", "determine_applicability", "compare_requested_form", "assess_deadline"]
