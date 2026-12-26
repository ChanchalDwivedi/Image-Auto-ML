"""Professional PDF reports built only from persisted project and model data.

ReportLab's built-in Helvetica/Courier faces are the portable fallback. Branded
font files are not bundled with the application, so this module never downloads
fonts or silently aliases a different family as Sora, Inter, or JetBrains Mono.
Charts are drawn as vector flowables so no optional plotting dependency is needed.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from html import escape
import math
from pathlib import Path
import re
from typing import Any, Iterable, Mapping, Sequence

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.platypus import (
    BaseDocTemplate, Flowable, Frame, Image, KeepTogether, LongTable, PageBreak,
    PageTemplate, Paragraph, Spacer, Table, TableStyle,
)
from reportlab.platypus.tableofcontents import TableOfContents
from reportlab.pdfgen.canvas import Canvas


PAGE_W, PAGE_H = A4
MARGIN_X = 18 * mm
MARGIN_Y = 20 * mm
BRAND = colors.HexColor("#4F46E5")
VIOLET = colors.HexColor("#7C3AED")
SKY = colors.HexColor("#0EA5E9")
INK = colors.HexColor("#0F172A")
MUTED = colors.HexColor("#475569")
RULE = colors.HexColor("#DCE3F0")
PALE = colors.HexColor("#F8FAFC")
PALE_BRAND = colors.HexColor("#EEF2FF")
GREEN = colors.HexColor("#047857")
RED = colors.HexColor("#B42318")
BODY_FONT = "Helvetica"
BODY_BOLD = "Helvetica-Bold"
MONO_FONT = "Courier"
CHART_COLORS = (BRAND, VIOLET, SKY, GREEN, colors.HexColor("#D97706"))
LOGO_PATH = Path(__file__).resolve().parents[1] / "assets" / "report-logo.png"
_SECRET_ASSIGNMENT = re.compile(
    r"(?i)\b(api[_ -]?key|access[_ -]?token|refresh[_ -]?token|secret|password|authorization)"
    r"\s*[:=]\s*[^\s,;]+"
)
_INLINE_TOKEN = re.compile(r"(?i)\b(?:bearer\s+[a-z0-9._~+/=-]{16,}|(?:sk|pk|ghp|github_pat|xox[baprs])[-_][a-z0-9_-]{12,})")
_PRIVATE_PATH = re.compile(r"(?<![\w])(?:[A-Za-z]:[\\/]|/(?:home|users|var|tmp|mnt|private|data|srv)/)[^\r\n,;]+")
_EMAIL = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE)


def _text(value: Any, *, missing: str = "Not available") -> str:
    if value is None or value == "":
        return missing
    safe = _SECRET_ASSIGNMENT.sub(r"\1=[redacted]", str(value))
    safe = _INLINE_TOKEN.sub("[credential removed]", safe)
    safe = _PRIVATE_PATH.sub("[private path removed]", safe)
    return _EMAIL.sub("[email removed]", safe)


def _paragraph(value: Any, style: ParagraphStyle) -> Paragraph:
    return Paragraph(escape(_text(value)), style)


def _number(value: Any, digits: int = 4) -> str:
    if value is None:
        return "Not available"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "Not available"
    if not math.isfinite(number):
        return "Not available"
    return f"{number:,.{digits}f}"


def _percent(value: Any, digits: int = 2) -> str:
    if value is None:
        return "Not available"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "Not available"
    if not math.isfinite(number):
        return "Not available"
    return f"{number * 100:.{digits}f}%"


def _integer(value: Any) -> str:
    try:
        return f"{int(value):,}" if value is not None else "Not available"
    except (TypeError, ValueError, OverflowError):
        return "Not available"


def _bytes(value: Any) -> str:
    try:
        size = int(value)
    except (TypeError, ValueError, OverflowError):
        return "Not available"
    if size < 0:
        return "Not available"
    if size < 1024:
        return f"{size:,} bytes"
    if size < 1024**2:
        return f"{size / 1024:,.2f} KiB"
    return f"{size / 1024**2:,.2f} MiB"


def _duration(value: Any) -> str:
    try:
        seconds = float(value)
    except (TypeError, ValueError):
        return "Not available"
    if not math.isfinite(seconds) or seconds < 0:
        return "Not available"
    return f"{seconds:,.2f} s"


def _datetime(value: Any) -> str:
    if value is None:
        return "Not available"
    if isinstance(value, str):
        return value
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC") if value.tzinfo else value.strftime("%Y-%m-%d %H:%M")
    if isinstance(value, date):
        return value.isoformat()
    return "Not available"


def _nested(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _history_by_architecture(rows: Any) -> dict[str, list[dict[str, Any]]]:
    result: dict[str, list[dict[str, Any]]] = {}
    if isinstance(rows, list):
        for row in rows:
            if not isinstance(row, dict):
                continue
            architecture = row.get("architecture")
            if isinstance(architecture, str) and architecture:
                result.setdefault(architecture, []).append(row)
    for entries in result.values():
        entries.sort(key=lambda row: (row.get("epoch") is None, row.get("epoch", 0)))
    return result


def _ranking(models: Sequence[Mapping[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, str]]:
    valid: list[tuple[Mapping[str, Any], float, float, int]] = []
    exclusions: dict[str, str] = {}
    for model in models:
        name = str(model.get("architecture") or "Unknown model")
        try:
            macro_f1 = float(model["macro_f1"])
            latency = float(model["latency_ms_median"])
            size = int(model["artifact_size_bytes"])
            if not all(math.isfinite(item) for item in (macro_f1, latency)) or latency <= 0 or size <= 0:
                raise ValueError
        except (KeyError, TypeError, ValueError, OverflowError):
            missing = [key for key in ("macro_f1", "latency_ms_median", "artifact_size_bytes") if model.get(key) is None]
            exclusions[name] = "Missing or invalid " + ", ".join(missing or ["benchmark values"])
            continue
        valid.append((model, macro_f1, latency, size))
    if not valid:
        return [], exclusions
    fastest = min(item[2] for item in valid)
    smallest = min(item[3] for item in valid)
    ranked: list[dict[str, Any]] = []
    for model, macro_f1, latency, size in valid:
        f1_component = 70 * macro_f1
        latency_ratio = fastest / latency
        size_ratio = smallest / size
        latency_component = 20 * latency_ratio
        size_component = 10 * size_ratio
        ranked.append({
            "architecture": str(model.get("architecture") or "Unknown model"),
            "macro_f1": macro_f1,
            "latency": latency,
            "size": size,
            "f1_component": f1_component,
            "latency_ratio": latency_ratio,
            "size_ratio": size_ratio,
            "latency_component": latency_component,
            "size_component": size_component,
            "score": f1_component + latency_component + size_component,
        })
    ranked.sort(key=lambda item: (-item["score"], item["architecture"]))
    return ranked, exclusions


class _BrandStyles:
    def __init__(self):
        base = getSampleStyleSheet()
        self.cover_title = ParagraphStyle("CoverTitle", parent=base["Title"], fontName=BODY_BOLD,
                                          fontSize=25, leading=30, textColor=INK, alignment=TA_LEFT,
                                          spaceAfter=8)
        self.cover_subtitle = ParagraphStyle("CoverSubtitle", parent=base["Normal"], fontName=BODY_FONT,
                                             fontSize=11, leading=16, textColor=MUTED, spaceAfter=16)
        self.h1 = ParagraphStyle("ReportHeading1", parent=base["Heading1"], fontName=BODY_BOLD,
                                 fontSize=15, leading=19, textColor=INK, spaceBefore=12, spaceAfter=8,
                                 keepWithNext=True)
        self.toc_title = ParagraphStyle("ReportTOCTitle", parent=self.h1, spaceBefore=0,
                                        spaceAfter=10, keepWithNext=True)
        self.h2 = ParagraphStyle("ReportHeading2", parent=base["Heading2"], fontName=BODY_BOLD,
                                 fontSize=10, leading=13, textColor=BRAND, spaceBefore=7, spaceAfter=5,
                                 keepWithNext=True)
        self.body = ParagraphStyle("ReportBody", parent=base["BodyText"], fontName=BODY_FONT,
                                   fontSize=8.5, leading=12, textColor=INK, spaceAfter=5)
        self.small = ParagraphStyle("ReportSmall", parent=self.body, fontSize=7.2, leading=9.5,
                                    textColor=MUTED, spaceAfter=3)
        self.table = ParagraphStyle("ReportTable", parent=self.body, fontSize=7.25, leading=9,
                                    spaceAfter=0)
        self.table_header = ParagraphStyle("ReportTableHeader", parent=self.table, fontName=BODY_BOLD,
                                           textColor=colors.white)
        self.caption = ParagraphStyle("ReportCaption", parent=self.small, fontName=BODY_BOLD,
                                      textColor=MUTED, spaceBefore=3, spaceAfter=5)
        self.callout = ParagraphStyle("ReportCallout", parent=self.body, fontName=BODY_BOLD,
                                      textColor=INK, backColor=PALE_BRAND, borderColor=RULE,
                                      borderWidth=.5, borderPadding=8, spaceBefore=5, spaceAfter=7)
        self.toc = ParagraphStyle("ReportTOC", parent=base["Normal"], fontName=BODY_FONT,
                                  fontSize=9, leading=13, leftIndent=14, firstLineIndent=-14,
                                  textColor=INK, spaceAfter=3)
        self.toc.level1 = ParagraphStyle("ReportTOCLevel1", parent=self.toc, fontName=BODY_BOLD,
                                         fontSize=9, leftIndent=12, firstLineIndent=-12,
                                         textColor=BRAND, spaceBefore=4)
        self.mono = ParagraphStyle("ReportMono", parent=self.small, fontName=MONO_FONT,
                                   fontSize=6.8, leading=9, textColor=INK, wordWrap="CJK")


class _NumberedCanvas(Canvas):
    """Canvas pass that prints stable Page X of Y after the full story is laid out."""
    def __init__(self, *args: Any, **kwargs: Any):
        super().__init__(*args, **kwargs)
        self._page_states: list[dict[str, Any]] = []

    def showPage(self) -> None:
        self._page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self) -> None:
        page_count = len(self._page_states)
        for state in self._page_states:
            self.__dict__.update(state)
            self.saveState()
            self.setStrokeColor(RULE)
            self.setLineWidth(.45)
            self.line(MARGIN_X, 13 * mm, PAGE_W - MARGIN_X, 13 * mm)
            self.setFont(BODY_FONT, 7)
            self.setFillColor(MUTED)
            self.drawString(MARGIN_X, 8.5 * mm, "CLASVIORA AI | Model reporting")
            self.drawRightString(PAGE_W - MARGIN_X, 8.5 * mm,
                                 f"Page {self._pageNumber} of {page_count}")
            self.restoreState()
            Canvas.showPage(self)
        Canvas.save(self)


class _ReportDoc(BaseDocTemplate):
    def __init__(self, output: str | Path, title: str):
        self.report_title = title[:160]
        super().__init__(str(Path(output).resolve()), pagesize=A4,
                         leftMargin=MARGIN_X, rightMargin=MARGIN_X,
                         topMargin=MARGIN_Y, bottomMargin=MARGIN_Y,
                         title=self.report_title, author="CLASVIORA AI")
        frame = Frame(MARGIN_X, MARGIN_Y, PAGE_W - 2 * MARGIN_X,
                      PAGE_H - 2 * MARGIN_Y, leftPadding=0, rightPadding=0,
                      topPadding=2 * mm, bottomPadding=2 * mm, id="report-frame")
        self.addPageTemplates(PageTemplate(id="report", frames=frame, onPage=self._page_chrome))
        self._toc_counter = 0

    def beforeDocument(self) -> None:
        # multiBuild performs several passes; bookmark keys must be stable so
        # the TOC can converge after page numbers settle.
        self._toc_counter = 0

    def _page_chrome(self, canvas: Canvas, doc: BaseDocTemplate) -> None:
        if canvas.getPageNumber() <= 1:
            return
        canvas.saveState()
        if LOGO_PATH.is_file():
            canvas.drawImage(str(LOGO_PATH), MARGIN_X, PAGE_H - 13 * mm,
                             width=31 * mm, height=7.35 * mm, preserveAspectRatio=True,
                             anchor="sw", mask="auto")
        else:
            canvas.setFillColor(BRAND)
            canvas.setFont(BODY_BOLD, 8)
            canvas.drawString(MARGIN_X, PAGE_H - 10.5 * mm, "CLASVIORA AI")
        canvas.setStrokeColor(RULE)
        canvas.setLineWidth(.45)
        canvas.line(MARGIN_X, PAGE_H - 15 * mm, PAGE_W - MARGIN_X, PAGE_H - 15 * mm)
        canvas.restoreState()

    def afterFlowable(self, flowable: Flowable) -> None:
        if isinstance(flowable, Paragraph) and flowable.style.name == "ReportHeading1":
            self._toc_counter += 1
            key = f"report-section-{self._toc_counter}"
            text_value = flowable.getPlainText()
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(text_value, key, level=0, closed=False)
            self.notify("TOCEntry", (0, text_value, self.page, key))


class _BarChart(Flowable):
    def __init__(self, values: Sequence[tuple[str, float, str]], *, percent: bool = False,
                 value_suffix: str = "", label_width: float = 135, row_height: float = 25):
        super().__init__()
        self.values = list(values)
        self.percent = percent
        self.value_suffix = value_suffix
        self.label_width = label_width
        self.row_height = row_height
        self.width = 0
        self.height = max(74, 40 + len(self.values) * row_height)

    def wrap(self, avail_width: float, avail_height: float) -> tuple[float, float]:
        self.width = avail_width
        return self.width, self.height

    def draw(self) -> None:
        c = self.canv
        if not self.values:
            return
        valid = [max(0.0, value) for _, value, _ in self.values if math.isfinite(value)]
        maximum = max(valid, default=1.0) or 1.0
        bar_left = self.label_width
        val_w = 64
        bar_w = max(70, self.width - bar_left - val_w - 12)
        top = self.height - 20
        c.saveState()
        c.setFont(BODY_FONT, 6.5)
        c.setFillColor(MUTED)
        for tick in range(5):
            x = bar_left + bar_w * tick / 4
            c.setStrokeColor(RULE)
            c.line(x, 12, x, self.height - 12)
            c.drawCentredString(x, self.height - 9, f"{maximum * tick / 4:.0f}{'%' if self.percent else ''}")
        for index, (label, value, display) in enumerate(self.values):
            y = top - (index + 1) * self.row_height + 4
            label_style = ParagraphStyle("chartLabel", fontName=BODY_FONT, fontSize=7,
                                         leading=8, textColor=INK)
            paragraph = Paragraph(escape(label), label_style)
            _, paragraph_h = paragraph.wrap(self.label_width - 8, self.row_height - 3)
            paragraph.drawOn(c, 0, y + max(0, (self.row_height - paragraph_h) / 2))
            amount = max(0.0, value) if math.isfinite(value) else 0.0
            c.setFillColor(PALE_BRAND)
            c.roundRect(bar_left, y + 2, bar_w, 12, 3, fill=1, stroke=0)
            c.setFillColor(CHART_COLORS[index % len(CHART_COLORS)])
            c.roundRect(bar_left, y + 2, max(1.5, bar_w * min(1, amount / maximum)), 12, 3, fill=1, stroke=0)
            c.setFillColor(INK)
            c.setFont(BODY_BOLD, 6.7)
            c.drawRightString(self.width, y + 5, display)
        c.restoreState()


class _CurveChart(Flowable):
    def __init__(self, series: Sequence[tuple[str, Sequence[float], colors.Color]], *, y_label: str):
        super().__init__()
        self.series = [(name, [float(item) for item in values if _finite(item)], color)
                       for name, values, color in series]
        self.y_label = y_label
        self.width = 0
        self.height = 185
        self.legend_rows = 1

    def wrap(self, avail_width: float, avail_height: float) -> tuple[float, float]:
        self.width = avail_width
        available = max(120, avail_width - 55)
        used = 0.0
        self.legend_rows = 1
        for name, _, _ in self.series:
            needed = stringWidth(name, BODY_FONT, 6.5) + 23
            if used and used + needed > available:
                self.legend_rows += 1
                used = 0.0
            used += needed
        self.height = 164 + max(0, self.legend_rows - 1) * 10
        return self.width, self.height

    def draw(self) -> None:
        groups = [(name, values, color) for name, values, color in self.series if values]
        if not groups:
            return
        c = self.canv
        left, right, bottom = 38, self.width - 18, 29
        top = self.height - 30 - self.legend_rows * 10
        all_values = [value for _, values, _ in groups for value in values]
        low, high = min(all_values), max(all_values)
        spread = high - low or max(abs(high) * .1, .01)
        low -= spread * .08
        high += spread * .08
        chart_w, chart_h = right - left, top - bottom
        c.saveState()
        c.setFont(BODY_FONT, 6.5)
        for tick in range(5):
            y = bottom + chart_h * tick / 4
            value = low + (high - low) * tick / 4
            c.setStrokeColor(RULE)
            c.line(left, y, right, y)
            c.setFillColor(MUTED)
            c.drawRightString(left - 5, y - 2, f"{value:.3g}")
        longest = max((len(values) for _, values, _ in groups), default=1)
        for index in range(5):
            x = left + chart_w * index / 4
            c.setFillColor(MUTED)
            c.drawCentredString(x, 14, f"{round(1 + (longest - 1) * index / 4)}")
        c.setFillColor(MUTED)
        c.drawString(left, 2, "Epoch")
        legend_x = left
        legend_row = 0
        legend_limit = right
        for name, _, color in groups:
            needed = stringWidth(name, BODY_FONT, 6.5) + 23
            if legend_x and legend_x + needed > legend_limit:
                legend_row += 1
                legend_x = left
            legend_y = self.height - 11 - legend_row * 10
            c.setStrokeColor(color)
            c.setLineWidth(1.8)
            c.line(legend_x, legend_y, legend_x + 10, legend_y)
            c.setFillColor(MUTED)
            c.setFont(BODY_FONT, 6.5)
            c.drawString(legend_x + 14, legend_y - 2.1, name)
            legend_x += needed
        for name, values, color in groups:
            if not values:
                continue
            points = []
            for i, value in enumerate(values):
                x = left if len(values) == 1 else left + chart_w * i / (len(values) - 1)
                y = bottom + chart_h * (value - low) / (high - low)
                points.append((x, y))
            c.setStrokeColor(color)
            c.setLineWidth(1.7)
            if len(points) == 1:
                c.setFillColor(color)
                c.circle(points[0][0], points[0][1], 2.4, fill=1, stroke=0)
            else:
                path = c.beginPath()
                path.moveTo(*points[0])
                for x, y in points[1:]:
                    path.lineTo(x, y)
                c.drawPath(path, stroke=1, fill=0)
        c.restoreState()


def _finite(value: Any) -> bool:
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError, OverflowError):
        return False


class _Composer:
    def __init__(self, *, title: str, subtitle: str, data: Mapping[str, Any]):
        self.title = title
        self.subtitle = subtitle
        self.data = data
        self.styles = _BrandStyles()
        self.story: list[Any] = []
        self.section_number = 0
        self.figure_number = 0
        self.table_number = 0
        self.toc = TableOfContents()
        self.toc.levelStyles = [self.styles.toc.level1]
        self.toc.dotsMinLevel = 0

    @property
    def project(self) -> Mapping[str, Any]:
        return _nested(self.data.get("project"))

    @property
    def run(self) -> Mapping[str, Any]:
        return _nested(self.data.get("run"))

    def section(self, title: str) -> None:
        self.section_number += 1
        self.story.append(Paragraph(f"{self.section_number:02d}. {escape(title)}", self.styles.h1))

    def subsection(self, title: str) -> None:
        self.story.append(Paragraph(escape(title), self.styles.h2))

    def body(self, text: str) -> None:
        self.story.append(Paragraph(escape(_text(text)), self.styles.body))

    def note(self, text: str) -> None:
        self.story.append(Paragraph(escape(_text(text)), self.styles.callout))

    def table(self, title: str, headers: Sequence[str], rows: Iterable[Sequence[Any]],
              widths: Sequence[float] | None = None, *, compact: bool = False,
              heat: Sequence[Sequence[float]] | None = None) -> None:
        body_rows = list(rows)
        if not body_rows:
            body_rows = [["Not available" for _ in headers]]
        self.table_number += 1
        self.story.append(Paragraph(f"Table {self.table_number}. {escape(title)}", self.styles.caption))
        data = [[_paragraph(value, self.styles.table_header) for value in headers]]
        for row in body_rows:
            data.append([_paragraph(value, self.styles.small if compact else self.styles.table) for value in row])
        table = LongTable(data, colWidths=list(widths) if widths else None,
                          repeatRows=1, hAlign="LEFT", splitByRow=1)
        commands: list[tuple[Any, ...]] = [
            ("BACKGROUND", (0, 0), (-1, 0), BRAND),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), .35, RULE),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]
        for row_index in range(1, len(data)):
            if row_index % 2 == 0:
                commands.append(("BACKGROUND", (0, row_index), (-1, row_index), PALE))
        if heat:
            for row_index, row_values in enumerate(heat, start=1):
                for col_index, intensity in enumerate(row_values, start=1):
                    value = min(1.0, max(0.0, float(intensity)))
                    tint = colors.Color(1 - .72 * value, 1 - .68 * value, 1 - .08 * value)
                    commands.append(("BACKGROUND", (col_index, row_index), (col_index, row_index), tint))
        table.setStyle(TableStyle(commands))
        self.story.extend([table, Spacer(1, 4)])

    def figure(self, title: str, chart: Flowable, *, note: str | None = None) -> None:
        self.figure_number += 1
        self.story.append(Paragraph(f"Figure {self.figure_number}. {escape(title)}", self.styles.caption))
        self.story.append(chart)
        if note:
            self.story.append(Paragraph(escape(note), self.styles.small))
        self.story.append(Spacer(1, 5))

    def cover_and_toc(self) -> None:
        if LOGO_PATH.is_file():
            logo = Image(str(LOGO_PATH), width=63 * mm, height=15 * mm, kind="proportional")
            logo.hAlign = "LEFT"
            self.story.extend([Spacer(1, 30 * mm), logo, Spacer(1, 13 * mm)])
        else:
            self.story.extend([Spacer(1, 35 * mm), Paragraph("CLASVIORA AI", self.styles.h1)])
        self.story.append(Paragraph(escape(self.title), self.styles.cover_title))
        self.story.append(Paragraph(escape(_text(self.subtitle)), self.styles.cover_subtitle))
        project = self.project
        run = self.run
        cover = [
            ("Project", _text(project.get("project_name"))),
            ("Project ID", _text(project.get("project_id"))),
            ("Evaluation run", _text(run.get("run_id"))),
            ("Run status", _text(run.get("run_status"))),
            ("Generated", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")),
        ]
        rows = [[_paragraph(label, self.styles.table_header), _paragraph(value, self.styles.table)]
                for label, value in cover]
        info = Table(rows, colWidths=[39 * mm, 115 * mm], hAlign="LEFT")
        info.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), BRAND),
            ("GRID", (0, 0), (-1, -1), .45, RULE),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ]))
        self.story.extend([info, Spacer(1, 12 * mm),
                           Paragraph("This report uses persisted project and evaluation records. Missing fields are identified in the report.", self.styles.small),
                           PageBreak(), Paragraph("Contents", self.styles.toc_title), self.toc, PageBreak()])

    def render(self, output: str | Path) -> Path:
        destination = Path(output).resolve()
        destination.parent.mkdir(parents=True, exist_ok=True)
        doc = _ReportDoc(destination, self.title)
        doc.multiBuild(self.story, canvasmaker=_NumberedCanvas)
        return destination


def _mapping_rows(model: Mapping[str, Any]) -> list[tuple[str, str]]:
    class_map = _nested(model.get("class_map"))
    try:
        ordered = sorted(class_map.items(), key=lambda item: (int(item[1]), str(item[0])))
    except (TypeError, ValueError):
        ordered = []
    return [(str(index), str(name)) for name, index in ordered]


def _safe_config(config: Any) -> list[tuple[str, str]]:
    allowed = {"epochs", "batch_size", "learning_rate", "weight_decay", "seed", "precision", "device", "input_size", "optimizer", "scheduler"}
    values = _nested(config)
    return [(key, _text(values[key])) for key in sorted(allowed) if key in values]


def _recorded_fields(data: Mapping[str, Any], model: Mapping[str, Any]) -> list[tuple[str, str]]:
    run = _nested(data.get("run"))
    prep = _nested(model.get("preprocess")) or _nested(run.get("preprocessing"))
    hardware = _nested(run.get("hardware"))
    context = _nested(model.get("benchmark_context"))
    rows = [
        ("Input size", _text(prep.get("input_size"))),
        ("Normalization mean", _text(prep.get("mean"))),
        ("Normalization standard deviation", _text(prep.get("std"))),
        ("Interpolation", _text(prep.get("interpolation"))),
        ("Device", _text(hardware.get("device"))),
        ("CPU count", _text(hardware.get("cpu_count"))),
        ("Benchmark warmups", _text(context.get("warmup_count"))),
        ("Benchmark samples", _text(context.get("timing_count"))),
        ("Benchmark threads", _text(context.get("threads"))),
        ("Benchmark batch size", _text(context.get("batch_size"))),
        ("Benchmark precision", _text(context.get("precision"))),
    ]
    config_rows = _safe_config(model.get("config"))
    if config_rows:
        rows.extend((f"Training {key}", value) for key, value in config_rows)
    else:
        rows.append(("Training configuration", "Not available - no configuration values were persisted"))
    return rows


def _metric_rows(model: Mapping[str, Any], rank_score: float | None = None) -> list[tuple[str, str]]:
    result = [
        ("Classification accuracy", _percent(model.get("accuracy"))),
        ("Macro precision", _percent(model.get("macro_precision"))),
        ("Macro recall", _percent(model.get("macro_recall"))),
        ("Macro F1-score", _percent(model.get("macro_f1"))),
        ("Weighted precision", _percent(model.get("weighted_precision"))),
        ("Weighted recall", _percent(model.get("weighted_recall"))),
        ("Weighted F1-score", _percent(model.get("weighted_f1"))),
    ]
    if rank_score is not None:
        result.append(("Composite recommendation score (0-100; not accuracy)", f"{rank_score:.6f}"))
    return result


def _confusion_story(composer: _Composer, model: Mapping[str, Any], confusion: Mapping[str, Any] | None) -> None:
    if not confusion:
        composer.note("Confusion matrices are not available because no persisted confusion record exists for this architecture.")
        return
    labels = confusion.get("labels")
    if not isinstance(labels, list):
        class_map = _nested(model.get("class_map"))
        try:
            labels = [name for name, _ in sorted(class_map.items(), key=lambda item: int(item[1]))]
        except (TypeError, ValueError):
            labels = []
    raw = confusion.get("matrix")
    normalized = confusion.get("normalized_matrix")
    if not labels or not isinstance(raw, list) or len(raw) != len(labels):
        composer.note("Confusion matrices are not available because the persisted class mapping and matrix do not agree.")
        return
    composer.subsection("Class index mapping")
    composer.table("Class index mapping used by the matrices", ["Index", "Class label"],
                   [(index, label) for index, label in enumerate(labels)],
                   [28 * mm, 130 * mm], compact=True)
    matrix_width = 8
    for start in range(0, len(labels), matrix_width):
        end = min(len(labels), start + matrix_width)
        header = ["Actual / Predicted"] + [f"{idx}" for idx in range(start, end)]
        raw_rows: list[list[str]] = []
        raw_heat: list[list[float]] = []
        norm_rows: list[list[str]] = []
        norm_heat: list[list[float]] = []
        for row_index in range(len(labels)):
            row = raw[row_index]
            if not isinstance(row, list) or len(row) != len(labels):
                composer.note("Confusion matrices are not available because the stored matrix dimensions do not match the class mapping.")
                return
            raw_values = row[start:end]
            raw_rows.append([f"{row_index}"] + [_integer(value) for value in raw_values])
            max_count = max((float(value) for matrix_row in raw for value in matrix_row), default=1.0) or 1.0
            raw_heat.append([float(value) / max_count for value in raw_values])
            if isinstance(normalized, list) and row_index < len(normalized) and isinstance(normalized[row_index], list) and len(normalized[row_index]) == len(labels):
                norm_values = normalized[row_index][start:end]
                norm_rows.append([f"{row_index}"] + [_percent(value, 1) for value in norm_values])
                norm_heat.append([float(value) if _finite(value) else 0.0 for value in norm_values])
        widths = [28 * mm] + [(PAGE_W - 2 * MARGIN_X - 28 * mm) / (end - start)] * (end - start)
        label = f"columns {start}-{end - 1}" if len(labels) > matrix_width else "all classes"
        composer.table(f"Raw confusion matrix, {label}", header, raw_rows, widths, compact=True, heat=raw_heat)
        if norm_rows:
            composer.table(f"Row-normalized confusion matrix, {label}", header, norm_rows, widths, compact=True, heat=norm_heat)
        else:
            composer.note("Normalized confusion matrix is not available in the persisted run.")


def build_pdf_report(output: str | Path, *, title: str, sections: list[dict[str, Any]]) -> Path:
    """Compatibility renderer for legacy summary-only reports."""
    composer = _Composer(title=title, subtitle="Persisted project summary", data={"project": {}, "run": {}})
    composer.cover_and_toc()
    for section in sections:
        composer.section(_text(section.get("heading"), missing="Report section"))
        rows = section.get("rows") if isinstance(section.get("rows"), list) else []
        if rows:
            composer.table(_text(section.get("heading")), ["Field", "Recorded value"],
                           [(_text(row.get("label")), _text(row.get("value"))) for row in rows if isinstance(row, dict)],
                           [48 * mm, 110 * mm])
        if section.get("note"):
            composer.body(_text(section.get("note")))
    return composer.render(output)


def build_evaluation_report(output: str | Path, *, data: Mapping[str, Any], architecture: str) -> Path:
    models = list(data.get("models") or [])
    model = next((item for item in models if str(item.get("architecture")) == architecture), None)
    if model is None:
        raise ValueError("architecture has no persisted evaluation metrics")
    ranked, _ = _ranking(models)
    score = next((item["score"] for item in ranked if item["architecture"] == architecture), None)
    composer = _Composer(title="Model Evaluation Report", subtitle=f"Individual evaluation | {architecture}", data=data)
    composer.cover_and_toc()
    project, run = composer.project, composer.run

    composer.section("Project and model details")
    composer.table("Project, run, and model identifiers", ["Field", "Persisted value"], [
        ("Project name", _text(project.get("project_name"))),
        ("Project ID", _text(project.get("project_id"))),
        ("Project status", _text(project.get("project_status"))),
        ("Project created", _datetime(project.get("project_created_at"))),
        ("Project updated", _datetime(project.get("project_updated_at"))),
        ("Evaluation run ID", _text(run.get("run_id"))),
        ("Evaluation status", _text(run.get("run_status"))),
        ("Dataset ID", _text(run.get("dataset_id"))),
        ("Architecture", architecture),
        ("Started", _datetime(run.get("started_at"))),
        ("Finished", _datetime(run.get("finished_at"))),
    ], [48 * mm, 110 * mm])
    classes = list(data.get("classes") or [])
    if classes:
        composer.table("Project classes and saved descriptions", ["Class", "Description"],
                       [(item.get("name"), item.get("description")) for item in classes],
                       [42 * mm, 116 * mm])
    class_map_rows = _mapping_rows(model)
    if class_map_rows:
        composer.table("Persisted model class mapping", ["Index", "Class label"], class_map_rows,
                       [28 * mm, 130 * mm], compact=True)
    else:
        composer.note("Class mapping is not available in the persisted model metadata.")

    composer.section("Dataset analysis and splitting")
    stats = _nested(run.get("dataset_stats"))
    counts = _nested(stats.get("counts"))
    total = sum(int(value) for value in counts.values() if isinstance(value, (int, float)) and value >= 0)
    if counts:
        composer.table("Accepted class distribution", ["Class", "Accepted images", "Share"],
                       [(name, _integer(value), f"{float(value) / total:.2%}" if total else "Not available") for name, value in counts.items()],
                       [70 * mm, 45 * mm, 43 * mm])
    else:
        composer.note("Class distribution is not available because per-class accepted counts were not persisted.")
    splits = _nested(stats.get("splits"))
    composer.table("Persisted split sizes", ["Split", "Images"],
                   [(name, _integer(value)) for name, value in splits.items()], [90 * mm, 68 * mm])
    composer.table("Dataset and held-out split metadata", ["Field", "Recorded value"], [
        ("Dataset identifier", _text(run.get("dataset_id"))),
        ("Held-out test size", _integer(run.get("test_size"))),
        ("Split fingerprint", run.get("split_fingerprint")),
        ("Collection source", stats.get("source")),
        ("Split method", "Not available - method is not persisted on the evaluation run"),
        ("Class-level split counts", "Not available - only total split sizes are persisted"),
    ], [55 * mm, 103 * mm])
    manifest = _nested(data.get("manifest_summary"))
    composer.section("Licensing and image quality summary")
    if manifest:
        composer.table("Accepted dataset license summary", ["License", "Accepted assets"],
                       [(key, _integer(value)) for key, value in _nested(manifest.get("license_counts")).items()],
                       [100 * mm, 58 * mm])
        composer.table("Accepted dataset source summary", ["Source", "Accepted assets"],
                       [(key, _integer(value)) for key, value in _nested(manifest.get("provider_counts")).items()],
                       [100 * mm, 58 * mm])
        composer.table("Accepted image dimensions", ["Dimensions", "Count"],
                       [(key, _integer(value)) for key, value in _nested(manifest.get("dimension_counts")).items()],
                       [100 * mm, 58 * mm])
    else:
        composer.note("The retained dataset manifest is unavailable. Per-asset licensing and image-dimension summaries cannot be reconstructed from the evaluation record.")

    composer.section("Model architecture and training configuration")
    composer.table("Architecture and recorded configuration", ["Field", "Value"], [
        ("Architecture", architecture),
        ("Total parameters", _integer(model.get("total_params"))),
        ("Trainable parameters", _integer(model.get("trainable_params"))),
        ("Best epoch", _integer(run.get("best_epoch"))),
        *_recorded_fields(data, model),
    ], [55 * mm, 103 * mm], compact=True)
    versions = _nested(model.get("versions"))
    composer.table("Persisted software version metadata", ["Component", "Version"],
                   [(key, value) for key, value in sorted(versions.items())], [70 * mm, 88 * mm], compact=True)

    composer.section("Training history and curves")
    history = _history_by_architecture(run.get("training_history")).get(architecture, [])
    if history:
        for key, title, percent in (("train_accuracy", "Training and validation accuracy", True),
                                    ("train_loss", "Training and validation loss", False),
                                    ("val_f1", "Validation F1-score", True)):
            validation_key = "val_accuracy" if key == "train_accuracy" else "val_loss" if key == "train_loss" else None
            train_values = [float(row[key]) for row in history if _finite(row.get(key))]
            series: list[tuple[str, Sequence[float], colors.Color]] = []
            if train_values:
                series.append(("Training" if key != "val_f1" else "Validation F1", train_values, BRAND))
            if validation_key:
                validation = [float(row[validation_key]) for row in history if _finite(row.get(validation_key))]
                if validation:
                    series.append(("Validation", validation, VIOLET))
            if series:
                composer.figure(title, _CurveChart(series, y_label=title),
                                note="Values are the persisted epoch history; no curve values were interpolated.")
        headers = ["Epoch", "Train accuracy", "Validation accuracy", "Train loss", "Validation loss", "Validation F1"]
        rows = [(item.get("epoch"), _percent(item.get("train_accuracy")), _percent(item.get("val_accuracy")),
                 _number(item.get("train_loss")), _number(item.get("val_loss")), _percent(item.get("val_f1")))
                for item in history]
        composer.table("Persisted epoch history", headers, rows,
                       [18 * mm, 28 * mm, 30 * mm, 24 * mm, 29 * mm, 29 * mm], compact=True)
    else:
        composer.note("Training curves are not available because no epoch history was persisted for this architecture.")

    composer.section("Overall evaluation metrics")
    composer.table("Held-out test metrics", ["Metric", "Measured value"], _metric_rows(model, score),
                   [92 * mm, 66 * mm])
    composer.note("Classification metrics describe held-out predictions. The composite recommendation score is a separate 0-100 ranking measure and is not classification accuracy.")

    composer.section("Class-wise evaluation metrics")
    class_rows = [item for item in data.get("class_metrics", []) if item.get("architecture") == architecture]
    if class_rows:
        composer.table("Per-class precision, recall, F1, and support", ["Class", "Support", "Precision", "Recall", "F1-score"],
                       [(item.get("class_label"), _integer(item.get("support")), _percent(item.get("precision")),
                         _percent(item.get("recall")), _percent(item.get("f1"))) for item in class_rows],
                       [52 * mm, 24 * mm, 28 * mm, 27 * mm, 27 * mm])
    else:
        composer.note("Class-wise metrics are not available because no persisted class metric rows exist for this architecture.")

    composer.section("Confusion matrices")
    confusion = next((item for item in data.get("confusions", []) if item.get("architecture") == architecture), None)
    _confusion_story(composer, model, confusion)

    composer.section("Advanced metrics")
    composer.table("Optional metrics availability", ["Metric family", "Status"], [
        ("ROC-AUC", "Not available - not persisted for this evaluation"),
        ("Precision-recall curves and average precision", "Not available - not persisted for this evaluation"),
        ("Probability calibration metrics", "Not available - not persisted for this evaluation"),
        ("Classification metrics in this report", "Accuracy, macro and weighted precision/recall/F1, class support, and confusion matrices when persisted"),
    ], [65 * mm, 93 * mm])

    composer.section("Computational performance and exports")
    composer.table("Measured computation and model artifact", ["Measure", "Recorded value"], [
        ("Median model-only inference latency", f"{_number(model.get('latency_ms_median'), 3)} ms" if model.get("latency_ms_median") is not None else "Not available"),
        ("End-to-end inference latency", f"{_number(model.get('end_to_end_latency_ms'), 3)} ms" if model.get("end_to_end_latency_ms") is not None else "Not available"),
        ("Training duration", _duration(model.get("duration_seconds"))),
        ("Artifact size", _bytes(model.get("artifact_size_bytes"))),
        ("Artifact checksum", model.get("artifact_checksum")),
        ("Artifact verified as available", _text(model.get("artifact_available"))),
    ], [65 * mm, 93 * mm], compact=True)
    artifact_rows = [item for item in data.get("artifacts", []) if item.get("architecture") == architecture]
    composer.table("Persisted export records", ["Format", "Status", "Size", "Checksum", "Expires"],
                   [(item.get("format"), item.get("status"), _bytes(item.get("size_bytes")),
                     item.get("checksum_sha256"), _datetime(item.get("expires_at"))) for item in artifact_rows],
                   [23 * mm, 23 * mm, 27 * mm, 58 * mm, 27 * mm], compact=True)

    composer.section("Findings, limitations, and conclusion")
    composer.subsection("Findings")
    composer.table("Persisted measured findings", ["Finding", "Value"], [
        ("Architecture", architecture),
        ("Classification accuracy", _percent(model.get("accuracy"))),
        ("Macro F1-score", _percent(model.get("macro_f1"))),
        ("Median model-only latency", f"{_number(model.get('latency_ms_median'), 3)} ms" if model.get("latency_ms_median") is not None else "Not available"),
    ], [70 * mm, 88 * mm])
    composer.subsection("Limitations")
    missing = [label for label, value in (("per-asset license metadata", manifest), ("training history", history),
                                           ("class-wise metrics", class_rows), ("confusion matrix", confusion)) if not value]
    limitations = [f"{item} is unavailable in the retained records." for item in missing]
    limitations.extend(["Optional ROC/PR and calibration metrics were not persisted.",
                        "No raw dataset files or private storage paths are included in this report."])
    for item in limitations:
        composer.body(f"• {item}")
    composer.subsection("Conclusion")
    composer.body(f"This report records the persisted held-out evaluation for {architecture} in run {run.get('run_id')}. The measured values above are the report's conclusion basis; unavailable fields are explicitly identified.")

    composer.section("Technical appendix")
    composer.table("Run integrity and class mapping", ["Identifier", "Persisted value"], [
        ("Project ID", project.get("project_id")),
        ("Evaluation run ID", run.get("run_id")),
        ("Dataset ID", run.get("dataset_id")),
        ("Split fingerprint", run.get("split_fingerprint")),
        ("Architecture", architecture),
        ("Artifact checksum SHA-256", model.get("artifact_checksum")),
        ("Retention expiry", _datetime(run.get("retention_expires_at"))),
    ], [57 * mm, 101 * mm], compact=True)
    return composer.render(output)


def build_comparison_report(output: str | Path, *, data: Mapping[str, Any]) -> Path:
    models = list(data.get("models") or [])
    ranked, exclusions = _ranking(models)
    scores = {item["architecture"]: item["score"] for item in ranked}
    composer = _Composer(title="Model Comparison Report", subtitle="Multi-architecture held-out evaluation", data=data)
    composer.cover_and_toc()
    project, run = composer.project, composer.run

    composer.section("Project and shared dataset")
    composer.table("Shared project and evaluation context", ["Field", "Persisted value"], [
        ("Project name", project.get("project_name")),
        ("Project ID", project.get("project_id")),
        ("Project status", project.get("project_status")),
        ("Evaluation run ID", run.get("run_id")),
        ("Evaluation run status", run.get("run_status")),
        ("Dataset ID", run.get("dataset_id")),
        ("Held-out test size", _integer(run.get("test_size"))),
        ("Split fingerprint", run.get("split_fingerprint")),
        ("Run started", _datetime(run.get("started_at"))),
        ("Run finished", _datetime(run.get("finished_at"))),
    ], [55 * mm, 103 * mm])
    stats = _nested(run.get("dataset_stats"))
    counts = _nested(stats.get("counts"))
    split_counts = _nested(stats.get("splits"))
    if counts:
        total = sum(int(value) for value in counts.values() if isinstance(value, (int, float)) and value >= 0)
        composer.table("Shared accepted class distribution", ["Class", "Images", "Share"],
                       [(label, _integer(value), f"{float(value) / total:.2%}" if total else "Not available") for label, value in counts.items()],
                       [75 * mm, 39 * mm, 44 * mm])
    else:
        composer.note("Accepted class counts are not available in the persisted evaluation record.")
    composer.table("Shared split sizes", ["Split", "Images"],
                   [(key, _integer(value)) for key, value in split_counts.items()], [90 * mm, 68 * mm])
    manifest = _nested(data.get("manifest_summary"))
    if manifest:
        composer.table("Accepted license summary", ["License", "Assets"],
                       [(key, _integer(value)) for key, value in _nested(manifest.get("license_counts")).items()],
                       [100 * mm, 58 * mm], compact=True)
    else:
        composer.note("Per-asset licensing summary is not available because the retained manifest is missing or was not persisted.")

    composer.section("Compared architectures and status")
    statuses = list(data.get("model_statuses") or [])
    status_rows = [(item.get("architecture"), item.get("status")) for item in statuses]
    if not status_rows:
        status_rows = [(item.get("architecture"), "evaluated") for item in models]
    composer.table("Selected architecture outcomes", ["Architecture", "Actual persisted status"],
                   status_rows, [75 * mm, 83 * mm])
    composer.table("Evaluated models included in this report", ["Architecture", "Evaluation status", "Ranking eligibility"],
                   [(item.get("architecture"), "Evaluated", "Eligible" if item.get("architecture") in scores else exclusions.get(str(item.get("architecture")), "Excluded from score")) for item in models],
                   [52 * mm, 42 * mm, 64 * mm], compact=True)
    if not models:
        composer.note("No architecture has persisted evaluation metrics for this run. A valid model ranking is not available.")

    composer.section("Evaluation methodology and benchmark context")
    composer.table("Shared evaluation and benchmark conditions", ["Condition", "Persisted value"], [
        ("Held-out test size", _integer(run.get("test_size"))),
        ("Split fingerprint", run.get("split_fingerprint")),
        ("Preprocessing", _text(_nested(run.get("preprocessing")).get("input_size"))),
        ("Device", _text(_nested(run.get("hardware")).get("device"))),
        ("CPU count", _text(_nested(run.get("hardware")).get("cpu_count"))),
        ("Benchmark warmup count", "Per-model value shown in the metric table below"),
        ("Batch size and precision", "Not available - not persisted in benchmark_context"),
        ("Latency metric", "Persisted median model-only latency; end-to-end latency shown separately"),
    ], [65 * mm, 93 * mm])

    composer.section("Overall metrics and measured charts")
    metric_headers = ["Architecture", "Accuracy", "Macro P", "Macro R", "Macro F1", "Weighted P", "Weighted R", "Weighted F1"]
    metric_rows = [(item.get("architecture"), _percent(item.get("accuracy")), _percent(item.get("macro_precision")),
                    _percent(item.get("macro_recall")), _percent(item.get("macro_f1")),
                    _percent(item.get("weighted_precision")), _percent(item.get("weighted_recall")),
                    _percent(item.get("weighted_f1"))) for item in models]
    composer.table("Persisted overall classification metrics", metric_headers, metric_rows,
                   [34 * mm, 20 * mm, 20 * mm, 20 * mm, 20 * mm, 20 * mm, 20 * mm, 20 * mm], compact=True)
    composer.table("Computational metrics and composite recommendation score", ["Architecture", "Median model latency", "Training duration", "Artifact size", "Score / 100"],
                   [(item.get("architecture"), f"{_number(item.get('latency_ms_median'), 3)} ms" if item.get("latency_ms_median") is not None else "Not available",
                     _duration(item.get("duration_seconds")), _bytes(item.get("artifact_size_bytes")),
                     f"{scores[item['architecture']]:.8f}" if item.get("architecture") in scores else "Not eligible") for item in models],
                   [45 * mm, 34 * mm, 28 * mm, 34 * mm, 33 * mm], compact=True)
    composer.note("Accuracy, precision, recall, and F1 are classification metrics. Score is a separate composite recommendation measure computed with the approved formula and unrounded persisted inputs.")
    for field, title, percent, suffix in (
        ("accuracy", "Classification accuracy", True, ""),
        ("macro_f1", "Macro F1-score", True, ""),
        ("latency_ms_median", "Median model-only latency", False, " ms"),
        ("artifact_size_bytes", "Model artifact size", False, " bytes"),
        ("duration_seconds", "Training duration", False, " s"),
    ):
        chart_values = []
        for item in models:
            value = item.get(field)
            if _finite(value):
                number = float(value) * 100 if percent else float(value)
                label_value = _percent(value) if percent else f"{number:,.3f}{suffix}"
                if field == "artifact_size_bytes":
                    label_value = _bytes(value)
                chart_values.append((str(item.get("architecture")), number, label_value))
        if chart_values:
            composer.figure(title, _BarChart(chart_values, percent=percent))

    composer.section("Class-wise comparison")
    class_rows = list(data.get("class_metrics") or [])
    if class_rows:
        composer.table("Persisted per-class metrics by evaluated architecture", ["Architecture", "Class", "Support", "Precision", "Recall", "F1"],
                       [(item.get("architecture"), item.get("class_label"), _integer(item.get("support")),
                         _percent(item.get("precision")), _percent(item.get("recall")), _percent(item.get("f1"))) for item in class_rows],
                       [40 * mm, 42 * mm, 17 * mm, 23 * mm, 23 * mm, 23 * mm], compact=True)
    else:
        composer.note("Class-wise metrics were not persisted for this evaluation run.")

    composer.section("Training performance and computational efficiency")
    history = _history_by_architecture(run.get("training_history"))
    performance_rows = []
    for item in models:
        epochs = history.get(str(item.get("architecture")), [])
        last = epochs[-1] if epochs else {}
        performance_rows.append((item.get("architecture"), _integer(len(epochs)) if epochs else "Not available",
                                 _percent(last.get("train_accuracy")), _percent(last.get("val_accuracy")),
                                 _number(last.get("train_loss")), _number(last.get("val_loss")),
                                 _duration(item.get("duration_seconds"))))
    composer.table("Training history summary", ["Architecture", "Epochs", "Final train accuracy", "Final validation accuracy", "Final train loss", "Final validation loss", "Duration"],
                   performance_rows, [31 * mm, 17 * mm, 28 * mm, 30 * mm, 24 * mm, 28 * mm, 16 * mm], compact=True)
    efficiency_rows = [(item.get("architecture"), _integer(item.get("total_params")),
                        _integer(item.get("trainable_params")), _bytes(item.get("artifact_size_bytes")),
                        _number(item.get("latency_ms_median"), 3), _number(item.get("end_to_end_latency_ms"), 3))
                       for item in models]
    composer.table("Computational efficiency measurements", ["Architecture", "Total parameters", "Trainable parameters", "Artifact size", "Median model latency ms", "End-to-end latency ms"],
                   efficiency_rows, [34 * mm, 26 * mm, 27 * mm, 29 * mm, 29 * mm, 29 * mm], compact=True)
    if history:
        series = []
        for index, (architecture, epochs) in enumerate(sorted(history.items())):
            vals = [float(row["val_accuracy"]) for row in epochs if _finite(row.get("val_accuracy"))]
            if vals:
                series.append((architecture, vals, CHART_COLORS[index % len(CHART_COLORS)]))
        if series:
            composer.figure("Validation accuracy by epoch", _CurveChart(series, y_label="Validation accuracy"),
                            note="Each line uses only persisted validation accuracy values; missing epoch values are not filled.")

    composer.section("Approved recommendation score and ranking")
    composer.body("Score = 70 × macro F1-score + 20 × (fastest median model-only latency ÷ model median latency) + 10 × (smallest artifact size ÷ model artifact size). The formula uses original persisted values before display rounding.")
    if ranked:
        score_rows = []
        formula_rows = []
        for position, item in enumerate(ranked, start=1):
            expression = (f"70×{item['macro_f1']:.10g} + 20×({min(entry['latency'] for entry in ranked):.10g}/{item['latency']:.10g}) + "
                          f"10×({min(entry['size'] for entry in ranked)}/{item['size']})")
            score_rows.append((position, item["architecture"], f"{item['macro_f1']:.8f}",
                               f"{item['latency_ratio']:.8f}", f"{item['size_ratio']:.8f}",
                               f"{item['score']:.8f}"))
            formula_rows.append((item["architecture"], expression))
        composer.table("Ranking and score components", ["Rank", "Architecture", "Macro F1", "Fastest/latency", "Smallest/size", "Score / 100"],
                       score_rows, [12 * mm, 37 * mm, 25 * mm, 29 * mm, 29 * mm, 36 * mm], compact=True)
        composer.table("Score calculations using original unrounded values", ["Architecture", "Calculation"], formula_rows,
                       [45 * mm, 129 * mm], compact=True)
    else:
        composer.note("No valid composite ranking can be computed: at least macro F1, positive median latency, and positive model size are required for an evaluated model.")

    composer.section("Recommendations and alternatives")
    if ranked:
        winner = ranked[0]["architecture"]
        best_accuracy = max((item for item in models if _finite(item.get("accuracy"))), key=lambda item: float(item["accuracy"]), default=None)
        fastest_model = min((item for item in models if _finite(item.get("latency_ms_median")) and float(item["latency_ms_median"]) > 0), key=lambda item: float(item["latency_ms_median"]), default=None)
        smallest_model = min((item for item in models if _finite(item.get("artifact_size_bytes")) and int(item["artifact_size_bytes"]) > 0), key=lambda item: int(item["artifact_size_bytes"]), default=None)
        composer.table("Measured recommendation cards", ["Category", "Architecture", "Basis"], [
            ("Highest approved composite score", winner, f"Score {scores[winner]:.8f} under the 70/20/10 formula"),
            ("Highest classification accuracy", best_accuracy.get("architecture") if best_accuracy else "Not available", _percent(best_accuracy.get("accuracy")) if best_accuracy else "No persisted accuracy"),
            ("Fastest median model-only latency", fastest_model.get("architecture") if fastest_model else "Not available", f"{_number(fastest_model.get('latency_ms_median'), 3)} ms" if fastest_model else "No persisted latency"),
            ("Smallest recorded model", smallest_model.get("architecture") if smallest_model else "Not available", _bytes(smallest_model.get("artifact_size_bytes")) if smallest_model else "No persisted model size"),
        ], [52 * mm, 48 * mm, 58 * mm])
        stored = next((item for item in data.get("recommendations", []) if item.get("kind") == "best_model"), None)
        if stored:
            composer.body(f"Persisted platform recommendation: {stored.get('architecture') or 'Not available'} - {stored.get('reason') or 'No explanation was persisted.'}")
    else:
        composer.note("Architecture recommendations are not available because this run has no valid comparison score.")

    composer.section("Limitations and conclusion")
    incomplete_statuses = [item for item in statuses if item.get("status") != "evaluated"]
    if incomplete_statuses:
        composer.table("Failed or unevaluated architectures", ["Architecture", "Persisted status"],
                       [(item.get("architecture"), item.get("status")) for item in incomplete_statuses],
                       [70 * mm, 88 * mm], compact=True)
    if exclusions:
        composer.table("Evaluated models excluded from ranking", ["Architecture", "Reason"], list(exclusions.items()),
                       [70 * mm, 88 * mm], compact=True)
    composer.body("ROC-AUC and precision-recall metrics are not included because these values are not persisted by the current evaluation record. Training conditions are shown only where persisted; no benchmark values are inferred from the application code.")
    composer.body("The comparison is limited to the shared recorded evaluation run and its held-out test split. A recommended architecture is selected only from valid persisted metrics; missing metrics do not receive fabricated substitutes.")
    composer.body(f"Conclusion: the highest-scoring eligible architecture is {ranked[0]['architecture']} under the approved formula." if ranked else "Conclusion: no valid model ranking is available for this run.")

    composer.section("Technical appendix")
    composer.table("Run identifiers and class mappings", ["Architecture", "Index", "Class label", "Artifact checksum SHA-256"],
                   [(model.get("architecture"), index, label, model.get("artifact_checksum"))
                    for model in models for index, label in _mapping_rows(model)],
                   [35 * mm, 15 * mm, 55 * mm, 53 * mm], compact=True)
    composer.table("Retention metadata", ["Field", "Persisted value"], [
        ("Project ID", project.get("project_id")),
        ("Evaluation run ID", run.get("run_id")),
        ("Evaluation retention expiry", _datetime(run.get("retention_expires_at"))),
        ("Dataset source", stats.get("source")),
    ], [55 * mm, 103 * mm])
    return composer.render(output)
