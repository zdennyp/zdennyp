# HANDOFF — Brake & Steering Evidence app (Škoda Motorsport)

**Read this first, then ask the user to (re)upload `evidence_dilu_app.html`.** That single HTML file contains ALL logic + seed data, so re-uploading it gives a fresh chat everything. The Node working files (`app.js`, `diag.js`) do NOT carry across chats — re-extract / rebuild them (see "Workflow").

---

## 1. What this is
A **single-file, standalone, offline HTML web app** (vanilla JS, all logic in one `<script>`, only external dep = Google Fonts, degrades gracefully). It tracks brake & steering parts for the **Fabia RS Rally2** across test cars and storage, plus a Test-Prep planner and a change Log.

- **User:** Zdeněk Petera ("Petera"), race engineer. Communicates Czech/English mixed. **Reply in concise Czech bullets.** UI is English. He is direct, expects proactive bug-catching and a **diagnostics pass/fail count after every change**, and likes real Excel data seeded. He challenges wrong claims — be accurate.
- **Domain rule:** roll-out is the most important deadline; prep should start ≥2 weeks before roll-out; the test day itself doesn't count as prep time. (This matters more in his separate "Suspension" app; here it's background.)

## 2. Files & workflow
- **DELIVERABLE:** `/mnt/user-data/outputs/evidence_dilu_app.html` — the app. `present_files` it after every change.
- **WORKING COPY:** `/home/claude/app.js` — extract each turn with:
  ```python
  import re; html=open('/mnt/user-data/outputs/evidence_dilu_app.html').read()
  open('/home/claude/app.js','w').write(re.search(r'<script>(.*)</script>',html,re.S).group(1))
  ```
- **Edit workflow EVERY turn:** edit the HTML via Python string-replace (write a `.py` script file rather than inline heredoc — bash mangles `\s`, quotes, glyphs) → **always assert the target string exists** (silent misses are the #1 bug) → extract app.js → `node --check app.js` → run diagnostics → `present_files`.
- **Glyphs in source are literal escapes:** e.g. `\u2699` (gear), `\u21B6/\u21B7` (undo/redo arrows), `\u21A9` (restore), `\u00b7` (·). Match the literal `\u....` text, not the rendered glyph.

### Diagnostic harness (rebuild it — it won't transfer)
`diag.js` is a Node harness. It builds `app_test.js` from `app.js` + an appended `module.exports = {...}` (getters/setters for module state + exported functions), stubs `document`/`window`/`window.storage`, and runs ~430 `T(name, cond)` assertions in numbered sections. Pattern for the stub:
```js
const els={}; function fe(id){ if(!els[id]) els[id]={id,innerHTML:"",style:{},value:"",set onclick(f){},get onclick(){return null},addEventListener(){},querySelectorAll:()=>[],querySelector:()=>null,appendChild(){},click(){},remove(){},classList:{toggle(){},add(){},remove(){}},files:[]}; return els[id]; }
global.document={getElementById:fe,addEventListener:(e,f)=>e==="DOMContentLoaded"&&f(),createElement:()=>fe("x"),body:{appendChild(){}},querySelectorAll:()=>[],querySelector:()=>null};
global.window={storage:{async get(){return null},async set(){}}};
const app=require("./app_test.js");
```
The exports object lives near the top of diag.js and exposes getters/setters like `data, tab, calCompact, sortKey, sortDir, statusF, prepShowPN, q` plus most functions. `triggerConfirm()` fires the in-app confirm callback (uiConfirm replaces native confirm). **Last known good: 432/432 passing.** When the old harness isn't available, at minimum do `node --check` and write a few targeted Node tests for each change; report the pass/fail count.

**Recurring pitfall:** a prior insertion split a previously-contiguous block, breaking later exact-match replaces. Notably `migrateLocFix` was injected between `const DATA_PATCH = N;` and `function applyDataPatches(){`, so multi-line replaces spanning those lines silently fail. When bumping DATA_PATCH, edit the `const DATA_PATCH` line directly and insert the `if(cur<N){...}` block right after `const cur = data.patch||0;`.

## 3. Data model (`data`, persisted)
`{parts[], events[], log[], locations[], preps[], limits{}, config{}, patch}`.
- Storage: `window.storage` (Claude env) + `localStorage` fallback + optional connected shared file (File System Access API). `exportJSON` includes everything.
- `freshData()` clones `SEED_PARTS` (~186 parts) + `DEFAULT_LOCATIONS` + `PLANNED_PREPS` (17) + `DEFAULT_CONFIG` + `DEFAULT_LIMITS`.
- **Load/import/reset/integrity chains all run, in order:** `ensureConfig → migrateSNs → migratePNs → migrateFields → mergeNotesToComment → migrateMcDia → migrateMcFluid → migrateMcHoses → migrateMcSubs → migrateLocFix → migrateTestHist → applyDataPatches → syncLocations → enforceSingleSlot → render`. All migrations are idempotent.

### Part fields
- **All:** `id, cat, pn, sn, status, loc, km, comment` (`notes` merged into comment), `tests` (see §7).
- **caliper:** `set, pos` (FL/FR/RL/RR/L/R/X), `fluid` (`["","Halo","Castrol"]`), `hoseSpec` (`["","Gravel","Tarmac","None"]` → also sets `spec` GRAVEL/TARMAC), `testRally` (`["","Test","Rally"]`), `seal` (from `config.seals`, Excel col K). Calipers are tracked/edited as **4-corner sets**.
- **mc:** `sub` (`tandem`="Pedalbox (brake)", `clutch`="Clutch (single bore)", `hb`="Handbrake"; "single" deleted), `dia` (from `config.diameters`), `fluid` (Halo/Castrol), `hoses` ("Yes"/"No" = Installed/Not installed).
- **rack:** `hoses, sensors`. **pump:** `plug` (throttle plug size).

### Statuses / locations / limits
- `STATUSES = ["READY","SPARE","ACTIVE-NOT READY","DEV TOPIC","TO-LOCATE","RETURN TO STORE","FOR SALE","NOT ACTIVE / SCRAP"]`. **TO-LOCATE is a STATUS** (slate grey), not a location. **RETURN TO STORE** (teal, = "vraceni na sklad") and **FOR SALE** (orange, = "na prodej") came from the v2 workbook vocabulary. Has STATUS_ORDER (0..7), STATUS_STYLE, statusTint/statusBorder/rowTintClass and `tbody tr.row-*` CSS entries — **add all five when adding a status**.
- Locations: cars **PT1/PT2/247/252**; storage **TT, WS, 3RD CAGE**. **ARCHIVE and TO-LOCATE locations were removed** (migrateLocFix: loc TO-LOCATE→status TO-LOCATE + loc WS; loc ARCHIVE→loc WS; both filtered out of data.locations). `REMOVED_LOC="WS"`.
- Limits: rack 3000, pump 2500, mc 6000, caliper 4000 (editable in Setup).
- **Single-slot:** each car ≤1 of: caliper SET, MC-tandem, MC-clutch, MC-hb, rack, pump. `enforceSingleSlot()` self-heals; installing a new one auto-swaps the previous.

## 4. UI / tabs
Overview, Calipers, Master Cylinders, Steering Racks, Servopumps, Test Prep (indigo), then orange **EXTRA** toggle group (hidden by default): Log, Locations, Setup (red). **Events tab removed** (Test Prep replaced it); the "+ Event" header button stays (adds km to parts on a car, undoable, logged).

Header: sticky `#topbar`. Buttons: **↶↷ undo/redo** (class `navbtn`, light-blue), Link file/Reload, Save/Save as…/Import…, Reset, +Part, +Event. Undo/redo stack cap 80 (`pushHistory` in `saveData`), Ctrl+Z/Y, ESC closes modals. `uiConfirm()` = in-app modal (not native confirm).

**Inventory toolbar** (sticky): Search; "All locations" dropdown (`locF`); **"All statuses" dropdown** (`statusF`); "Sort" dropdown (default `sortKey="status"`, tiebreak SN); Asc/Desc; "Hide positions" toggle (caliper only, `calCompact`); Settings. SHOW status chips (`statusHidden` Set, default hides scrap). "Reset filters" → q="", locF="", statusF="", sortKey="status", sortDir=1, statusHidden={scrap}. `filtered(cat,sub)` honors statusF + locF + statusHidden + q (q searches incl seal + test labels).

**Table columns:** PN · SN · Status · Location · **KM** · **Prepared** · Notes.
- **KM cell (`kmBar`) has NO progress bar** — plain `km / limit` text; orange ≥80 %, red ≥100 %.
- **Prepared column** shows `futureTestTags(p)` — only tests dated today-or-later (see §7). Empty for caliper per-corner rows (shown in set header instead).
- MC group-header `<th colspan="7">`.

## 5. Calipers
Compact mode (Hide positions) shows set header only, tinted by status. **Click a compact set OR the "edit set" button → `openSetEditModal(setName)`**: edits Status / Fluid / Hose spec / Test-Rally / **Seal** / Location / Comment applied to **all 4 corners** (`saveSetEdit`). Set header tags: name, fluid, hose-spec, testRally, **Seal X771/X751** (amber), "edit set" button, and a **PREPARED FOR** line (future tests). `moveSet`/`assignSet` move the whole set.

## 6. Test Prep tab
17 seeded preps (`PLANNED_PREPS`), **rendered chronologically by date** (TBD last). Each prep: `name, cw, spec, car, date, location, notes, partIds[], excludeIds[]`. Per assigned car (parsed from `pr.car` by `[+,/]`) an auto **ON CAR — <car>** section (parts at that loc, minus `excludeIds`); plus one **SPARES / EXTRA** section (manually-added `partIds`). All/Gravel/Tarmac filter.
- Top toggle **"Hide/Show part numbers"** (`prepShowPN`) — hides the PN chips.
- Chips show SN + PN tag + sub + location, with a **hover-revealed × (`.chipx`)**: SPARES × = `removeFromPrep`/`removeSetFromPrep`; ON-CAR × = `excludeFromPrep`/`excludeSetFromPrep` (adds to `excludeIds`, removes from this prep only).
- **"↺ Reset parts"** (`clearPrepParts`) clears both partIds and excludeIds (re-adds spares + un-excludes on-car). Shows when either list is non-empty.
- "+ Add parts" picker (`openPrepPicker`), search box, MC grouped by sub.

## 7. Test history / "Prepared for" (TEST_HIST)
Seeded from the Excel **TEST matrix** (sheets CALIPERS cols P–U, MASTER_CYLINDERS cols I–N, STEERING_RACKS I–N, STEERING_PUMPS K–P). `const TEST_HIST = {short[], full[], cal{}, mc{}, rack{}, pump{}}` (embedded JSON).
- **9 tests:** `short = ["CW22 Barum","CW24 Finland","CW27 Twisty FR","CW27 CCAS","CW28 Brno","CW30 Nardo","CW29 Brake ducts","CW32 Rally Sim","CW34 FJC"]`. The last three were appended (not inserted in date order) so existing `t.i` indices stay valid.
- `migrateTestHist()` fills `p.tests = [{i, m}]` (i = test index, m = Excel mark like "Y"/car/"SPARE PT1"/note). **Calipers matched by exact SET name** (with remap NF REC→"NF Rec", SET SS1/2→"SET SS1/2 (Rally)"); **mc/rack/pump matched by normalised SN** (`thNsn` = strip all whitespace + uppercase, so "SN L6612"="SNL 6612"). Idempotent (only fills when `p.tests` absent). 100 % matched at build time.
- `TEST_DATES = ["2026-05-26","2026-06-09","2026-06-30","2026-06-29","2026-07-07","2026-07-23","2026-07-13","2026-08-03","2026-08-17"]`. `isFutureTest(i)` = `TEST_DATES[i] >= today` (dynamic, real date). **`futureTestTags(p)`** renders only future tests as amber `.thist` chips ("CW27 CCAS · PT2"), title=full name. `testHistTags(p)` (all tests) is used in the edit modal detail. Search includes all test labels.
- Display: amber chips in the **Prepared** column (mc/rack/pump) and the caliper set-header PREPARED-FOR line. Past tests (CW22, CW24) are hidden everywhere except the edit modal.

## 8. Log + Restore
`logHTML` columns: When / Action / Part-Set / From→To / Detail / **Restore**. `logChange(type,sn,from,to,detail)` unshifts entries.
- **`restoreToTimestamp(ts)`** = full state switch: reverse-replays (`reverseEntry`) every log entry NEWER than the target onto current data (uses from→to, no stored snapshots). Works for move/install/add entries; edit/event/deleted can't be auto-reversed (counted as skipped, warned). Top row tagged "current"; all other rows show **↩ Restore**.
- "Clear log" button.

## 9. Setup tab
Editable: SN prefixes (`config.snPrefix`), PN presets, **MC diameter presets** (`config.diameters`, add/removeDia), **Caliper seal presets** (`config.seals` = ["X771","X751"], add/removeSeal). Buttons: Normalize SNs, Normalize PNs, Run full integrity check.

## 10. One-time DATA_PATCH chain — currently `DATA_PATCH = 12`
Guarded by `data.patch`; never re-runs/overrides once `patch ≥ N`. Runs in load/import/reset chains.
- `<1`: SNK 0993→scrap+WS; SNK 714→loc 247.
- `<2`: seed caliper **seals** from Excel col K (SET 5→X751; SET 2/3/4/8/9/10→X771; only empty `p.seal`).
- `<3`: add the **11 calendar test preps** (SW Test, Polygon, Test Lausitz, Serviceability, Test Cold Starts S27 Cesana, CG Test Gravel Wolfsburg, Gravel Test Scotland, SW Test (Oct), Tarmac Test Italy, Gravel Test (week blocker), Test Monte-Carlo) — only those not present by name (so live data is topped up without dupes/overrides).
- `<12`: update from `BRAKES_STEERING_EVIDENCE_zp_v2.xlsm` — merges the **26CW29 / 26CW32 / 26CW34** test marks into `p.tests` (existing marks win, so manual edits survive); adds **MC SNL 051**, **rack #377**, **rack #098**; sets **FOR SALE** on rack #292 + pump SNK 0997 and **RETURN TO STORE** on pump SNK 0848.
- `<5`–`<11`: earlier batches (new GEN 2 caliper sets, pump SNK 0848, km updates, revision dates, MC sub-type fixes, rack hoses, the 11 calendar preps).
- `<4`: **servopump km** from the Škoda Motorsport Parts export, matched by `thNsn(sn)`:
  `{SNK0955:1434, SNK0997:841, SNK0993:1642, SNK662:272, SNK699:145, SNK367:1514, SNK568:354, SNK362:429, SNK582:1326, SNK714:1176, SNK576:1627, SNK960:683, SNK647:712, SNK0873:2327}`. (SNK 576 was 2600 → overwritten to official 1627 — user to verify.)

## 10b. Open data questions (need Petera's answer)
- **`SNL 5948` vs `SNL 5984`** — same clutch/handbrake cylinder (PN 6VS 721 263 A, 22.2, READY, TT, "spare in TT") spelled two ways: `SNL 5948` in the v2 workbook, `SNL 5984` in the app. Test marks were folded onto the app's spelling; the correct serial is unconfirmed.
- **v2 puts `SNL 5948` under "Single bore master cylinder"**, the app calls it *Handbrake*. Sub-type unconfirmed.
- **Marks that exist in the app but not in v2** (kept, not deleted): rack `#292` on CW28 "PT2", pump `SNK 960` on CW30 "PT2 in".
- **`FJC 2 Test`** prep has no date; the v2 TESTS sheet has `26CW34 FJC Gravel Test` on 2026-08-17. Possibly the same event — not merged.
- **CW32 (2026-08-03) is already past**, so it is hidden from the *Prepared* column by default (`hidePastTests`).

## 11. Source data files (user re-uploads as needed)
- `BRAKES_STEERING_EVIDENCE_-_zp.xlsm` — parts evidence + TEST matrix. Sheets: CALIPERS, MASTER_CYLINDERS, STEERING_RACKS, STEERING_PUMPS, STEERING_TEST_CUBES, Discs_Pads, EVENT_DATABASE, Technical_Sheet, etc. Read with `openpyxl(data_only=True)`.
- `SM_Calendar_260615.xlsx` (sheet "Calendar 2026") — test calendar; Tests columns per month (June Q, July BD, Aug CQ, Sep ED, Oct FB/FU/FQ, Nov HD, Dec IQ) with cars in adjacent columns.
- Škoda Motorsport Parts PDFs (servopump export) — columns: Název / PN 6VT419861A / **S/N** / **Nájezd (km)** / Úložiště / Sestava.

## 12. Open / pending
- **Ambiguous pump SNs the user said to IGNORE** (don't appear in his table / multiple matches): SNK 1013, SN K013, SNK 0744, SNK 526, SNK 578, SNK 376 — leave as-is.
- Possible next: make test participation **editable** (currently seeded read-only); a **"by test" view** (per test → which parts); import full parts data from all Excel source sheets; export/import already works.
- Discs & pads, hoses, test cubes sheets exist in the Excel but are **not yet** in the app.

## 13. Conventions / hard rules
- Upright & caliper sets are 4-corner units (FL/FR/RL/RR together).
- Front diff & gearbox are separate (relevant in his transmission app, not here).
- Single-install enforcement across all component types.
- Don't seed guessed data as fact; seed only what the Excel clearly shows, leave the rest empty, and flag assumptions.
- Patches must be idempotent, name/SN-based, and not override manual edits (fill-only or one-time-guarded).
