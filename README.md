# Brake & Steering Evidence — Škoda Motorsport

Evidence of brake and steering parts for the Fabia RS Rally2: which part is on
which car, how many km it has, and which test it ran.

```
app/evidence_dilu_app.html   the app - one self-contained file, open it in a browser
data/source/                 the Excel sources it was built from
data/tests_v2.json           test matrix extracted from the workbook
data/test_hist_merged.json   that matrix merged with what the app already knew
tools/extract_tests.py       workbook  -> data/tests_v2.json
tools/build_test_hist.py     merge     -> data/test_hist_merged.json
tools/patch_app.py           applies a data update to the app HTML
tools/diag.js                test harness for the app
docs/                        handoff notes and the database options
```

## Working on the app

The app is a single HTML file: all logic lives in one `<script>` block, the only
external dependency is Google Fonts (and it degrades gracefully without it).
Data lives in the browser (`localStorage`), with optional save to a shared file.

Edit the HTML through a Python script that asserts each target string exists
first — a silent miss is the number one way this file gets quietly corrupted.
After every change:

```bash
python3 tools/extract_tests.py     # only when the workbook changed
python3 tools/build_test_hist.py
python3 tools/patch_app.py
node tools/diag.js                 # 106/106 passing
```

`tools/diag.js` stubs `document`/`window`, loads the script block, and asserts
against the real seed data. It rebuilds the pre-patch state by running the full
chain and rolling back, so it stays correct when the seed changes.

## Data updates

Corrections to live data go through the `DATA_PATCH` chain in the app, never
through `SEED_PARTS` — users already have data in their browser and the seed
does not reach them. Every patch must be idempotent, matched by name or serial,
and must not overwrite manual edits. Current version: `DATA_PATCH = 12`.
