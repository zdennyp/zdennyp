#!/usr/bin/env python3
"""Extract the test participation matrix from BRAKES_STEERING_EVIDENCE_zp_v2.xlsm.

Output: data/tests_v2.json in the same shape the HTML app uses for TEST_HIST
(short[], full[], dates[], cal{}, mc{}, rack{}, pump{}).

Calipers are matched by row block (the SET column only carries a value on the
first row of a 4-corner block, and marks are written on that first row).
Blocks are mapped onto the app's set names via CAL_SET_MAP, keyed by
(label in the workbook, serial number of the first row) because some serials
("#1".."#4") appear in more than one block.

MC / racks / pumps are matched by normalised serial (whitespace stripped,
uppercased) exactly like thNsn() in the app.
"""
import json
import re
import sys
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "source" / "BRAKES_STEERING_EVIDENCE_zp_v2.xlsm"
OUT = ROOT / "data" / "tests_v2.json"

# canonical test list: the 6 already in the app, then the 3 new ones
TESTS = [
    ("CW22 Barum",     "26CW22 Tarmac Barum",                  "2026-05-26"),
    ("CW24 Finland",   "26CW24 Gravel Finland",                "2026-06-09"),
    ("CW27 Twisty FR", "26CW27 Tarmac Twisty France",          "2026-06-30"),
    ("CW27 CCAS",      "26CW27 CCAS Tarmac",                   "2026-06-29"),
    ("CW28 Brno",      "26CW28 Doc. Jaroš Brno Tarmac",        "2026-07-07"),
    ("CW30 Nardo",     "26CW30 Test Nardo Gravel",             "2026-07-23"),
    ("CW29 Brake ducts", "26CW29 Doc. Jaroš Brake Ducts Tarmac", "2026-07-13"),
    ("CW32 Rally Sim", "26CW32 Rally Sim Gravel Lausitz",      "2026-08-03"),
    ("CW34 FJC",       "26CW34 FJC Gravel Test",               "2026-08-17"),
]
# workbook header text (first line, normalised) -> canonical index
HEADER_TO_INDEX = {
    "26CW22 TARMAC BARUM": 0,
    "26CW24 GRAVEL FINLAND": 1,
    "26CW27 TARMAC TWISTY FRANCE": 2,
    "26CW27 CCAS TARMAC": 3,
    "26CW28 DOC. JAROŠ BRNO TARMAC": 4,
    "26CW30 TEST NARDO GRAVEL": 5,
    # the 26CW29 column is titled differently on CALIPERS vs MASTER_CYLINDERS
    "26CW29 DOC. JAROŠ BRAKE DUCTS TARMAC": 6,
    "26CW29 DOC. JAROŠ DUCT TEST": 6,
    "26CW32 RALLY SIM GRAVEL LAUSITZ": 7,
    "26CW34 FJC GRAVEL TEST": 8,
}

# (workbook SET label, serial on the block's first row) -> app set name
CAL_SET_MAP = {
    ("SET 2", "SNL 2495"): "SET 2",
    ("SET 3", "SN L289"): "SET 3",
    ("SET 4", "SNL 3575"): "SET 4",
    ("SET 5", "SNL 1841"): "SET 5",
    ("SET 8", "SNL 1850"): "SET 8",
    ("SET 9", "SNL 3172"): "SET 9",
    ("SET 10", "SNL 296"): "SET 10",
    ("SET GEN 2 MACHINED", "#1"): "SET GEN 2",
    ("SET GEN 2 FORGED", "#5"): "SET GEN 2 #5-8",
    ("SET GEN 2 FORGED", "#9"): "SET GEN 2 #9-12",
    ("NF Rec", "#1"): "NF Rec",
    ("NF Rec", "#5"): "NF Rec X",
    ("SET XX", "1703"): "SET XX (drilled)",
    ("SET PA", "??"): "SET PA",
    ("SPARE", "SNL 899"): "SPARE 899",
    ("SET SS1/2", "SNL 1921"): "SET SS1/2 (Rally)",
    ("Car 247", "SNL 4858"): "SET 247 (cage)",
    ("Car 252", "SNL 4944"): "SET 252 (cage)",
    ("SPARE", "SNL 1427"): "SPARE (old)",
    ("BFR SET", "SN L630"): "BFR SET",
    ("xx", "SN 49A"): "xx (old)",
    ("SET 1", "SNL 2489"): "SET 1 (old)",
    ("SET 6", "SN L1703"): "SET 6 (old)",
    ("SET 2", "SN L1828"): "SET 2 (old)",
    ("SET 1", "SN L1326"): "damaged (old)",
    ("SET 9", "SNL 3158"): "damaged (old)",
}

# sheet -> (header row, serial column index, first data row)
SHEETS = {
    "CALIPERS": (4, 3, 5),
    "MASTER_CYLINDERS": (5, 1, 6),
    "STEERING_RACKS": (4, 1, 5),
    "STEERING_PUMPS": (7, 1, 8),
}


def n(v):
    return "" if v is None else str(v).strip()


def flat(v):
    """Collapse a multi-line cell into one line."""
    return re.sub(r"\s+", " ", n(v)).strip()


def nsn(v):
    """Same normalisation as thNsn() in the app."""
    return re.sub(r"\s+", "", n(v)).upper()


def test_columns(ws, header_row):
    """Map column index -> canonical test index, using the header text."""
    hdr = next(ws.iter_rows(min_row=header_row, max_row=header_row, values_only=True))
    cols, unknown = {}, []
    for i, cell in enumerate(hdr):
        label = flat(cell)
        if not label.upper().startswith("26CW"):
            continue
        idx = HEADER_TO_INDEX.get(label.upper())
        if idx is None:
            unknown.append(label)
        else:
            cols[i] = idx
    return cols, unknown


def marks(row, cols):
    """Read the test cells of one row -> [{i, m}] sorted by test index."""
    out = []
    for col, idx in cols.items():
        if len(row) > col and flat(row[col]):
            out.append({"i": idx, "m": flat(row[col])})
    return sorted(out, key=lambda t: t["i"])


def extract_calipers(ws, warn):
    header_row, sn_col, first = SHEETS["CALIPERS"]
    cols, unknown = test_columns(ws, header_row)
    warn.extend(f"CALIPERS: unrecognised test column {u!r}" for u in unknown)

    result, block_label, block_first_sn, unmapped = {}, "", None, []
    for row in ws.iter_rows(min_row=first, values_only=True):
        label = flat(row[0])
        if label:                       # a new 4-corner block starts here
            block_label = label
            block_first_sn = n(row[sn_col])
        if not n(row[sn_col]) and not label:
            continue
        m = marks(row, cols)
        if not m:
            continue
        key = (block_label, block_first_sn)
        app_set = CAL_SET_MAP.get(key)
        if not app_set:
            unmapped.append(key)
            continue
        result.setdefault(app_set, [])
        seen = {t["i"] for t in result[app_set]}
        result[app_set].extend(t for t in m if t["i"] not in seen)
        result[app_set].sort(key=lambda t: t["i"])
    for key in unmapped:
        warn.append(f"CALIPERS: block {key} has test marks but no app set name")
    return result


def extract_by_sn(ws, sheet, warn):
    header_row, sn_col, first = SHEETS[sheet]
    cols, unknown = test_columns(ws, header_row)
    warn.extend(f"{sheet}: unrecognised test column {u!r}" for u in unknown)

    result = {}
    for row in ws.iter_rows(min_row=first, values_only=True):
        sn = nsn(row[sn_col])
        if not sn or sn in ("---", "--", "??", "-", "SN"):
            continue
        m = marks(row, cols)
        if not m:
            continue
        if sn in result:
            warn.append(f"{sheet}: serial {sn} appears more than once with test marks")
            seen = {t["i"] for t in result[sn]}
            result[sn].extend(t for t in m if t["i"] not in seen)
            result[sn].sort(key=lambda t: t["i"])
        else:
            result[sn] = m
    return result


def main():
    if not SRC.exists():
        sys.exit(f"source workbook not found: {SRC}")
    wb = openpyxl.load_workbook(SRC, data_only=True)
    warn = []

    out = {
        "short": [t[0] for t in TESTS],
        "full": [t[1] for t in TESTS],
        "dates": [t[2] for t in TESTS],
        "cal": extract_calipers(wb["CALIPERS"], warn),
        "mc": extract_by_sn(wb["MASTER_CYLINDERS"], "MASTER_CYLINDERS", warn),
        "rack": extract_by_sn(wb["STEERING_RACKS"], "STEERING_RACKS", warn),
        "pump": extract_by_sn(wb["STEERING_PUMPS"], "STEERING_PUMPS", warn),
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    for group in ("cal", "mc", "rack", "pump"):
        entries = sum(len(v) for v in out[group].values())
        print(f"{group:5} {len(out[group]):3} parts / sets, {entries:3} test marks")
    print(f"written {OUT.relative_to(ROOT)}")
    for w in warn:
        print("WARN:", w)


if __name__ == "__main__":
    main()
