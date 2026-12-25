from __future__ import annotations

from decimal import Decimal
import re

_UNIT = {
    "万": Decimal("10000"),
    "亿": Decimal("100000000"),
    "兆": Decimal("1000000000000"),
}


def parse_amount(value: str) -> int:
    normalized = value.replace(",", "").replace("，", "").strip()
    match = re.fullmatch(r"([+-]?[0-9]+(?:\.[0-9]+)?)(万|亿|兆)?", normalized)
    if not match:
        raise ValueError(f"无法解析数值: {value}")
    number = Decimal(match.group(1))
    unit = _UNIT.get(match.group(2), Decimal(1))
    return int(number * unit)


def parse_percent(value: str) -> Decimal:
    normalized = value.replace("%", "").replace("％", "").strip()
    return Decimal(normalized)
