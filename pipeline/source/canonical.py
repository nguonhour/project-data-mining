"""Canonical conversion helpers shared by workbook conversion and profiling."""

from __future__ import annotations

import hashlib
import json
import math
from datetime import date, datetime, time
from decimal import Decimal, InvalidOperation
from typing import Any

import pyarrow as pa

CANONICAL_FIELDS = (
    "invoice_no",
    "stock_code",
    "description",
    "quantity",
    "invoice_date",
    "unit_price",
    "customer_id",
    "country",
)

PARQUET_SCHEMA = pa.schema(
    [
        pa.field("row_id", pa.string(), nullable=False),
        pa.field("snapshot_id", pa.string(), nullable=False),
        pa.field("source_sheet", pa.string(), nullable=False),
        pa.field("source_row_number", pa.int64(), nullable=False),
        pa.field("invoice_no", pa.string()),
        pa.field("stock_code", pa.string()),
        pa.field("description", pa.string()),
        pa.field("quantity", pa.int64()),
        pa.field("invoice_date", pa.timestamp("ms")),
        pa.field("unit_price", pa.decimal128(18, 4)),
        pa.field("customer_id", pa.string()),
        pa.field("country", pa.string()),
        pa.field("source_values_json", pa.string(), nullable=False),
    ]
)


def sha256_file(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def make_row_id(snapshot_id: str, source_sheet: str, source_row_number: int) -> str:
    encoded = json.dumps(
        [snapshot_id, source_sheet, source_row_number],
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def is_missing(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def source_json_value(value: Any) -> Any:
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def canonical_text(value: Any) -> str | None:
    if is_missing(value):
        return None
    if isinstance(value, float) and math.isfinite(value) and value.is_integer():
        return str(int(value))
    if isinstance(value, Decimal) and value == value.to_integral_value():
        return str(value.quantize(Decimal("1")))
    return str(value).strip() if isinstance(value, str) else str(value)


def parse_quantity(value: Any) -> int | None:
    if is_missing(value) or isinstance(value, bool):
        return None
    try:
        number = Decimal(str(value).strip())
        if not number.is_finite() or number != number.to_integral_value():
            return None
        return int(number)
    except (InvalidOperation, ValueError, TypeError):
        return None


def parse_unit_price(value: Any) -> Decimal | None:
    if is_missing(value) or isinstance(value, bool):
        return None
    try:
        number = Decimal(str(value).strip())
        if not number.is_finite():
            return None
        quantized = number.quantize(Decimal("0.0001"))
        if quantized != number or len(quantized.as_tuple().digits) > 18:
            return None
        return quantized
    except (InvalidOperation, ValueError, TypeError):
        return None


def parse_invoice_date(value: Any) -> datetime | None:
    if is_missing(value):
        return None
    if isinstance(value, datetime):
        return value.replace(tzinfo=None)
    if isinstance(value, date):
        return datetime.combine(value, time.min)
    if not isinstance(value, str):
        return None
    text = value.strip()
    try:
        return datetime.fromisoformat(text).replace(tzinfo=None)
    except ValueError:
        pass
    try:
        from dateutil.parser import parse

        return parse(text, dayfirst=True, fuzzy=False).replace(tzinfo=None)
    except (ValueError, OverflowError):
        return None


def duplicate_signature(raw_values: dict[str, Any]) -> str:
    """Stable exact source-field signature, excluding worksheet position and lineage."""
    source_order = (
        "Invoice",
        "StockCode",
        "Description",
        "Quantity",
        "InvoiceDate",
        "Price",
        "Customer ID",
        "Country",
    )
    signature = [raw_values.get(header) for header in source_order]
    return json.dumps(signature, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
