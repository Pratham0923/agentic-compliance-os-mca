"""Source-location, temporal, duplicate and reassessment probes; synthetic only."""
import csv
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from baselines import b4, plain, request_for

def main():
    from reportlab.pdfgen.canvas import Canvas
    import fitz
    from document_ai.pipeline import extract_document
    from domains.esic.compliance.contribution.calculator import rule_set_for_month
    folder = HERE / 'component_documents'
    folder.mkdir(exist_ok=True)
    rows, documents = [], []
    # Oracle is the literal text/page manifest, authored before extractor invocation.
    for i in range(6):
        p = folder / f'location_{i}.pdf'
        name = f'Synthetic Provenance Company {i}'
        cin = f'U62000KA2020PTC{i+1:06}'
        pages = [f'Company Name: {name}\nCIN: {cin}', f'Amount: {1000+i*100}\nDIN: {i+1:08}']
        expected = [('company_name', name, 1), ('cin', cin, 1), ('monetary_value', str(1000+i*100), 2), ('din', f'{i+1:08}', 2)]
        if not p.exists():
            canvas = Canvas(str(p), invariant=1)
            for text in pages:
                obj = canvas.beginText(40, 780)
                obj.setFont('Helvetica', 12)
                for line in text.splitlines():
                    obj.textLine(line)
                canvas.drawText(obj)
                canvas.showPage()
            canvas.save()
        digest = sha256(p.read_bytes()).hexdigest()
        started = perf_counter()
        result = extract_document(p)
        seconds = perf_counter() - started
        documents.append({'file': p.name, 'sha256': digest, 'pages': pages, 'expected': expected,
                          'seconds': seconds, 'result': plain(result)})
        for field, value, page in expected:
            matches = [o for o in result.generic_fields if o.field_name == field and str(o.value) == value]
            correct = [o for o in matches if o.provenance and o.provenance.page_number == page
                       and o.provenance.document_sha256 == digest and o.source_document == p.name
                       and value in pages[page-1]]
            rows.append({'document': p.name, 'field': field, 'expected': value, 'page': page,
                         'extracted': bool(matches), 'verified_document_page_value': bool(correct)})
        if i == 0:
            pdf = fitz.open(p)
            for page in pdf:
                page.get_pixmap(matrix=fitz.Matrix(1, 1)).save(folder / f'preview_{page.number+1}.png')
    # All emitted observations also undergo source/page checks, rather than counting metadata alone.
    emitted = []
    for d in documents:
        for o in d['result']['generic_fields']:
            prov = o.get('provenance') or {}
            page = prov.get('page_number')
            located = isinstance(page, int) and 1 <= page <= len(d['pages'])
            correct = (located and prov.get('document_sha256') == d['sha256']
                       and o.get('source_document') == d['file'] and str(o['value']) in d['pages'][page-1])
            emitted.append({'document': d['file'], 'field': o['field_name'], 'correct_location_value': bool(correct)})
    # Byte-identical duplicate and genuine changed evidence.
    original = folder / 'location_0.pdf'
    duplicate = folder / 'duplicate.pdf'
    duplicate.write_bytes(original.read_bytes())
    r1, r2 = extract_document(original), extract_document(duplicate)
    duplicate_stable = [(o.field_name, str(o.value), o.provenance.page_number) for o in r1.generic_fields] == [
        (o.field_name, str(o.value), o.provenance.page_number) for o in r2.generic_fields]
    # Scanned page: real raster content, no fake OCR provider.
    raster = folder / 'preview_1.png'
    scanned = folder / 'scanned.pdf'
    doc = fitz.open()
    page = doc.new_page()
    page.insert_image(page.rect, filename=str(raster))
    doc.save(scanned)
    scan_result = extract_document(scanned)
    temporal = []
    for month in ('2019-06', '2019-07', '2024-03', '2024-13'):
        try:
            temporal.append({'month': month, 'version': rule_set_for_month(month).version, 'error': None})
        except Exception as e:
            temporal.append({'month': month, 'version': None, 'error': type(e).__name__})
    cases = [json.loads(l) for l in (HERE / 'dataset.jsonl').read_text().splitlines()]
    base = next(c for c in cases if c['case_id'] == 'ESIC-valid')
    mutations = [('unchanged', {}), ('payment_update', {'payment': '390'}),
                 ('historical_period', {'period': '2019-06', 'payment_period': '2019-06',
                     'payment_date': '2019-07-10', 'evaluation_date': '2019-07-12'})]
    transitions = []
    for label, changes in mutations:
        case = deepcopy(base)
        case['facts'].update(changes)
        output, workflow = b4(request_for(case))
        transitions.append({'mutation': label, 'label': output['label'],
                            'input_fingerprint': workflow.assessment.input_fingerprint, 'output': output})
    summary = {'expected_fields': len(rows), 'fields_found': sum(r['extracted'] for r in rows),
        'fields_with_correct_document_page_value': sum(r['verified_document_page_value'] for r in rows),
        'emitted_observations': len(emitted), 'verified_emitted_observations': sum(r['correct_location_value'] for r in emitted),
        'duplicate_extraction_stable': duplicate_stable, 'scanned_ocr_status': plain(scan_result.ocr_status),
        'scanned_observations': len(scan_result.generic_fields), 'temporal': temporal,
        'reassessment': [{k: r[k] for k in ('mutation', 'label', 'input_fingerprint')} for r in transitions],
        'scope': 'Component probes only; not compliance-finding citation entailment or end-to-end traceability.'}
    (HERE / 'raw/component_probes.json').write_text(json.dumps({'summary': summary, 'rows': rows,
        'emitted': emitted, 'documents': documents, 'transitions': transitions}, indent=2), encoding='utf-8')
    with (HERE / 'traceability_results.csv').open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(json.dumps(summary, indent=2))

if __name__ == '__main__':
    main()
