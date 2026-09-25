"""Independent, labelled MOA observations with provenance and conflict merge."""
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal, InvalidOperation
import math, re
from .schema import DataState, EvidenceObservation, EvidenceRef, Fact, IndependentEvidence, Money

LABELS={
 'company.name':('company name|name of (?:the )?company','text'), 'company.cin':('CIN|corporate identity number','cin'),
 'document.identity':('form identity|document type|form','text'), 'schedule.model':(r'table\s+[A-E]|schedule I table','text'),
 'name.stated':('name clause','text'), 'office.state':('registered office state|state in which registered office|state clause','text'),
 'objects.text':('objects clause|objects','text'), 'objects.furtherance':('furtherance|matters necessary in furtherance','text'),
 'liability.wording':('liability clause|liability','text'), 'capital.authorised':('authorised capital|authorized capital','money'),
 'capital.shares':('number of shares|shares','int'), 'capital.face_value':('face value|nominal value','money'),
 'subscription.text':('subscription clause|association clause','text'), 'subscriber.name':('subscriber name|name of subscriber','text'),
 'subscriber.shares':('shares subscribed|number of shares taken','int'), 'subscriber.signature':('subscriber signature|signed by subscriber|DSC','text'),
 'witness.authentication':('witness|attested by','text'), 'alteration.clause':('altered clause|clause altered','text'),
 'alteration.resolution_date':('special resolution date|resolution date','date'), 'alteration.approval_reference':('approval reference|order reference','text'),
 'alteration.registration_date':('registration date|registered on','date'), 'alteration.effective_date':('effective date|effective from','date'),
}

def _parse(raw,kind):
    raw=raw.strip()
    if kind=='date':
        for f in ('%Y-%m-%d','%d %B %Y','%d %b %Y'):
            try: v=datetime.strptime(raw,f).date(); return v,.95,[v]
            except ValueError: pass
        vals=[]
        for f in ('%d/%m/%Y','%m/%d/%Y','%d-%m-%Y','%m-%d-%Y'):
            try:
                v=datetime.strptime(raw,f).date()
                if v not in vals: vals.append(v)
            except ValueError: pass
        return raw,.4,vals or [raw]
    if kind=='int' and re.fullmatch(r'\d+',raw): return int(raw),.95,[int(raw)]
    if kind=='money':
        m=re.search(r'(?:INR|Rs\.?|₹)?\s*([\d,]+(?:\.\d+)?)',raw,re.I)
        if m:
            amount=Decimal(m.group(1).replace(',','')); return Money(amount,'INR'),.95,[Money(amount,'INR')]
    if kind=='cin':
        v=raw.upper(); return (v,.95,[v]) if re.fullmatch(r'[LU]\d{5}[A-Z]{2}\d{4}[A-Z]{3}\d{6}',v) else (raw,.4,[raw])
    return raw,.95,[raw]

def extract_evidence(pages,document_id,*,memorandum_id=''):
    out=IndependentEvidence()
    for page in pages:
        number,text=page['page_number'],page.get('text','')
        for path,(label,kind) in LABELS.items():
            for match in re.finditer(r'(?im)^\s*(?:'+label+r')\s*[:\-]\s*([^\r\n]+)',text):
                raw=match.group(1).strip(); value,confidence,candidates=_parse(raw,kind)
                out.observations.append(EvidenceObservation(field_path=path,value=Fact(DataState.PROVIDED,value),reference=EvidenceRef(document_id,memorandum_id,number),raw_text=match.group(0).strip(),confidence=confidence,extraction_method='MOA_LABEL_REGEX',candidate_values=candidates))
    return out

@dataclass
class ExtractionConflict:
    field_path:str; selected:EvidenceObservation; competing:EvidenceObservation; reason:str; future_outcome_if_material:str='REVIEW'
@dataclass
class MergedEvidence:
    selected:dict=field(default_factory=dict); observations:list=field(default_factory=list); conflicts:list=field(default_factory=list)

def merge_evidence(*sets):
    result=MergedEvidence(); groups={}
    for evidence in sets:
        result.observations.extend(evidence.observations)
        for obs in evidence.observations: groups.setdefault(obs.field_path,[]).append(obs)
    for key,items in groups.items():
        def strength(o): return o.confidence if isinstance(o.confidence,(int,float)) and math.isfinite(o.confidence) else -1
        selected=max(items,key=strength); result.selected[key]=selected
        for other in items:
            if other is not selected and other.value.value!=selected.value.value:
                reason='Equal-confidence conflict' if other.confidence==selected.confidence else 'Lower-confidence contradiction'
                result.conflicts.append(ExtractionConflict(key,selected,other,reason))
    return result
