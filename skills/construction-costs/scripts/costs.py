#!/usr/bin/env python3
"""Read and append rows in the «Construction costs» Google Sheet.

The sheet ID comes from /workspace/group/construction-costs.json
({"sheet_id": "..."}; override the path with CONSTRUCTION_COSTS_CONFIG).
OneCLI's gateway adds the Google credential on the wire through HTTPS_PROXY,
so this script sends none.

Commands, one JSON object on stdout:
  rows              {"rows": [[date, purpose, payee, amount, method], ...]}
                    every row of Sheet1!A:E.
  check             Return {"match": <same payment row or null>} for a supplied row.
                    Otherwise include "candidates" with row numbers and payees sharing date and amount.
  lookup            Same stdin as append. Read once and return {"match": <row number or null>}.
  append            stdin {"row": [date, purpose, payee, amount, method]}.
                    Refuses a row equal to an existing one with
                    {"duplicate": <sheet row number>} and exit 3. Otherwise
                    appends it, reads the written range back and prints
                    {"appended": "<range>", "row": [...]}.
Sheets parses entered cells and returns them formatted (2026-11-02 reads back
as 11/2/2026, 12500 as $12,500.00), so rows compare as dates, amounts and
case-insensitive text, never as raw strings.
Exit 4 when Sheets confirms the append but readback fails. Inspect the returned range.
Exit 1 on a config or Google failure, 2 on bad input.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

CONFIG = Path(
    os.environ.get(
        "CONSTRUCTION_COSTS_CONFIG", "/workspace/group/construction-costs.json"
    )
)
API = "https://sheets.googleapis.com/v4/spreadsheets/"
RANGE = "Sheet1!A:E"
FIELDS = 5


DATE_FORMATS = ("%m/%d/%Y", "%Y-%m-%d", "%m/%d/%y")


def normal(cell: str) -> object:
    """A cell as Sheets means it: a date, an amount, or folded text."""
    text = " ".join(cell.split())
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            pass
    try:
        amount = Decimal(text.replace("$", "").replace(",", ""))
    except InvalidOperation:
        return text.casefold()
    return amount if amount.is_finite() else text.casefold()


def same(left: list[str], right: list[str]) -> bool:
    return [normal(c) for c in left] == [normal(c) for c in right]


class ReadbackError(ValueError):
    """Sheets acknowledged the write but confirmation failed."""


class BadInput(ValueError):
    """Exit 2."""


def sheet_id() -> str:
    value = json.loads(CONFIG.read_text(encoding="utf-8")).get("sheet_id")
    if not isinstance(value, str) or not value:
        raise ValueError(f"{CONFIG} has no sheet_id")
    return value


def call(method: str, path: str, body: dict | None = None) -> dict:
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(
        API + path,
        data=data,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.load(response)


def rows(sid: str) -> list[list[str]]:
    path = f"{sid}/values/{urllib.parse.quote(RANGE)}"
    return call("GET", path).get("values", [])


def check(sid: str, row: list[str]) -> dict:
    """Keep possible payee aliases visible without deciding identity from a name."""
    candidates = []
    for number, existing in enumerate(rows(sid), start=1):
        if len(existing) < 4 or not same([existing[0], existing[3]], [row[0], row[3]]):
            continue
        if normal(existing[2]) == normal(row[2]):
            return {"match": number}
        candidates.append({"number": number, "payee": existing[2]})
    return {"match": None, "candidates": candidates}


def lookup(sid: str, row: list[str]) -> int | None:
    for number, existing in enumerate(rows(sid), start=1):
        if same(existing, row):
            return number
    return None


def append(sid: str, row: list[str]) -> dict:
    number = lookup(sid, row)
    if number is not None:
        return {"duplicate": number}
    query = urllib.parse.urlencode(
        {"valueInputOption": "USER_ENTERED", "insertDataOption": "INSERT_ROWS"}
    )
    path = f"{sid}/values/{urllib.parse.quote(RANGE)}:append?{query}"
    written = call("POST", path, {"values": [row]})["updates"]["updatedRange"]
    try:
        readback = call("GET", f"{sid}/values/{urllib.parse.quote(written)}").get(
            "values", []
        )
    except (OSError, ValueError, urllib.error.URLError) as error:
        raise ReadbackError(written) from error
    if len(readback) != 1 or not same(readback[0], row):
        raise ReadbackError(written)
    return {"appended": written, "row": row}


def parse_row(raw: str) -> list[str]:
    try:
        row = json.loads(raw).get("row")
    except (ValueError, AttributeError):
        raise BadInput('stdin must be {"row": [5 strings]}') from None
    if (
        not isinstance(row, list)
        or len(row) != FIELDS
        or not all(isinstance(c, str) and c.strip() for c in row)
    ):
        raise BadInput(
            "row must be 5 non-empty strings: date, purpose, payee, amount, method"
        )
    return [cell.strip() for cell in row]


def main(argv: list[str]) -> int:
    if argv not in (["rows"], ["check"], ["lookup"], ["append"]):
        sys.stderr.write(
            'usage: costs.py rows | costs.py check|lookup|append < {"row": [...]}\n'
        )
        return 2
    try:
        if argv == ["rows"]:
            result = {"rows": rows(sheet_id())}
        else:
            row = parse_row(sys.stdin.read())
            sid = sheet_id()
            if argv == ["append"]:
                result = append(sid, row)
            elif argv == ["check"]:
                result = check(sid, row)
            else:
                result = {"match": lookup(sid, row)}
    except ReadbackError as error:
        print(json.dumps({"unverified_range": str(error)}))
        print(
            "Sheets accepted the row. Inspect the returned range before further action.",
            file=sys.stderr,
        )
        return 4
    except BadInput as error:
        sys.stderr.write(f"costs: {error}\n")
        return 2
    except (OSError, ValueError, KeyError, urllib.error.URLError) as error:
        sys.stderr.write(
            f"costs: {type(error).__name__}: {error}; check {CONFIG} and the OneCLI Sheets connection\n"
        )
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 3 if "duplicate" in result else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
