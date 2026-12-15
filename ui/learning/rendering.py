"""İçerik metinlerini Qt zengin metnine (HTML alt kümesi) çevirir.

Tüm içerik metni kaçışlanır (html.escape); paket içindeki bir metin HTML olarak yorumlanmaz.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from html import escape
from typing import Any

MUTED = "#8a8f98"


def paragraph(text: str) -> str:
    return f"<p>{escape(text)}</p>"


def heading(text: str) -> str:
    return f"<h3>{escape(text)}</h3>" if text else ""


def table(headers: Iterable[str], rows: Iterable[Iterable[str]]) -> str:
    head = "".join(f"<th align=left>{escape(h)}</th>" for h in headers)
    body = "".join(
        "<tr>" + "".join(f"<td>{escape(cell)}</td>" for cell in row) + "</tr>" for row in rows
    )
    return f"<table cellspacing=0 cellpadding=5 width=100%><tr>{head}</tr>{body}</table>"


def bullets(items: Iterable[str]) -> str:
    return "<ul>" + "".join(f"<li>{escape(item)}</li>" for item in items) + "</ul>"


def sections_to_html(sections: Iterable[Mapping[str, Any]]) -> str:
    parts: list[str] = []
    for section in sections:
        parts.append(heading(section.get("heading", "")))
        kind = section["type"]
        if kind == "text":
            parts.append(paragraph(section["body"]))
        elif kind == "tip":
            parts.append(f"<p><b>İpucu:</b> {escape(section['body'])}</p>")
        elif kind == "table":
            parts.append(table(section["headers"], section["rows"]))
        elif kind == "dialogue":
            for line in section["lines"]:
                parts.append(
                    f"<p><b>{escape(line['speaker'])}:</b> {escape(line['de'])}<br>"
                    f"<span style='color:{MUTED}'>{escape(line['tr'])}</span></p>"
                )
    return "".join(parts)
