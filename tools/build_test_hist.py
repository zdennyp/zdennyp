#!/usr/bin/env python3
"""Merge data/tests_v2.json into the TEST_HIST literal currently in the app.

Union semantics: every mark already in the app is kept, every mark from the
workbook that the app does not have yet is added. Nothing is overwritten, so
re-running this is safe and never loses recorded history.

Writes data/test_hist_merged.json (the literal that goes into the app) and
prints a report of what changed.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "app" / "evidence_dilu_app.html"
NEW = ROOT / "data" / "tests_v2.json"
OUT = ROOT / "data" / "test_hist_merged.json"

# workbook serial -> serial as it is spelled in the app.
# SNL 5948 (workbook) and SNL 5984 (app) are the same clutch/handbrake cylinder:
# same PN 6VS 721 263 A, same 22.2 diameter, same READY / TT / "spare in TT".
# One of the two spellings has transposed digits - flagged for Petera to confirm.
SN_ALIAS = {"mc": {"SNL5948": "SNL5984"}}


def load_app_test_hist():
    html = APP.read_text(encoding="utf-8")
    return json.loads(re.search(r"const TEST_HIST = (\{.*?\});", html, re.S).group(1))


def merge(old_list, new_list):
    """Union of two [{i,m}] lists, keeping the existing mark on collisions."""
    by_index = {t["i"]: t["m"] for t in new_list}
    by_index.update({t["i"]: t["m"] for t in old_list})   # app wins
    return [{"i": i, "m": by_index[i]} for i in sorted(by_index)]


def main():
    old, new = load_app_test_hist(), json.loads(NEW.read_text(encoding="utf-8"))
    merged = {"short": new["short"], "full": new["full"]}
    added = kept = 0

    for group in ("cal", "mc", "rack", "pump"):
        alias = SN_ALIAS.get(group, {})
        incoming = {}
        for key, marks in new[group].items():
            incoming.setdefault(alias.get(key, key), []).extend(marks)
        out = {}
        for key in sorted(set(old[group]) | set(incoming)):
            before = old[group].get(key, [])
            out[key] = merge(before, incoming.get(key, []))
            added += len(out[key]) - len(before)
            kept += len(before)
        merged[group] = out

    OUT.write_text(json.dumps(merged, ensure_ascii=False, separators=(",", ":")),
                   encoding="utf-8")
    print(f"tests: {len(old['short'])} -> {len(merged['short'])}  {merged['short']}")
    print(f"marks kept from app: {kept},  added from workbook: {added}")

    app_only = []
    for group in ("cal", "mc", "rack", "pump"):
        alias = SN_ALIAS.get(group, {})
        incoming = {alias.get(k, k): v for k, v in new[group].items()}
        for key, marks in old[group].items():
            have = {t["i"] for t in incoming.get(key, [])}
            for t in marks:
                if t["i"] not in have:
                    app_only.append(f"{group} {key} [{t['i']}] {merged['short'][t['i']]}: {t['m']!r}")
    if app_only:
        print("\nin the app but not in the workbook (kept, worth a check):")
        for line in app_only:
            print("  ", line)
    print(f"\nwritten {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
