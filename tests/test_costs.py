"""costs.py against a fake Sheets API: read, duplicate refusal, append + readback."""

from __future__ import annotations

import importlib.util
import io
import json
import re
import tempfile
import unittest
import urllib.parse
from pathlib import Path
from typing import Any
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/construction-costs/scripts/costs.py"


def load() -> Any:
    spec = importlib.util.spec_from_file_location("costs_under_test", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def formatted(cell: str) -> str:
    """What Sheets shows after parsing an entered cell (USER_ENTERED)."""
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", cell):
        y, m, d = (int(x) for x in cell.split("-"))
        return f"{m}/{d}/{y}"
    if re.fullmatch(r"\$?[\d,]+(\.\d+)?", cell):
        return f"${float(cell.replace('$', '').replace(',', '')):,.2f}"
    return cell


class FakeSheet:
    """Sheet1!A:E with the Sheets v4 values/append response shapes."""

    def __init__(self, values, reformat=False):
        self.values = values
        self.reformat = reformat
        self.calls = []

    def urlopen(self, request, timeout):
        self.calls.append((request.get_method(), request.full_url))
        url = request.full_url
        if request.get_method() == "POST":
            row = json.loads(request.data)["values"][0]
            self.values.append([formatted(c) for c in row] if self.reformat else row)
            n = len(self.values)
            body = {"updates": {"updatedRange": f"Sheet1!A{n}:E{n}"}}
        elif "Sheet1%21A%3AE" in url:
            body = {"range": "Sheet1!A1:E9", "values": self.values}
        else:
            written = re.search(r"Sheet1!A(\d+):E\d+$", urllib.parse.unquote(url))
            assert written is not None, url
            body = {"values": [self.values[int(written.group(1)) - 1]]}
        return io.BytesIO(json.dumps(body).encode())


ROW = ["2026-11-02", "Framing deposit", "Acme Builders", "$12,500.00", "Wire"]


class CostsTests(unittest.TestCase):
    def setUp(self):
        self.costs = load()
        self.dir = tempfile.TemporaryDirectory()
        config = Path(self.dir.name) / "construction-costs.json"
        config.write_text('{"sheet_id": "sheet-1"}')
        self.costs.CONFIG = config

    def tearDown(self):
        self.dir.cleanup()

    def run_cli(self, argv, stdin: str = "", *, sheet: FakeSheet):
        out = io.StringIO()
        with (
            mock.patch.object(self.costs.urllib.request, "urlopen", sheet.urlopen),
            mock.patch("sys.stdin", io.StringIO(stdin)),
            mock.patch("sys.stdout", out),
        ):
            code = self.costs.main(argv)
        result: Any = json.loads(out.getvalue()) if out.getvalue() else None
        return code, result

    def test_rows_lists_the_sheet(self):
        sheet = FakeSheet([["Date", "Purpose", "Payee", "Amount", "Method"], ROW])
        code, out = self.run_cli(["rows"], sheet=sheet)
        self.assertEqual((code, out["rows"][1]), (0, ROW))

    def test_append_writes_and_reads_the_row_back(self):
        sheet = FakeSheet([["Date", "Purpose", "Payee", "Amount", "Method"]])
        code, out = self.run_cli(["append"], json.dumps({"row": ROW}), sheet=sheet)
        self.assertEqual(code, 0)
        self.assertEqual(out, {"appended": "Sheet1!A2:E2", "row": ROW})
        self.assertEqual([m for m, _ in sheet.calls], ["GET", "POST", "GET"])
        self.assertIn("valueInputOption=USER_ENTERED", sheet.calls[1][1])

    def test_an_identical_row_is_refused_without_writing(self):
        sheet = FakeSheet([["Date", "Purpose", "Payee", "Amount", "Method"], ROW])
        code, out = self.run_cli(["append"], json.dumps({"row": ROW}), sheet=sheet)
        self.assertEqual((code, out), (3, {"duplicate": 2}))
        self.assertEqual([m for m, _ in sheet.calls], ["GET"])

    def test_reformatted_cells_still_read_back_and_match_as_duplicates(self):
        sheet = FakeSheet(
            [["Date", "Purpose", "Recepient", "Amount", "Payment type"]], reformat=True
        )
        entered = ["2026-11-02", "Framing deposit", "Acme Builders", "12500", "wire"]
        code, out = self.run_cli(["append"], json.dumps({"row": entered}), sheet=sheet)
        self.assertEqual((code, out["appended"]), (0, "Sheet1!A2:E2"))
        self.assertEqual(
            sheet.values[1],
            ["11/2/2026", "Framing deposit", "Acme Builders", "$12,500.00", "wire"],
        )
        again = [
            "11/02/2026",
            "framing deposit",
            "Acme  Builders",
            "$12,500.00",
            "Wire",
        ]
        code, out = self.run_cli(["append"], json.dumps({"row": again}), sheet=sheet)
        self.assertEqual((code, out), (3, {"duplicate": 2}))

    def test_check_keeps_uncertain_formats_and_payee_aliases(self):
        alias = [*ROW[:2], "Acme Builders LLC", *ROW[3:]]
        unknown = ["Nov 2, 2026", *ROW[1:3], "USD 12,500.00", ROW[4]]
        sheet = FakeSheet(
            [alias, unknown, ["2026-10-31", *ROW[1:]], [*ROW[:3], "30", ROW[4]]]
        )
        entered = ["11/2/2026", *ROW[1:3], "12500", ROW[4]]
        code, out = self.run_cli(["check"], json.dumps({"row": entered}), sheet=sheet)
        self.assertEqual(
            (code, out),
            (
                0,
                {
                    "candidates": [
                        {"number": 1, "row": alias},
                        {"number": 2, "row": unknown},
                    ]
                },
            ),
        )
        self.assertEqual([method for method, _ in sheet.calls], ["GET"])

    def test_unrecognized_decimal_separator_keeps_the_candidate(self):
        sheet = FakeSheet([ROW])
        entered = [*ROW[:3], "12500,00", ROW[4]]
        code, out = self.run_cli(["check"], json.dumps({"row": entered}), sheet=sheet)
        self.assertEqual((code, out), (0, {"candidates": [{"number": 1, "row": ROW}]}))

    def test_currency_readback_lookup_and_duplicate_refusal(self):
        for entered, shown in (
            ("-1250", "-$1,250.00"),
            ("12500", "$ 12,500.00"),
            ("-50", "$-50.00"),
        ):
            with self.subTest(shown=shown):
                sheet = FakeSheet([], reformat=True)
                raw = json.dumps({"row": [*ROW[:3], entered, ROW[4]]})
                with mock.patch(
                    __name__ + ".formatted",
                    side_effect=[*ROW[:3], shown, ROW[4]],
                ):
                    code, out = self.run_cli(["append"], raw, sheet=sheet)
                self.assertEqual(code, 0)
                self.assertEqual(out["appended"], "Sheet1!A1:E1")
                self.assertEqual(
                    self.run_cli(["lookup"], raw, sheet=sheet), (0, {"match": 1})
                )
                self.assertEqual(
                    self.run_cli(["append"], raw, sheet=sheet), (3, {"duplicate": 1})
                )
                self.assertEqual(len(sheet.values), 1)

    def test_lookup_finds_formatted_row_without_writing(self):
        sheet = FakeSheet([["header"], ROW])
        entered = [*ROW[:3], "12500", ROW[4].lower()]
        code, out = self.run_cli(["lookup"], json.dumps({"row": entered}), sheet=sheet)
        self.assertEqual((code, out), (0, {"match": 2}))
        self.assertEqual([method for method, _ in sheet.calls], ["GET"])

    def test_nan_payee_verifies_and_cannot_be_appended_twice(self):
        sheet = FakeSheet([])
        row = [*ROW[:2], "Nan", *ROW[3:]]
        raw = json.dumps({"row": row})
        code, out = self.run_cli(["append"], raw, sheet=sheet)
        self.assertEqual((code, out["appended"]), (0, "Sheet1!A1:E1"))
        self.assertEqual(self.run_cli(["lookup"], raw, sheet=sheet), (0, {"match": 1}))
        self.assertEqual(
            self.run_cli(["append"], raw, sheet=sheet), (3, {"duplicate": 1})
        )
        self.assertEqual(len(sheet.values), 1)

    def test_reformatted_date_preserves_acknowledged_range(self):
        sheet = FakeSheet([], reformat=True)
        entered = ["Nov 2, 2026", *ROW[1:]]
        with mock.patch(
            __name__ + ".formatted",
            side_effect=lambda c: "11/2/2026" if c == entered[0] else c,
        ):
            code, out = self.run_cli(
                ["append"], json.dumps({"row": entered}), sheet=sheet
            )
        self.assertEqual((code, out), (4, {"unverified_range": "Sheet1!A1:E1"}))
        self.assertEqual(len(sheet.values), 1)

    def test_truncated_readback_keeps_acknowledged_range(self):
        sheet = FakeSheet([])
        send = sheet.urlopen

        def truncate(request, timeout):
            if len(sheet.calls) == 2:
                raise self.costs.http.client.IncompleteRead(b"private cell")
            return send(request, timeout)

        with (
            mock.patch.object(sheet, "urlopen", truncate),
            mock.patch("sys.stderr", new_callable=io.StringIO) as err,
        ):
            result = self.run_cli(["append"], json.dumps({"row": ROW}), sheet=sheet)
        self.assertEqual(result, (4, {"unverified_range": "Sheet1!A1:E1"}))
        self.assertIn("IncompleteRead", err.getvalue())
        self.assertNotIn("private cell", err.getvalue())

    def test_lookup_reports_absence_without_appending(self):
        sheet = FakeSheet([[*ROW[:4], "Cash"]])
        code, out = self.run_cli(["lookup"], json.dumps({"row": ROW}), sheet=sheet)
        self.assertEqual((code, out), (0, {"match": None}))
        self.assertEqual([method for method, _ in sheet.calls], ["GET"])

    def test_lookup_failure_is_not_absence(self):
        with mock.patch.object(self.costs, "rows", side_effect=OSError("offline")):
            code, out = self.run_cli(
                ["lookup"], json.dumps({"row": ROW}), sheet=FakeSheet([])
            )
        self.assertEqual((code, out), (1, None))

    def test_sheet_failure_reports_status_without_request_details(self):
        error = self.costs.urllib.error.HTTPError(
            "private-url", 403, "private-body", None, io.BytesIO()
        )
        with (
            mock.patch.object(self.costs, "rows", side_effect=error),
            mock.patch("sys.stderr", new_callable=io.StringIO) as err,
        ):
            result = self.run_cli(
                ["check"], json.dumps({"row": ROW}), sheet=FakeSheet([])
            )
        self.assertEqual(result, (1, None))
        self.assertIn("HTTP 403", err.getvalue())
        self.assertNotIn("private-", err.getvalue())

    def test_a_short_row_is_bad_input(self):
        sheet = FakeSheet([])
        code, out = self.run_cli(["append"], json.dumps({"row": ROW[:4]}), sheet=sheet)
        self.assertEqual((code, out, sheet.calls), (2, None, []))

    def test_a_missing_config_is_a_failure(self):
        self.costs.CONFIG = Path(self.dir.name) / "absent.json"
        code, out = self.run_cli(["rows"], sheet=FakeSheet([]))
        self.assertEqual((code, out), (1, None))


if __name__ == "__main__":
    unittest.main()
