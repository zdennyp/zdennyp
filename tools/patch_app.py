#!/usr/bin/env python3
"""Apply the v2 workbook update to app/evidence_dilu_app.html.

Every replacement asserts its target exists first - a silent miss is the
number one way this file gets quietly corrupted.

What it does:
  1. TEST_HIST      -> merged 9-test matrix (from data/test_hist_merged.json)
  2. TEST_DATES     -> 9 dates
  3. STATUSES       -> adds "FOR SALE" and "RETURN TO STORE"
  4. DATA_PATCH 12  -> merges the new test marks into live data, adds the new
                       parts, sets the two new statuses on the four parts
                       that carry them in the workbook
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "app" / "evidence_dilu_app.html"
HIST = ROOT / "data" / "test_hist_merged.json"

html = APP.read_text(encoding="utf-8")
edits = 0


def sub_once(old, new, label):
    """Replace exactly one occurrence of `old`, asserting it is there."""
    global html, edits
    count = html.count(old)
    assert count == 1, f"{label}: expected 1 occurrence, found {count}"
    html = html.replace(old, new, 1)
    edits += 1
    print(f"  ok  {label}")


def sub_re(pattern, new, label, flags=re.S):
    global html, edits
    matches = re.findall(pattern, html, flags)
    assert len(matches) == 1, f"{label}: expected 1 match, found {len(matches)}"
    html = re.sub(pattern, lambda m: new, html, count=1, flags=flags)
    edits += 1
    print(f"  ok  {label}")


# ---------------------------------------------------------------- 1. TEST_HIST
merged = json.loads(HIST.read_text(encoding="utf-8"))
literal = json.dumps(merged, ensure_ascii=False, separators=(",", ":"))
sub_re(r"const TEST_HIST = \{.*?\};", f"const TEST_HIST = {literal};", "TEST_HIST")

# --------------------------------------------------------------- 2. TEST_DATES
# CW22..CW30 keep the dates already in the app; CW29/CW32/CW34 come from the
# TESTS sheet of the v2 workbook.
sub_once(
    'const TEST_DATES = ["2026-05-26","2026-06-09","2026-06-30","2026-06-29","2026-07-07","2026-07-23"];',
    'const TEST_DATES = ["2026-05-26","2026-06-09","2026-06-30","2026-06-29","2026-07-07","2026-07-23","2026-07-13","2026-08-03","2026-08-17"];',
    "TEST_DATES",
)

# ----------------------------------------------------------------- 3. statuses
sub_once(
    'const STATUSES = ["READY","SPARE","ACTIVE-NOT READY","DEV TOPIC","TO-LOCATE","NOT ACTIVE / SCRAP"];',
    'const STATUSES = ["READY","SPARE","ACTIVE-NOT READY","DEV TOPIC","TO-LOCATE","RETURN TO STORE","FOR SALE","NOT ACTIVE / SCRAP"];',
    "STATUSES",
)
sub_once(
    'const STATUS_ORDER = {"READY":0,"SPARE":1,"ACTIVE-NOT READY":2,"DEV TOPIC":3,"TO-LOCATE":4,"NOT ACTIVE / SCRAP":5};',
    'const STATUS_ORDER = {"READY":0,"SPARE":1,"ACTIVE-NOT READY":2,"DEV TOPIC":3,"TO-LOCATE":4,"RETURN TO STORE":5,"FOR SALE":6,"NOT ACTIVE / SCRAP":7};',
    "STATUS_ORDER",
)
sub_once(
    '  "TO-LOCATE":{bg:"#eceff1",fg:"#546e7a",bd:"#cfd8dc"},\n'
    '  "NOT ACTIVE / SCRAP":{bg:"#fbe4e2",fg:"#c0392b",bd:"#f0c4bf"},',
    '  "TO-LOCATE":{bg:"#eceff1",fg:"#546e7a",bd:"#cfd8dc"},\n'
    '  "RETURN TO STORE":{bg:"#e6f7f8",fg:"#0f7b86",bd:"#c2e7ea"},\n'
    '  "FOR SALE":{bg:"#fdeee2",fg:"#b3541e",bd:"#f2d3bd"},\n'
    '  "NOT ACTIVE / SCRAP":{bg:"#fbe4e2",fg:"#c0392b",bd:"#f0c4bf"},',
    "STATUS_STYLE",
)
sub_once(
    '"TO-LOCATE":"#eef1f3","NOT ACTIVE / SCRAP":"#fbe9e6"',
    '"TO-LOCATE":"#eef1f3","RETURN TO STORE":"#eaf8f9","FOR SALE":"#fdf2ea","NOT ACTIVE / SCRAP":"#fbe9e6"',
    "statusTint",
)
sub_once(
    '"TO-LOCATE":"#78909c","NOT ACTIVE / SCRAP":"#d65a4e"',
    '"TO-LOCATE":"#78909c","RETURN TO STORE":"#1d99a6","FOR SALE":"#d1802f","NOT ACTIVE / SCRAP":"#d65a4e"',
    "statusBorder",
)
sub_once(
    '    "TO-LOCATE":"row-tolocate",\n    "NOT ACTIVE / SCRAP":"row-scrap",',
    '    "TO-LOCATE":"row-tolocate",\n    "RETURN TO STORE":"row-return",\n'
    '    "FOR SALE":"row-forsale",\n    "NOT ACTIVE / SCRAP":"row-scrap",',
    "rowTintClass",
)
sub_once(
    "tbody tr.row-scrap{background:#fdf3f2}",
    "tbody tr.row-return{background:#f2fbfc}\n"
    "tbody tr.row-forsale{background:#fdf7f2}\n"
    "tbody tr.row-scrap{background:#fdf3f2}",
    "row tint CSS",
)
sub_once(
    "tbody tr.row-scrap:hover{background:#fbe4e2}",
    "tbody tr.row-return:hover{background:#e6f7f8}\n"
    "tbody tr.row-forsale:hover{background:#fdeee2}\n"
    "tbody tr.row-scrap:hover{background:#fbe4e2}",
    "row tint hover CSS",
)

# --------------------------------------------------------------- 4. DATA_PATCH
sub_once(
    "const DATA_PATCH = 11; // bump when adding a new batch of one-time data corrections",
    "const DATA_PATCH = 12; // bump when adding a new batch of one-time data corrections",
    "DATA_PATCH bump",
)

# The patch block is inserted right after `const cur = ...` because earlier
# insertions have split this function - see HANDOFF section 2.
PATCH_12 = '''  if(cur < 12){
    // (a) 26CW29 Brake ducts / 26CW32 Rally Sim / 26CW34 FJC from the v2 workbook.
    //     migrateTestHist() only seeds parts that have no tests yet, so live
    //     data needs the new marks merged in explicitly. Existing marks win.
    (data.parts||[]).forEach(p=>{
      let rec=null;
      if(p.cat==="caliper") rec = TEST_HIST.cal[p.set];
      else if(p.cat==="mc") rec = TEST_HIST.mc[thNsn(p.sn)];
      else if(p.cat==="rack") rec = TEST_HIST.rack[thNsn(p.sn)];
      else if(p.cat==="pump") rec = TEST_HIST.pump[thNsn(p.sn)];
      if(!rec) return;
      if(!Array.isArray(p.tests)){ p.tests = JSON.parse(JSON.stringify(rec)); return; }
      const have = new Set(p.tests.map(t=>t.i));
      rec.forEach(t=>{ if(!have.has(t.i)) p.tests.push({i:t.i,m:t.m}); });
      p.tests.sort((a,b)=>a.i-b.i);
    });
    // (b) parts that are in the v2 workbook but were not in the app yet
    if(!data.parts.some(p=>p.cat==="mc" && thNsn(p.sn)==="SNL051")){
      data.parts.push({id:"p12mc051",cat:"mc",sub:"tandem",pn:"6VT 611 019 L",sn:"SNL 051",status:"READY",loc:"TT",km:0,comment:"",dia:"17.8/22.2",fluid:"Halo",hoses:""});
    }
    if(!data.parts.some(p=>p.cat==="rack" && thNsn(p.sn)==="#377")){
      data.parts.push({id:"p12rk377",cat:"rack",pn:"6VS 422 189 E",sn:"#377",status:"RETURN TO STORE",loc:"3RD CAGE",km:0,comment:"New, out of car 247/252 - may be returned to store",hoses:"",sensors:"No"});
    }
    if(!data.parts.some(p=>p.cat==="rack" && thNsn(p.sn)==="#098")){
      data.parts.push({id:"p12rk098",cat:"rack",pn:"6VS 422 189 D",sn:"#098",status:"TO-LOCATE",loc:"WS",km:0,comment:"From ST04 (L. Novak) - status and location to be checked",hoses:"",sensors:""});
    }
    // (c) statuses the v2 workbook carries but the app had no word for
    const S12 = {"#292":"FOR SALE","SNK0997":"FOR SALE","SNK0848":"RETURN TO STORE"};
    (data.parts||[]).forEach(p=>{
      const s = S12[thNsn(p.sn)];
      if(s && (p.cat==="rack"||p.cat==="pump")) p.status = s;
    });
  }
'''
sub_once("  const cur = data.patch||0;\n",
         "  const cur = data.patch||0;\n" + PATCH_12,
         "DATA_PATCH 12 block")

APP.write_text(html, encoding="utf-8")
print(f"\n{edits} edits applied to {APP.relative_to(ROOT)}")
