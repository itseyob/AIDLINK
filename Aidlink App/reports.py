"""PDF reporting helpers for the AidLink desktop application."""

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle


def export_requests_pdf(path, requests, donors):
    """Create a readable PDF summary of requests and registered donors."""
    doc = SimpleDocTemplate(
        path, pagesize=A4, rightMargin=16 * mm, leftMargin=16 * mm,
        topMargin=16 * mm, bottomMargin=16 * mm
    )
    styles = getSampleStyleSheet()
    title = ParagraphStyle(
        "AidLinkTitle", parent=styles["Title"], alignment=TA_CENTER,
        textColor=colors.HexColor("#153f32"), spaceAfter=5 * mm
    )
    small = ParagraphStyle("AidLinkSmall", parent=styles["BodyText"], fontSize=8, leading=10)
    story = [
        Paragraph("AidLink Community Assistance Report", title),
        Paragraph(f"Requests recorded: {len(requests)} &nbsp;&nbsp; Registered donors: {len(donors)}", styles["BodyText"]),
        Spacer(1, 6 * mm),
        Paragraph("Request overview", styles["Heading2"]),
    ]

    rows = [["ID", "Requester", "Category", "Location", "Status", "Date"]]
    for item in requests:
        rows.append([
            str(item.get("id", "")),
            Paragraph(str(item.get("full_name", "")).replace("&", "&amp;"), small),
            str(item.get("category", "")),
            Paragraph(str(item.get("location", "")).replace("&", "&amp;"), small),
            str(item.get("status", "")),
            str(item.get("date_submitted", "")),
        ])
    if len(rows) == 1:
        rows.append(["-", "No requests recorded", "-", "-", "-", "-"])

    table = Table(rows, repeatRows=1, colWidths=[12 * mm, 34 * mm, 22 * mm, 38 * mm, 22 * mm, 34 * mm])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#153f32")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#dce5dd")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f3f7f3")]),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.extend([table, Spacer(1, 7 * mm), Paragraph("Donor directory", styles["Heading2"])])

    donor_rows = [["Name", "Organization", "Location", "Categories"]]
    for donor in donors:
        donor_rows.append([
            Paragraph(str(donor.get("name", "")).replace("&", "&amp;"), small),
            Paragraph(str(donor.get("organization", "")).replace("&", "&amp;"), small),
            Paragraph(str(donor.get("location", "")).replace("&", "&amp;"), small),
            Paragraph(str(donor.get("categories", "")).replace("&", "&amp;"), small),
        ])
    if len(donor_rows) == 1:
        donor_rows.append(["No donors registered", "-", "-", "-"])
    donor_table = Table(donor_rows, repeatRows=1, colWidths=[38 * mm, 48 * mm, 40 * mm, 36 * mm])
    donor_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2e7657")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#dce5dd")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f3f7f3")]),
    ]))
    story.append(donor_table)
    story.append(Spacer(1, 5 * mm))
    story.append(Paragraph(
        "AidLink is a classroom prototype. Donor matches are suggestions and must be confirmed by a person.",
        small
    ))
    doc.build(story)
