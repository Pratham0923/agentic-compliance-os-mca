"""Cross-document consistency checks over independent MOA observations."""
from .evidence_extraction import merge_evidence

def validate_cross_documents(assessment):
    out=[]
    for field, path in (('company name','company.name'),('CIN','company.cin'),('State','office.state'),('capital','capital.authorised')):
        observations=[o for o in assessment.evidence.observations if o.field_path==path]
        if len(observations)<2:
            out.append(assessment.finding('MOA-XDC-001','NOT_APPLICABLE',f'No cross-document comparison available for {field}.',subject=path))
            continue
        values=[str(o.value.value) for o in observations]
        if len(set(values))==1:
            status='PASS'; msg=f'{field} agrees across evidence.'
        elif all(isinstance(o.confidence,(int,float)) and o.confidence >= .8 for o in observations):
            status='FAIL'; msg=f'High-confidence {field} contradiction across documents.'
        else:
            status='REVIEW'; msg=f'{field} conflict retained for review.'
        out.append(assessment.finding('MOA-XDC-001',status,msg,subject=path,values=values))
    return out
