"""Phase 6 signing and certification checks bounded by the Phase 1 matrix."""

from decimal import Decimal

from .schema import AnnualReturnContext, AnnualReturnForm, DataState, Truth
from .validators import finding


def validate_signing(context: AnnualReturnContext):
    facts = context.declared.signing
    signers = facts.signatories
    if signers.completeness.name != "COMPLETE":
        return [finding("MGT7-SIGN-ROLE-001", "REVIEW", "Signatory schedule incomplete", "Required signer roles cannot be established from an incomplete schedule.")]
    roles = {(s.role or "").upper() for s in signers.rows}
    if context.requested_form is AnnualReturnForm.MGT7A:
        required = {"COMPANY SECRETARY"} if facts.company_secretary_appointed is Truth.YES else {"DIRECTOR"}
        if not roles.intersection(required):
            return [finding("MGT7-SIGN-ROLE-001", "FAIL", "Required MGT-7A signer missing", "MGT-7A requires the verified company-secretary/director signing route." )]
    elif context.requested_form is AnnualReturnForm.MGT7:
        if "DIRECTOR" not in roles:
            return [finding("MGT7-SIGN-ROLE-001", "FAIL", "Director signer missing", "An ordinary MGT-7 requires a director signatory." )]
        if facts.company_secretary_appointed is Truth.UNKNOWN:
            return [finding("MGT7-SIGN-ROLE-001", "REVIEW", "Company-secretary signing route unresolved", "The ordinary MGT-7 signing configuration depends on unresolved secretary status.")]
        if facts.company_secretary_appointed is Truth.YES and "COMPANY SECRETARY" not in roles:
            return [finding("MGT7-SIGN-ROLE-001", "FAIL", "Company secretary signer missing", "An appointed company secretary must be represented in the ordinary MGT-7 signing route." )]
        if facts.company_secretary_appointed is Truth.NO and not ("COMPANY SECRETARY IN PRACTICE" in roles or "PCS" in roles):
            return [finding("MGT7-SIGN-ROLE-001", "FAIL", "Practising secretary signer missing", "The ordinary MGT-7 route requires the verified practising-secretary alternative when no company secretary is appointed." )]
    else:
        return [finding("MGT7-SIGN-ROLE-001", "REVIEW", "Signing form unresolved", "The requested annual-return form is unresolved.")]
    incomplete = [s for s in signers.rows if s.authority_established is not Truth.YES]
    if incomplete:
        return [finding("MGT7-SIGN-ROLE-001", "REVIEW", "Signatory authority incomplete", "A signer is present but authority is not established by the supplied facts.", {"person_ids": [s.person_id for s in incomplete]})]
    return [finding("MGT7-SIGN-ROLE-001", "PASS", "Signing configuration supported", "Required signatory roles and authority facts are present.")]


def certification_requirement(context: AnnualReturnContext):
    facts = context.declared
    signing = facts.signing
    if signing.certification_required is Truth.YES:
        return True
    if signing.certification_required in {Truth.NO, Truth.NOT_APPLICABLE}:
        return False
    classification = facts.classification
    capital = classification.paid_up_capital.value.amount if classification.paid_up_capital.state is DataState.PROVIDED and classification.paid_up_capital.value else None
    turnover = classification.turnover.value.amount if classification.turnover.state is DataState.PROVIDED and classification.turnover.value else None
    if capital is None or turnover is None:
        return None
    # These are the thresholds printed in the verified current MGT-7 form.
    return classification.listing_status.value == "LISTED" or capital >= Decimal("100000000") or turnover >= Decimal("500000000")


def validate_certification(context: AnnualReturnContext):
    required = certification_requirement(context)
    if required is None:
        return [finding("MGT7-CERT-APP-001", "REVIEW", "Certification applicability unresolved", "Certification inputs or the MGT-7A threshold interaction remain unresolved.")]
    if not required:
        return [finding("MGT7-CERT-APP-001", "NOT_APPLICABLE", "Professional certification not triggered", "Verified listing and printed threshold inputs do not trigger certification for this case.")]
    signing = context.declared.signing
    if signing.certifiers.completeness.name != "COMPLETE" or not signing.certifiers.rows:
        return [finding("MGT7-CERT-EVIDENCE-001", "FAIL", "Required certification evidence missing", "Professional certification is required but no certifier evidence is supplied.")]
    if any(not (c.membership_number or c.practice_number) for c in signing.certifiers.rows):
        return [finding("MGT7-CERT-EVIDENCE-001", "REVIEW", "Professional identifier incomplete", "Certification evidence lacks a professional membership or practice identifier.")]
    period = signing.certification_period
    fy = facts.financial_year.period
    if period.start and fy.start and period.start != fy.start or period.end and fy.end and period.end != fy.end:
        return [finding("MGT7-CERT-EVIDENCE-001", "FAIL", "Certification period mismatch", "Certification evidence does not cover the declared financial year.")]
    return [finding("MGT7-CERT-EVIDENCE-001", "PASS", "Certification evidence present", "Required professional certification evidence and identifier are present.")]
