"""Feature extractors for SheetSpec@2 spreadsheet JSON.

"""

from __future__ import annotations

import re
from typing import Any, Callable, Iterable


def _iter_cells(sheet_json: dict[str, Any]) -> Iterable[dict]:
    for sheet in sheet_json.get("sheets", []):
        yield from sheet.get("cells", [])


def _col_to_index(col_str: str) -> int:
    idx = 0
    for c in col_str:
        idx = idx * 26 + (ord(c) - ord("A") + 1)
    return idx


def _parse_a1(a1: str) -> tuple[int, int]:
    if "!" in a1:
        a1 = a1.split("!")[-1]
    a1 = a1.replace("$", "")
    m = re.match(r"^([A-Z]+)(\d+)$", a1)
    if not m:
        return 0, 0
    return int(m.group(2)), _col_to_index(m.group(1))


def _parse_grid(sheet_json: dict[str, Any]) -> dict[tuple[int, int], dict]:
    grid: dict[tuple[int, int], dict] = {}
    for sheet in sheet_json.get("sheets", []):
        for cell in sheet.get("cells", []):
            row, col = _parse_a1(cell.get("a1", ""))
            if row and col:
                grid[(row, col)] = cell
    return grid


# ---------- features ----------

def num_cells(sheet_json: dict[str, Any]) -> int:
    return sum(len(s.get("cells", [])) for s in sheet_json.get("sheets", []))


def num_sheets(sheet_json: dict[str, Any]) -> int:
    return len(sheet_json.get("sheets", []))


def pct_formula(sheet_json: dict[str, Any]) -> float:
    total = formulas = 0
    for cell in _iter_cells(sheet_json):
        total += 1
        formulas += "formula" in cell
    return formulas / total if total else 0.0


def pct_style(sheet_json: dict[str, Any]) -> float:
    total = styled = 0
    for cell in _iter_cells(sheet_json):
        total += 1
        styled += "style" in cell
    return styled / total if total else 0.0


def pct_fill(sheet_json: dict[str, Any]) -> float:
    total = filled = 0
    for cell in _iter_cells(sheet_json):
        total += 1
        filled += "fill" in cell.get("style", {})
    return filled / total if total else 0.0


def pct_bold(sheet_json: dict[str, Any]) -> float:
    total = bold = 0
    for cell in _iter_cells(sheet_json):
        total += 1
        bold += cell.get("style", {}).get("fontWeight") == "bold"
    return bold / total if total else 0.0


def formula_complexity(sheet_json: dict[str, Any]) -> int:
    """Count of distinct Excel functions used across all formulas."""
    functions: set[str] = set()
    for cell in _iter_cells(sheet_json):
        f = cell.get("formula", "")
        if f:
            functions.update(re.findall(r"\b([A-Z][A-Z0-9_]*)\s*\(", f))
    return len(functions)


def has_header(sheet_json: dict[str, Any]) -> int:
    """1 if any sheet has a row of >=2 text cells followed by a row with numbers/formulas."""
    grid = _parse_grid(sheet_json)
    if not grid:
        return 0
    rows = sorted({r for r, _ in grid})
    for i, row in enumerate(rows[:-1]):
        row_cells = [grid[k] for k in grid if k[0] == row]
        if len(row_cells) < 2 or not all(c.get("type") == "text" for c in row_cells):
            continue
        next_cells = [grid[k] for k in grid if k[0] == rows[i + 1]]
        if any(c.get("type") in ("number", "formula") or "formula" in c for c in next_cells):
            return 1
    return 0


def has_summary(sheet_json: dict[str, Any]) -> int:
    """1 if a row near the bottom contains an aggregation formula (SUM, AVERAGE, ...) or a multi-row range."""
    grid = _parse_grid(sheet_json)
    rows = sorted({r for r, _ in grid})
    if len(rows) < 5:
        return 0
    for row in rows[-5:]:
        for cell in (grid[k] for k in grid if k[0] == row):
            f = cell.get("formula", "")
            if not f:
                continue
            if re.search(r"\b(SUM|AVERAGE|COUNT|MAX|MIN|TOTAL)\s*\(", f, re.I):
                return 1
            for _, r1, _, r2 in re.findall(r"([A-Z]+)(\d+):([A-Z]+)(\d+)", f):
                if int(r2) - int(r1) >= 4:
                    return 1
    return 0


FEATURES: dict[str, Callable[[dict], float]] = {
    "num_cells": num_cells,
    "num_sheets": num_sheets,
    "pct_formula": pct_formula,
    "pct_style": pct_style,
    "pct_fill": pct_fill,
    "pct_bold": pct_bold,
    "formula_complexity": formula_complexity,
    "has_header": has_header,
    "has_summary": has_summary,
}


def extract_features(sheet_json: Any) -> dict[str, float]:
    """Run every extractor in ``FEATURES`` against one sheet_json blob."""
    if not isinstance(sheet_json, dict):
        return {name: 0.0 for name in FEATURES}
    return {name: fn(sheet_json) for name, fn in FEATURES.items()}
