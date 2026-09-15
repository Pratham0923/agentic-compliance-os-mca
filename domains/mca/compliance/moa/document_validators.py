"""Document identity/usability findings; product evidence is distinct from statute."""
from .document_intake import IntakeStatus

def validate_documents(assessment):
    out=[]
    for intake in assessment.intakes:
        status='PASS' if intake.status is IntakeStatus.ACCEPTED else 'REVIEW'
        out.append(assessment.finding('MOA-DOC-001',status,f'{intake.document_id}: {intake.status.value}.',subject=intake.document_id,document_type=intake.document_type.value,intake_status=intake.status.value))
    if not assessment.intakes:
        out.append(assessment.finding('MOA-DOC-001','REVIEW','No MOA evidence document was supplied.',subject='documents'))
    return out
