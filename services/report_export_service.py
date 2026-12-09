"""PDF and DOCX rendering of an already-authoritative structured report."""

from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape

from core.decision_support_models import AgenticReport


def report_domain(report):
    if any(str(module).startswith("EPFO_") for module in report.scope_assessed):
        return "EPFO"
    if "CONTRIBUTION" in report.scope_assessed:
        return "ESIC"
    if any(module in {"REGISTRATION", "GSTR1", "GSTR3B", "GSTR2B_RECON", "GSTR1_3B_RECON"}
           for module in report.scope_assessed):
        return "GST"
    return "MCA"


def _report_title(report):
    domain = report_domain(report)
    return ("EPFO Structured Compliance Assessment" if domain == "EPFO"
            else f"{domain} Compliance Assessment")


def _require_report(report):
    if not isinstance(report, AgenticReport):
        raise TypeError("A generated AgenticReport is required")


def export_report_pdf(report: AgenticReport, path: str | Path) -> Path:
    _require_report(report)
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()
    story = [Paragraph(_report_title(report), styles["Title"]),
             Paragraph(f"Report ID: {escape(report.report_id)}", styles["BodyText"]), Spacer(1, 5 * mm),
             Paragraph("Overall readiness", styles["Heading2"]),
             Paragraph(escape(report.overall_readiness), styles["Heading1"]), Spacer(1, 4 * mm)]
    company = [["Company field", "Value"]] + [[str(key), str(value)] for key, value in report.company_summary.items()]
    story.extend([Paragraph("Company", styles["Heading2"]), Table(company, repeatRows=1), Spacer(1, 5 * mm)])
    modules = [["Module", "Applicability", "Readiness", "Findings"]] + [
        [row["module"], row["applicability"], row["readiness"], str(row["finding_count"])]
        for row in report.module_results]
    module_table = Table(modules, repeatRows=1, colWidths=(35 * mm, 45 * mm, 48 * mm, 22 * mm))
    module_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#173B57")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), .4, colors.HexColor("#B9C7D3")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
    ]))
    story.extend([Paragraph("Module results", styles["Heading2"]), module_table, Spacer(1, 5 * mm)])
    for title, rows in (("Blocking findings", report.blocking_findings),
                        ("Review findings", report.review_findings)):
        story.append(Paragraph(title, styles["Heading2"]))
        if rows:
            for row in rows:
                story.append(Paragraph(
                    f"<b>{escape(str(row['module']))} / {escape(str(row['rule_id']))}</b>: "
                    f"{escape(str(row['message']))}", styles["BodyText"]))
                story.append(Spacer(1, 2 * mm))
        else:
            story.append(Paragraph("None", styles["BodyText"]))
    story.extend([PageBreak(), Paragraph("Remediation plan", styles["Heading2"])])
    for action in report.remediation_plan:
        story.append(Paragraph(
            f"<b>{escape(str(action['priority']))} — {escape(str(action['module']))}</b>: "
            f"{escape(str(action['required_action']))}", styles["BodyText"]))
        story.append(Spacer(1, 2 * mm))
    if not report.remediation_plan:
        story.append(Paragraph("No remediation actions.", styles["BodyText"]))
    story.append(Paragraph("Evidence references", styles["Heading2"]))
    for evidence in report.evidence_summary:
        story.append(Paragraph(escape(
            f"{evidence['document_id']}: {evidence['document_type']} "
            f"({evidence.get('file_name') or 'structured evidence'}); "
            f"SHA256: {evidence.get('sha256') or 'not recorded'}"), styles["BodyText"]))
    if not report.evidence_summary:
        story.append(Paragraph("No document references recorded.", styles["BodyText"]))
    story.append(Paragraph("Audit trail", styles["Heading2"]))
    for event in report.audit_trail:
        story.append(Paragraph(escape(
            f"{event['sequence']}: {event['event_type']} / {event.get('actor')} / "
            f"{event.get('timestamp') or 'timestamp not recorded'}"), styles["BodyText"]))
    decision = report.human_decision or {"action": "AWAITING_HUMAN_REVIEW"}
    story.extend([Paragraph("Human review", styles["Heading2"]),
                  Paragraph(escape(str(decision.get("action"))), styles["BodyText"]),
                  Spacer(1, 5 * mm), Paragraph("Limitations", styles["Heading2"]),
                  Paragraph(escape(report.limitations_disclaimer), styles["BodyText"])])
    SimpleDocTemplate(str(path), pagesize=A4, rightMargin=18 * mm, leftMargin=18 * mm,
                      topMargin=16 * mm, bottomMargin=16 * mm,
                      title=_report_title(report)).build(story)
    return path


def export_report_docx(report: AgenticReport, path: str | Path) -> Path:
    _require_report(report)
    from docx import Document
    from docx.shared import Inches, Pt

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    document = Document()
    section = document.sections[0]
    section.top_margin = section.bottom_margin = Inches(.65)
    document.add_heading(_report_title(report), 0)
    document.add_paragraph(f"Report ID: {report.report_id}")
    document.add_heading("Overall readiness", level=1)
    document.add_paragraph(report.overall_readiness, style="Title")
    document.add_heading("Company", level=1)
    for key, value in report.company_summary.items():
        document.add_paragraph(f"{key}: {value}", style="List Bullet")
    document.add_heading("Module results", level=1)
    table = document.add_table(rows=1, cols=4)
    table.style = "Table Grid"
    for cell, value in zip(table.rows[0].cells, ("Module", "Applicability", "Readiness", "Findings")):
        cell.text = value
    for row in report.module_results:
        cells = table.add_row().cells
        for cell, value in zip(cells, (row["module"], row["applicability"], row["readiness"], row["finding_count"])):
            cell.text = str(value)
    for title, rows in (("Blocking findings", report.blocking_findings),
                        ("Review findings", report.review_findings)):
        document.add_heading(title, level=1)
        if not rows:
            document.add_paragraph("None")
        for row in rows:
            document.add_paragraph(f"{row['module']} / {row['rule_id']}: {row['message']}", style="List Bullet")
    document.add_heading("Remediation plan", level=1)
    for action in report.remediation_plan:
        document.add_paragraph(
            f"{action['priority']} — {action['module']}: {action['required_action']}", style="List Bullet")
    if not report.remediation_plan:
        document.add_paragraph("No remediation actions.")
    document.add_heading("Evidence references", level=1)
    for evidence in report.evidence_summary:
        document.add_paragraph(
            f"{evidence['document_id']}: {evidence['document_type']} "
            f"({evidence.get('file_name') or 'structured evidence'}); "
            f"SHA256: {evidence.get('sha256') or 'not recorded'}", style="List Bullet")
    if not report.evidence_summary:
        document.add_paragraph("No document references recorded.")
    document.add_heading("Audit trail", level=1)
    for event in report.audit_trail:
        document.add_paragraph(
            f"{event['sequence']}: {event['event_type']} / {event.get('actor')} / "
            f"{event.get('timestamp') or 'timestamp not recorded'}", style="List Bullet")
    document.add_heading("Human review", level=1)
    document.add_paragraph(str((report.human_decision or {}).get("action", "AWAITING_HUMAN_REVIEW")))
    document.add_heading("Limitations", level=1)
    document.add_paragraph(report.limitations_disclaimer)
    for style in document.styles:
        if getattr(style, "font", None):
            style.font.name = "Aptos"
            if style.name == "Normal":
                style.font.size = Pt(9)
    document.save(path)
    return path
