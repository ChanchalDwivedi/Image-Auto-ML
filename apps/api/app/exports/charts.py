"""Dependency-light chart exports from canonical metrics."""

from pathlib import Path
from typing import Iterable


def _points(values: list[float], width: int, height: int, margin: int) -> str:
    if len(values) < 2:
        values = values + values
    low, high = min(values), max(values)
    span = high - low or 1.0
    return " ".join(f"{margin + i * (width - 2 * margin) / (len(values) - 1):.1f},{height - margin - (v-low) / span * (height-2*margin):.1f}" for i, v in enumerate(values))


def export_training_chart(output: str | Path, *, history: Iterable[dict[str, float]], metric: str) -> Path:
    rows = list(history)
    values = [float(row[metric]) for row in rows if row.get(metric) is not None]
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
    else:
        destination.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}"><title>{metric}</title><rect width="100%" height="100%" fill="white"/><polyline points="{points}" fill="none" stroke="#2563eb" stroke-width="3"/><text x="{margin}" y="30" font-family="sans-serif" font-size="20">{metric}</text></svg>', encoding="utf-8")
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
    content = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><title>{title}</title><rect width="100%" height="100%" fill="white"/>']
    for index, (name, value) in enumerate(rows):
        y = 55 + index * 45
        content.append(f'<text x="20" y="{y}" font-family="sans-serif" font-size="14">{name}</text><rect x="{bar}" y="{y-16}" width="{(width-bar-40)*value/max_value:.1f}" height="22" fill="#2563eb"/><text x="{width-100}" y="{y}" font-family="sans-serif" font-size="14">{value:.3f}</text>')
    content.append("</svg>")
    destination.write_text("".join(content), encoding="utf-8")
    return destination
