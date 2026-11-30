
from pathlib import Path
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, KeepTogether
)

BASE = Path(__file__).resolve().parent
flags_path = BASE / "flags.csv"
output_path = BASE / "report.pdf"

flags = pd.read_csv(flags_path)
total_flags = len(flags)

# Summarise issue categories and stations from the actual flags file.
issue_summary = (
    flags.groupby("issue").size()
    .sort_values(ascending=False)
)
station_summary = (
    flags.groupby("station_id").size()
    .reindex([f"S{i:02d}" for i in range(1, 9)], fill_value=0)
)

styles = getSampleStyleSheet()
styles.add(ParagraphStyle(
    name="ReportTitle", parent=styles["Title"],
    fontSize=17, leading=21, alignment=TA_CENTER,
    textColor=colors.HexColor("#17365D"), spaceAfter=5
))
styles.add(ParagraphStyle(
    name="Section", parent=styles["Heading2"],
    fontSize=11, leading=14, textColor=colors.HexColor("#17365D"),
    spaceBefore=7, spaceAfter=4
))
styles.add(ParagraphStyle(
    name="BodySmall", parent=styles["BodyText"],
    fontSize=8.5, leading=11, spaceAfter=4
))
styles.add(ParagraphStyle(
    name="Small", parent=styles["BodyText"],
    fontSize=7.5, leading=9
))

doc = SimpleDocTemplate(
    str(output_path), pagesize=A4,
    rightMargin=16*mm, leftMargin=16*mm,
    topMargin=13*mm, bottomMargin=13*mm
)

story = []

story.append(Paragraph("Weather Network Health Report", styles["ReportTitle"]))
story.append(Paragraph(
    "Automated data-quality screening | Observation period: March–April 2025",
    styles["BodySmall"]
))
story.append(Paragraph("1. Executive Summary", styles["Section"]))
story.append(Paragraph(
    f"The checker processed 8 weather stations and generated {total_flags} "
    "quality flags. The flags identify records or periods that require "
    "attention; they do not establish that every flagged measurement is "
    "incorrect. GPS warnings are treated separately from weather-channel "
    "measurements.",
    styles["BodySmall"]
))

story.append(Paragraph("2. Flags by Issue", styles["Section"]))
issue_data = [["Issue", "Flag count"]]
for issue, count in issue_summary.items():
    issue_data.append([str(issue), str(int(count))])

issue_table = Table(issue_data, colWidths=[125*mm, 35*mm], repeatRows=1)
issue_table.setStyle(TableStyle([
    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#17365D")),
    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
    ("FONTSIZE", (0, 0), (-1, -1), 8),
    ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
    ("PADDING", (0, 0), (-1, -1), 4),
    ("ALIGN", (1, 1), (1, -1), "CENTER"),
]))
story.append(issue_table)

story.append(Paragraph("3. Flags by Station", styles["Section"]))
station_data = [["Station", "Number of flags"]]
for station, count in station_summary.items():
    station_data.append([station, str(int(count))])

station_table = Table(station_data, colWidths=[65*mm, 95*mm])
station_table.setStyle(TableStyle([
    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#D9EAF7")),
    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
    ("FONTSIZE", (0, 0), (-1, -1), 8),
    ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
    ("PADDING", (0, 0), (-1, -1), 4),
]))
story.append(station_table)

story.append(Paragraph("4. Main Findings and Recommended Actions", styles["Section"]))
findings = [
    "<b>S05 – High priority:</b> 29 humidity readings were outside the 0–100% "
    "screening range between 7 and 11 March. Inspect the humidity sensor, "
    "wiring, calibration and logger before deciding whether to exclude data.",
    "<b>S03:</b> Two temperature readings were outside the broad screening "
    "range. A repeated temperature value lasted approximately 3 days and "
    "8 hours. Inspect the sensor and logger; do not assume a fault without verification.",
    "<b>S06:</b> 36 extra rows had duplicate timestamps on 24 March, and "
    "36 expected records were missing near the end of 11 April.",
    "<b>S08:</b> 214 expected records were missing from 16–18 March, while "
    "144 extra rows had duplicate timestamps on 5 April. Investigate data "
    "transfer, logger and storage processes.",
    "<b>GPS metadata:</b> Invalid GPS fix indicators were found at all eight "
    "stations. Check GPS reception and clock/location metadata separately; "
    "these warnings alone do not invalidate weather measurements."
]
for item in findings:
    story.append(Paragraph("• " + item, styles["BodySmall"]))

story.append(Paragraph("5. Limitations", styles["Section"]))
story.append(Paragraph(
    "This is an automated screening report, not a final certification of "
    "sensor accuracy. Broad physical limits and repeated-value checks can "
    "produce false positives. Missing and duplicate timestamps describe "
    "data continuity problems, not necessarily sensor failure. Technician "
    "inspection and comparison with original records are recommended before "
    "permanent data exclusion or correction.",
    styles["BodySmall"]
))

story.append(Paragraph("6. Conclusion", styles["Section"]))
story.append(Paragraph(
    "S05 should receive the first technician inspection, followed by S03. "
    "S06 and S08 require investigation of timestamp continuity and data "
    "handling. GPS warnings should be handled as a separate metadata issue. "
    "All automated flags should remain traceable for review.",
    styles["BodySmall"]
))

def add_page_number(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.grey)
    canvas.drawRightString(
        A4[0] - 16*mm, 7*mm, f"Page {doc.page}"
    )
    canvas.restoreState()

doc.build(story, onFirstPage=add_page_number, onLaterPages=add_page_number)
print(f"Report created: {output_path}")
print(f"Flags included: {total_flags}")
