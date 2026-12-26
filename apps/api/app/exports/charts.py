"""Dependency-light chart exports from canonical metrics."""

from pathlib import Path
from typing import Iterable
from html import escape as html_escape
import math


def _points(values: list[float], width: int, height: int, margin: int) -> str:
    if len(values) < 2:
        values = values + values
    low, high = min(values), max(values)
    span = high - low or 1.0
    return " ".join(f"{margin + i * (width - 2 * margin) / (len(values) - 1):.1f},{height - margin - (v-low) / span * (height-2*margin):.1f}" for i, v in enumerate(values))


def _line_pdf(destination: Path, title: str, values: list[float]) -> None:
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.units import mm
    from reportlab.pdfgen.canvas import Canvas

    width, height = landscape(A4)
    canvas = Canvas(str(destination), pagesize=(width, height), pageCompression=1)
    canvas.setTitle(title[:140])
    canvas.setFont("Helvetica-Bold", 18)
    canvas.setFillColorRGB(.07, .09, .17)
    canvas.drawString(20 * mm, height - 22 * mm, title[:140])
    left, bottom, plot_width, plot_height = 25 * mm, 27 * mm, width - 45 * mm, height - 65 * mm
    canvas.setStrokeColorRGB(.84, .87, .92)
    canvas.setLineWidth(.6)
    for index in range(5):
        y = bottom + plot_height * index / 4
        canvas.line(left, y, left + plot_width, y)
    low, high = min(values), max(values)
    span = high - low or 1.0
    points = [(left + plot_width * index / max(1, len(values) - 1),
               bottom + plot_height * (value - low) / span) for index, value in enumerate(values)]
    path = canvas.beginPath()
    path.moveTo(*points[0])
    for point in points[1:]:
        path.lineTo(*point)
    canvas.setStrokeColorRGB(.31, .27, .90)
    canvas.setLineWidth(2.3)
    canvas.drawPath(path, stroke=1, fill=0)
    canvas.setFont("Helvetica", 8)
    canvas.setFillColorRGB(.28, .32, .39)
    canvas.drawString(left, 14 * mm, "Recorded epoch")
    canvas.drawRightString(left + plot_width, 14 * mm, f"{len(values)} persisted values")
    canvas.showPage()
    canvas.save()


def _comparison_pdf(destination: Path, title: str, rows: list[tuple[str, float]]) -> None:
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.units import mm
    from reportlab.pdfgen.canvas import Canvas

    width, height = landscape(A4)
    canvas = Canvas(str(destination), pagesize=(width, height), pageCompression=1)
    canvas.setTitle(title[:140])
    canvas.setFont("Helvetica-Bold", 18)
    canvas.setFillColorRGB(.07, .09, .17)
    canvas.drawString(20 * mm, height - 22 * mm, title[:140])
    left, top, bar_width = 20 * mm, height - 40 * mm, width - 75 * mm
    maximum = max((value for _, value in rows), default=0) or 1.0
    row_gap = min(22 * mm, (height - 55 * mm) / max(1, len(rows)))
    for index, (name, value) in enumerate(rows):
        y = top - index * row_gap
        canvas.setFillColorRGB(.07, .09, .17)
        canvas.setFont("Helvetica", 9)
        canvas.drawString(left, y, name[:48])
        start = left + 65 * mm
        scaled = max(0.0, min(1.0, value / maximum)) * bar_width
        canvas.setFillColorRGB(.31, .27, .90)
        canvas.roundRect(start, y - 2 * mm, scaled, 7 * mm, 2 * mm, stroke=0, fill=1)
        canvas.setFillColorRGB(.28, .32, .39)
        canvas.drawRightString(width - 20 * mm, y, f"{value:.6g}")
    canvas.showPage()
    canvas.save()


def export_training_chart(output: str | Path, *, history: Iterable[dict[str, float]], metric: str) -> Path:
    rows = list(history)
    values = [float(row[metric]) for row in rows if row.get(metric) is not None and math.isfinite(float(row[metric]))]
    if not values:
        raise ValueError("chart metric is unavailable")
    destination = Path(output).resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    width, height, margin = 800, 450, 50
    points = _points(values, width, height, margin)
    if destination.suffix.casefold() == ".png":
        from PIL import Image, ImageDraw
        image = Image.new("RGB", (width, height), "white")
        draw = ImageDraw.Draw(image)
        coords = [(float(x), float(y)) for x, y in (point.split(",") for point in points.split())]
        draw.line(coords, fill="#2563eb", width=3)
        draw.text((margin, 20), metric, fill="black")
        image.save(destination, format="PNG")
    elif destination.suffix.casefold() == ".pdf":
        _line_pdf(destination, metric.replace("_", " ").title(), values)
    else:
        safe_metric = html_escape(metric)
        destination.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}"><title>{safe_metric}</title><rect width="100%" height="100%" fill="white"/><polyline points="{points}" fill="none" stroke="#2563eb" stroke-width="3"/><text x="{margin}" y="30" font-family="sans-serif" font-size="20">{safe_metric}</text></svg>', encoding="utf-8")
    return destination


def export_comparison_chart(output: str | Path, *, models: Iterable[tuple[str, float]], title: str = "Model comparison") -> Path:
    rows = list(models)
    if not rows:
        raise ValueError("comparison chart requires measured models")
    destination = Path(output).resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    width, height, bar = 900, max(160, 80 + len(rows) * 55), 220
    max_value = max(value for _, value in rows) or 1.0
    if destination.suffix.casefold() == ".png":
        from PIL import Image, ImageDraw
        image = Image.new("RGB", (width, height), "white")
        draw = ImageDraw.Draw(image)
        max_value = max(value for _, value in rows) or 1.0
        for index, (name, value) in enumerate(rows):
            y = 55 + index * 45
            draw.text((20, y - 8), name, fill="black")
            draw.rectangle((bar, y - 16, bar + (width - bar - 40) * value / max_value, y + 6), fill="#2563eb")
            draw.text((width - 100, y - 8), f"{value:.3f}", fill="black")
        image.save(destination, format="PNG")
        return destination
    if destination.suffix.casefold() == ".pdf":
        _comparison_pdf(destination, title, rows)
        return destination
    content = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><title>{html_escape(title)}</title><rect width="100%" height="100%" fill="white"/>']
    for index, (name, value) in enumerate(rows):
        y = 55 + index * 45
        content.append(f'<text x="20" y="{y}" font-family="sans-serif" font-size="14">{html_escape(name)}</text><rect x="{bar}" y="{y-16}" width="{(width-bar-40)*value/max_value:.1f}" height="22" fill="#2563eb"/><text x="{width-100}" y="{y}" font-family="sans-serif" font-size="14">{value:.3f}</text>')
    content.append("</svg>")
    destination.write_text("".join(content), encoding="utf-8")
    return destination
