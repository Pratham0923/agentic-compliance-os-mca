"""Synthetic PDF/text evidence, independent of declared AOA fixtures."""
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject


def pages(*texts):
    return [{'page_number': i, 'text': text} for i, text in enumerate(texts, 1)]


ORDINARY = '''Articles of Association
Company name: Synthetic Example Private Limited
CIN: U62000MH2024PTC123456
Company class: Private
Table F
1. Interpretation
Words have the meanings stated in these articles.
2. Share capital and variation of rights
Authorised capital: INR 100,000
3. Transfer of shares
The right to transfer shares is restricted.
The number of members is limited to two hundred.
Any invitation to the public to subscribe for any securities is prohibited.
4. Calls on shares
The Board may make calls on unpaid shares.
5. General meetings
6. Voting rights
7. Board of Directors
8. Proceedings of the Board
9. Dividends and Reserve
10. Accounts
11. Winding up
12. Indemnity
'''

AMENDED = '''Amended Articles of Association
Company name: Synthetic Example Private Limited
Table F
Articles 5 and 6 are hereby amended.
Special resolution date: 2026-08-01
Conversion from public company to private company
Approval reference: RD/SYNTHETIC/2026/17
Order date: 2026-08-10
Order received on: 2026-08-11
Filed on: 2026-08-12
SRN: SYNTHETIC-SRN
Registration date: 2026-08-15
Effective date: 2026-08-16
'''


def write_pdf(path, *texts):
    writer = PdfWriter()
    for text in texts:
        page = writer.add_blank_page(width=612, height=792)
        if text is None:
            continue
        font = DictionaryObject({NameObject('/Type'): NameObject('/Font'),
            NameObject('/Subtype'): NameObject('/Type1'), NameObject('/BaseFont'): NameObject('/Helvetica')})
        page[NameObject('/Resources')] = DictionaryObject({NameObject('/Font'):
            DictionaryObject({NameObject('/F1'): writer._add_object(font)})})
        stream = DecodedStreamObject()
        commands = ['BT /F1 10 Tf 20 770 Td 12 TL']
        for line in text.splitlines():
            escaped = line.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')
            commands.append('(' + escaped + ') Tj T*')
        commands.append('ET')
        stream.set_data('\n'.join(commands).encode('latin-1'))
        page[NameObject('/Contents')] = writer._add_object(stream)
    with path.open('wb') as handle:
        writer.write(handle)
    return path
