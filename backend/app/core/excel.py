"""Excel export (A10, D24): openpyxl write-only, money as numbers, WIB times.

- Money cells are numbers formatted `"Rp" #,##0`, so the client can sum them.
- Text that starts with = + - @ tab or CR gets a leading `'` (formula
  injection, D30): a customer named `=HYPERLINK(…)` stays text.
- Datetimes are converted to WIB and written without a timezone (Excel has none).
- At most MAX_ROWS rows; callers check the count first and refuse with 422.
"""

import datetime as dt
import io
import uuid
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from fastapi import Response
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet._write_only import WriteOnlyWorksheet

from app.core.errors import AppError

MAX_ROWS = 50_000
WIB = dt.timezone(dt.timedelta(hours=7), "WIB")
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
_DANGEROUS = ("=", "+", "-", "@", "\t", "\r")

Kind = Literal["text", "money", "int", "datetime", "date", "bool"]
_FORMATS: dict[Kind, str] = {
    "money": '"Rp" #,##0',
    "int": "#,##0",
    "datetime": "yyyy-mm-dd hh:mm",
    "date": "yyyy-mm-dd",
}


@dataclass(frozen=True)
class Col:
    header: str
    get: Callable[[Any], Any]
    kind: Kind = "text"
    width: int = 16


def safe_text(value: str) -> str:
    return f"'{value}" if value.startswith(_DANGEROUS) else value


def _value(value: Any, kind: Kind) -> Any:
    if value is None:
        return None
    if kind in ("money", "int"):
        return int(value)
    if kind == "bool":
        return "Ya" if value else "Tidak"
    if kind == "datetime" and isinstance(value, dt.datetime):
        aware = value if value.tzinfo else value.replace(tzinfo=dt.UTC)
        return aware.astimezone(WIB).replace(tzinfo=None)
    if kind == "date":
        return value
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, (list, tuple)):
        return safe_text(", ".join(str(v) for v in value))  # pyright: ignore[reportUnknownArgumentType, reportUnknownVariableType]
    return safe_text(str(value))


def build_xlsx(sheet: str, cols: Sequence[Col], rows: Iterable[Any]) -> bytes:
    wb = Workbook(write_only=True)
    ws: WriteOnlyWorksheet = wb.create_sheet(title=sheet[:31])  # pyright: ignore[reportAssignmentType]
    for i, c in enumerate(cols, start=1):
        ws.column_dimensions[get_column_letter(i)].width = c.width  # pyright: ignore[reportAttributeAccessIssue]  (set dynamically by openpyxl)
    ws.freeze_panes = "A2"
    bold, fill = Font(bold=True), PatternFill("solid", fgColor="E8EEF4")
    header = []
    for c in cols:
        cell = WriteOnlyCell(ws, value=c.header)
        cell.font, cell.fill = bold, fill
        header.append(cell)
    ws.append(header)
    for n, row in enumerate(rows, start=1):
        if n > MAX_ROWS:
            raise AppError("EXPORT_TOO_LARGE", "Data terlalu banyak untuk diekspor.", 422)
        out = []
        for c in cols:
            cell = WriteOnlyCell(ws, value=_value(c.get(row), c.kind))
            if c.kind in _FORMATS:
                cell.number_format = _FORMATS[c.kind]
            out.append(cell)
        ws.append(out)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def check_size(total: int) -> None:
    if total > MAX_ROWS:
        raise AppError(
            "EXPORT_TOO_LARGE",
            f"Maksimal {MAX_ROWS:,} baris. Persempit filternya dulu.".replace(",", "."),
            422,
            {"rows": total, "max": MAX_ROWS},
        )


def xlsx_response(section: str, content: bytes, now: dt.datetime | None = None) -> Response:
    stamp = (now or dt.datetime.now(dt.UTC)).astimezone(WIB).strftime("%Y%m%d-%H%M")
    name = f"{section}-{stamp}-WIB.xlsx"
    return Response(
        content=content,
        media_type=XLSX,
        headers={
            "Content-Disposition": f'attachment; filename="{name}"',
            "Cache-Control": "no-store",
        },
    )
