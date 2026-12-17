"""ReportLab reports built only from canonical stored metrics."""

from __future__ import annotations

from pathlib import Path
from typing import Any


def _value(value: Any) -> str:
    return "Undefined" if value is None else str(value)


def build_pdf_report(output: str | Path, *, title: str, sections: list[dict[str, Any]]) -> Path:
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import letter
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib.units import inch
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    except ImportError as exc:
        raise RuntimeError("ReportLab is not installed") from exc
    destination = Path(output).resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()
    story: list[Any] = [Paragraph(title, styles["Title"]), Spacer(1, 0.2 * inch)]
    for section in sections:
        story.append(Paragraph(_value(section.get("heading")), styles["Heading2"]))
        rows = [[_value(row.get("label")), _value(row.get("value"))] for row in section.get("rows", [])]
        if rows:
            table = Table(rows, repeatRows=0, hAlign="LEFT")
            table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.whitesmoke), ("GRID", (0, 0), (-1, -1), 0.25, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
            story.extend([table, Spacer(1, 0.18 * inch)])
        if section.get("note"):
            story.append(Paragraph(_value(section["note"]), styles["BodyText"]))
    SimpleDocTemplate(str(destination), pagesize=letter, title=title[:120]).build(story)
    return destination
