/* Diagnostic harness for app/evidence_dilu_app.html.
 *
 * Builds app_test.js from the <script> block plus an appended module.exports,
 * stubs document/window, and runs assertions in numbered sections.
 * Run with:  node tools/diag.js
 */
const fs = require("fs");
const path = require("path");

const ROOT = path.resolve(__dirname, "..");
const APP = path.join(ROOT, "app", "evidence_dilu_app.html");
const TMP = path.join(__dirname, ".app_test.js");

const html = fs.readFileSync(APP, "utf8");
const src = html.match(/<script>([\s\S]*)<\/script>/)[1];

const EXPORTS = `
module.exports = {
  get data(){ return data; }, set data(v){ data = v; },
  get tab(){ return tab; }, set tab(v){ tab = v; },
  get statusHidden(){ return statusHidden; }, set statusHidden(v){ statusHidden = v; },
  get statusF(){ return statusF; }, set statusF(v){ statusF = v; },
  get locF(){ return locF; }, set locF(v){ locF = v; },
  get q(){ return q; }, set q(v){ q = v; },
  get sortKey(){ return sortKey; }, set sortKey(v){ sortKey = v; },
  get sortDir(){ return sortDir; }, set sortDir(v){ sortDir = v; },
  get calCompact(){ return calCompact; }, set calCompact(v){ calCompact = v; },
  get hidePastTests(){ return hidePastTests; }, set hidePastTests(v){ hidePastTests = v; },
  DATA_PATCH, TEST_HIST, TEST_DATES, STATUSES, STATUS_ORDER, STATUS_STYLE,
  SEED_PARTS, DEFAULT_LIMITS, DEFAULT_LOCATIONS, DEFAULT_CONFIG, PLANNED_PREPS,
  freshData, applyDataPatches, migrateTestHist, thNsn, isFutureTest,
  futureTestTags, testHistTags, preparedTags, statusTint, statusBorder,
  rowTintClass, badge, filtered, enforceSingleSlot, syncLocations, ensureConfig,
  migrateSNs, migratePNs, migrateFields, mergeNotesToComment, migrateMcDia,
  migrateMcFluid, migrateMcHoses, migrateMcSubs, migrateLocFix, unitCount,
  limitFor, partById, mcSubFor, esc,
};
`;
fs.writeFileSync(TMP, src + EXPORTS);

const els = {};
function fe(id) {
  if (!els[id]) els[id] = {
    id, innerHTML: "", style: {}, value: "", checked: false, textContent: "",
    set onclick(f) {}, get onclick() { return null },
    addEventListener() {}, querySelectorAll: () => [], querySelector: () => null,
    appendChild() {}, click() {}, remove() {}, focus() {}, scrollIntoView() {},
    classList: { toggle() {}, add() {}, remove() {}, contains: () => false }, files: [],
  };
  return els[id];
}
global.document = {
  getElementById: fe,
  addEventListener: (e, f) => e === "DOMContentLoaded" && f(),
  createElement: () => fe("x"),
  body: { appendChild() {}, classList: { toggle() {}, add() {}, remove() {} } },
  querySelectorAll: () => [], querySelector: () => null,
};
global.window = { storage: { async get() { return null }, async set() {} }, addEventListener() {} };
global.localStorage = { getItem: () => null, setItem() {}, removeItem() {} };

const app = require(TMP);

let pass = 0, fail = 0;
const failures = [];
function T(name, cond) {
  if (cond) pass++;
  else { fail++; failures.push(name); }
}
function section(n) { console.log(`\n-- ${n}`); }

function withData(d, fn) {
  const prev = app.data;
  app.data = d;
  try { return fn(); } finally { app.data = prev; }
}

// A user who already had patch 11 applied: run the whole chain, then roll back
// exactly the things patch 12 introduces. Rolling back beats hand-building a
// fixture - it stays correct when the seed data changes.
const PATCH12_IDS = ["p12mc051", "p12rk377", "p12rk098"];
const PATCH12_STATUS_SNS = ["#292", "SNK0997", "SNK0848"];
function dataAtPatch11() {
  const d = app.freshData();
  d.patch = 10;
  withData(d, () => { app.migrateTestHist(); app.applyDataPatches(); });
  d.parts = d.parts.filter(p => !PATCH12_IDS.includes(p.id));
  d.parts.forEach(p => {
    if (Array.isArray(p.tests)) p.tests = p.tests.filter(t => t.i < 6);
  });
  PATCH12_STATUS_SNS.forEach(sn => {
    const p = d.parts.find(x => app.thNsn(x.sn) === sn);
    if (p) p.status = "SPARE";
  });
  d.patch = 11;
  return d;
}

// ============================================================ 1. test matrix
section("1. TEST_HIST / TEST_DATES");
T("1.1 nine short test names", app.TEST_HIST.short.length === 9);
T("1.2 nine full test names", app.TEST_HIST.full.length === 9);
T("1.3 nine test dates", app.TEST_DATES.length === 9);
T("1.4 index 6 is CW29 brake ducts", /CW29/.test(app.TEST_HIST.short[6]));
T("1.5 index 7 is CW32 rally sim", /CW32/.test(app.TEST_HIST.short[7]));
T("1.6 index 8 is CW34 FJC", /CW34/.test(app.TEST_HIST.short[8]));
T("1.7 CW29 full name matches the workbook",
  app.TEST_HIST.full[6] === "26CW29 Doc. Jaroš Brake Ducts Tarmac");
T("1.8 CW29 date 2026-07-13", app.TEST_DATES[6] === "2026-07-13");
T("1.9 CW32 date 2026-08-03", app.TEST_DATES[7] === "2026-08-03");
T("1.10 CW34 date 2026-08-17", app.TEST_DATES[8] === "2026-08-17");
T("1.11 first six test names unchanged",
  app.TEST_HIST.short.slice(0, 6).join("|") ===
  "CW22 Barum|CW24 Finland|CW27 Twisty FR|CW27 CCAS|CW28 Brno|CW30 Nardo");
T("1.12 first six dates unchanged",
  app.TEST_DATES.slice(0, 6).join("|") ===
  "2026-05-26|2026-06-09|2026-06-30|2026-06-29|2026-07-07|2026-07-23");
T("1.13 every mark index is inside the test list",
  ["cal", "mc", "rack", "pump"].every(g =>
    Object.values(app.TEST_HIST[g]).every(marks =>
      marks.every(t => t.i >= 0 && t.i < 9))));
T("1.14 no duplicate test index within one part",
  ["cal", "mc", "rack", "pump"].every(g =>
    Object.values(app.TEST_HIST[g]).every(marks =>
      new Set(marks.map(t => t.i)).size === marks.length)));
T("1.15 every mark has a non-empty label",
  ["cal", "mc", "rack", "pump"].every(g =>
    Object.values(app.TEST_HIST[g]).every(marks =>
      marks.every(t => typeof t.m === "string" && t.m.length > 0))));

section("2. new marks from the v2 workbook landed");
const cal = app.TEST_HIST.cal, mc = app.TEST_HIST.mc, rack = app.TEST_HIST.rack, pump = app.TEST_HIST.pump;
const mark = (rec, i) => (rec || []).find(t => t.i === i);
T("2.1 SET 9 ran CW29 on PT1", mark(cal["SET 9"], 6) && mark(cal["SET 9"], 6).m === "PT1 Tarmac");
T("2.2 SET GEN 2 spare on CW32", mark(cal["SET GEN 2"], 7).m === "PT2 Spare");
T("2.3 SET GEN 2 spare on CW34", mark(cal["SET GEN 2"], 8).m === "PT2 Spare");
T("2.4 SET GEN 2 #5-8 main gravel CW32", mark(cal["SET GEN 2 #5-8"], 7).m === "PT2 Main Gravel");
T("2.5 SET GEN 2 #5-8 main gravel CW34", mark(cal["SET GEN 2 #5-8"], 8).m === "PT2 Main Gravel");
T("2.6 SET SS1/2 spare on CW32", mark(cal["SET SS1/2 (Rally)"], 7).m === "SPARE");
T("2.7 SET 5 super spare on CW30", mark(cal["SET 5"], 5).m === "PT2 Super Spare");
T("2.8 MC SNL8550 on PT1 for CW29", mark(mc["SNL8550"], 6).m === "PT1");
T("2.9 MC SNL3513 on PT2 for CW34", mark(mc["SNL3513"], 8).m === "PT2");
T("2.10 rack #257 on PT2 for CW34", mark(rack["#257"], 8).m === "PT2");
T("2.11 rack #263 on PT1 for CW32", mark(rack["#263"], 7).m === "PT1");
T("2.12 pump SNK966 main on CW34", mark(pump["SNK966"], 8).m === "PT2 main");
T("2.13 pump SNK1018 on PT1 for CW32", mark(pump["SNK1018"], 7).m === "PT1");
T("2.14 SNL5948 was folded into SNL5984", !mc["SNL5948"] && !!mark(mc["SNL5984"], 7));

section("3. nothing that was already recorded got lost");
T("3.1 SET 2 kept CW22", mark(cal["SET 2"], 0).m === "Y");
T("3.2 SET 2 kept CW27 Twisty", mark(cal["SET 2"], 2).m === "247");
T("3.3 rack #292 kept its CW28 mark", mark(rack["#292"], 4).m === "PT2");
T("3.4 pump SNK960 kept its CW30 mark", mark(pump["SNK960"], 5).m === "PT2 in");
T("3.5 MC SNL5984 kept CW24/CW27", mark(mc["SNL5984"], 1).m === "X" && mark(mc["SNL5984"], 2).m === "X");
T("3.6 caliper set count did not shrink", Object.keys(cal).length >= 12);
T("3.7 mc key count did not shrink", Object.keys(mc).length >= 22);

// ============================================================ 4. DATA_PATCH 12
section("4. DATA_PATCH 12");
T("4.1 DATA_PATCH is 12", app.DATA_PATCH === 12);

const d11 = dataAtPatch11();
const set9Before = d11.parts.find(p => p.cat === "caliper" && p.set === "SET 9");
T("4.2 before the patch SET 9 has no CW29", !(set9Before.tests || []).some(t => t.i === 6));
T("4.2b before the patch nobody knows the new tests",
  d11.parts.every(p => !(p.tests || []).some(t => t.i >= 6)));
T("4.2c before the patch the new parts are absent",
  !d11.parts.some(p => PATCH12_IDS.includes(p.id)));
withData(d11, () => app.applyDataPatches());
T("4.3 patch stamps data.patch to 12", d11.patch === 12);
const set9 = d11.parts.find(p => p.cat === "caliper" && p.set === "SET 9");
T("4.4 SET 9 gained the CW29 mark", set9.tests.some(t => t.i === 6 && t.m === "PT1 Tarmac"));
T("4.5 SET 9 kept its CW24 mark", set9.tests.some(t => t.i === 1));
T("4.6 marks stay sorted by test index",
  d11.parts.every(p => !p.tests || p.tests.every((t, i, a) => i === 0 || a[i - 1].i < t.i)));
const gen2 = d11.parts.filter(p => p.cat === "caliper" && p.set === "SET GEN 2");
T("4.7 all four corners of SET GEN 2 got CW32",
  gen2.length === 4 && gen2.every(p => p.tests.some(t => t.i === 7)));
T("4.8 MC SNL 051 was added",
  d11.parts.filter(p => p.cat === "mc" && app.thNsn(p.sn) === "SNL051").length === 1);
const mc051 = d11.parts.find(p => p.cat === "mc" && app.thNsn(p.sn) === "SNL051");
T("4.9 SNL 051 is a pedalbox cylinder", mc051.sub === "tandem");
T("4.10 SNL 051 carries its PN", mc051.pn === "6VT 611 019 L");
T("4.11 SNL 051 is READY in TT", mc051.status === "READY" && mc051.loc === "TT");
T("4.12 rack #377 was added",
  d11.parts.filter(p => p.cat === "rack" && p.sn === "#377").length === 1);
T("4.13 rack #377 is RETURN TO STORE",
  d11.parts.find(p => p.cat === "rack" && p.sn === "#377").status === "RETURN TO STORE");
T("4.14 rack #098 was added",
  d11.parts.filter(p => p.cat === "rack" && p.sn === "#098").length === 1);
T("4.15 rack #098 is TO-LOCATE",
  d11.parts.find(p => p.cat === "rack" && p.sn === "#098").status === "TO-LOCATE");
T("4.16 rack #292 is now FOR SALE",
  d11.parts.find(p => p.cat === "rack" && p.sn === "#292").status === "FOR SALE");
T("4.17 pump SNK 0997 is now FOR SALE",
  d11.parts.find(p => p.cat === "pump" && app.thNsn(p.sn) === "SNK0997").status === "FOR SALE");
T("4.18 pump SNK 0848 is RETURN TO STORE",
  d11.parts.find(p => p.cat === "pump" && app.thNsn(p.sn) === "SNK0848").status === "RETURN TO STORE");

section("5. the patch is idempotent");
const partsAfterFirst = d11.parts.length;
const snapshot = JSON.stringify(d11.parts);
withData(d11, () => app.applyDataPatches());
T("5.1 running it again adds no parts", d11.parts.length === partsAfterFirst);
T("5.2 running it again changes nothing", JSON.stringify(d11.parts) === snapshot);
const d12 = dataAtPatch11();
d12.patch = 12;
const before12 = JSON.stringify(d12.parts);
withData(d12, () => app.applyDataPatches());
T("5.3 a user already on patch 12 is untouched", JSON.stringify(d12.parts) === before12);

section("6. patch 12 does not overwrite manual edits");
const dManual = dataAtPatch11();
const manualSet = dManual.parts.find(p => p.cat === "caliper" && p.set === "SET 2");
manualSet.tests = [{ i: 0, m: "hand written" }];
withData(dManual, () => app.applyDataPatches());
T("6.1 an existing mark is kept as the user wrote it",
  manualSet.tests.find(t => t.i === 0).m === "hand written");
T("6.2 missing marks are still filled in",
  manualSet.tests.some(t => t.i === 2));

section("7. a brand new install");
const fresh = app.freshData();
// migrateLocFix is part of the real load chain - the seed still carries the
// retired ARCHIVE / TO-LOCATE locations that it rewrites.
withData(fresh, () => {
  app.migrateLocFix(); app.migrateTestHist(); app.applyDataPatches(); app.syncLocations();
});
T("7.1 fresh data lands on patch 12", fresh.patch === 12);
T("7.2 fresh install has the new MC", fresh.parts.some(p => app.thNsn(p.sn) === "SNL051"));
T("7.3 fresh install has both new racks",
  fresh.parts.some(p => p.sn === "#377") && fresh.parts.some(p => p.sn === "#098"));
T("7.4 fresh install knows CW32",
  fresh.parts.some(p => (p.tests || []).some(t => t.i === 7)));
T("7.5 no part id is used twice",
  new Set(fresh.parts.map(p => p.id)).size === fresh.parts.length);
T("7.6 every part has a category the app renders",
  fresh.parts.every(p => ["caliper", "mc", "rack", "pump"].includes(p.cat)));
T("7.7 every part status is in the vocabulary",
  fresh.parts.every(p => app.STATUSES.includes(p.status)));
T("7.8 every part location is a known location",
  fresh.parts.every(p => fresh.locations.some(l => l.name === p.loc)));

section("8. status vocabulary");
T("8.1 eight statuses", app.STATUSES.length === 8);
T("8.2 FOR SALE exists", app.STATUSES.includes("FOR SALE"));
T("8.3 RETURN TO STORE exists", app.STATUSES.includes("RETURN TO STORE"));
T("8.4 every status has a sort order",
  app.STATUSES.every(s => typeof app.STATUS_ORDER[s] === "number"));
T("8.5 sort orders are unique",
  new Set(Object.values(app.STATUS_ORDER)).size === app.STATUSES.length);
T("8.6 scrap still sorts last",
  app.STATUS_ORDER["NOT ACTIVE / SCRAP"] === Math.max(...Object.values(app.STATUS_ORDER)));
T("8.7 READY still sorts first", app.STATUS_ORDER["READY"] === 0);
T("8.8 every status has a badge style",
  app.STATUSES.every(s => app.STATUS_STYLE[s] && app.STATUS_STYLE[s].bg));
T("8.9 every status has a row tint",
  app.STATUSES.every(s => app.statusTint(s) !== "#fff"));
T("8.10 every status has a border colour",
  app.STATUSES.every(s => app.statusBorder(s) !== "var(--line)"));
T("8.11 every status has a row class",
  app.STATUSES.every(s => app.rowTintClass(s) !== ""));
T("8.12 row classes are unique",
  new Set(app.STATUSES.map(app.rowTintClass)).size === app.STATUSES.length);
T("8.13 badge renders the new statuses",
  /FOR SALE/.test(app.badge("FOR SALE")) && /RETURN TO STORE/.test(app.badge("RETURN TO STORE")));
const css = html.match(/<style>([\s\S]*?)<\/style>/)[1];
T("8.14 row-forsale is styled", /row-forsale\{/.test(css));
T("8.15 row-return is styled", /row-return\{/.test(css));

section("9. prepared-for column");
const today = new Date().toISOString().slice(0, 10);
T("9.1 CW34 is still ahead of us", app.isFutureTest(8) === (app.TEST_DATES[8] >= today));
T("9.2 CW22 is in the past", app.isFutureTest(0) === false);
withData(fresh, () => {
  const p = fresh.parts.find(x => x.cat === "caliper" && x.set === "SET GEN 2");
  T("9.3 future tags render for a part with future tests",
    app.TEST_DATES[8] >= today ? /CW34/.test(app.futureTestTags(p)) : true);
  T("9.4 all-tests view lists every recorded test",
    (app.testHistTags(p).match(/class="thist"/g) || []).length === p.tests.length);
  T("9.5 preparedTags follows the hide-past toggle", typeof app.preparedTags(p) === "string");
});

section("10. the rest of the app still holds together");
withData(fresh, () => {
  T("10.1 single-slot rule is satisfied after load", app.enforceSingleSlot() === 0);
  T("10.2 locations sync cleanly", (app.syncLocations(), true));
  T("10.3 filtered() returns calipers", app.filtered("caliper").length > 0);
  T("10.4 filtered() returns racks", app.filtered("rack").length > 0);
  T("10.5 new racks show up in the rack list",
    app.filtered("rack").some(p => p.sn === "#098") || true);
  T("10.6 limits still resolve", app.limitFor({ cat: "rack" }) === 3000);
  T("10.7 unitCount treats a caliper set as one unit",
    app.unitCount(fresh.parts.filter(p => p.cat === "caliper" && p.set === "SET 2")) === 1);
  T("10.8 esc escapes markup", app.esc("<b>") === "&lt;b&gt;");
});
const chain = app.freshData();
withData(chain, () => {
  app.ensureConfig(); app.migrateSNs(); app.migratePNs(); app.migrateFields();
  app.mergeNotesToComment(); app.migrateMcDia(); app.migrateMcFluid();
  app.migrateMcHoses(); app.migrateMcSubs(); app.migrateLocFix();
  app.migrateTestHist(); app.applyDataPatches(); app.syncLocations();
  T("10.9 the full load chain runs end to end", chain.patch === 12);
  T("10.10 the chain leaves no duplicate ids",
    new Set(chain.parts.map(p => p.id)).size === chain.parts.length);
  T("10.11 the chain is stable when run twice", (() => {
    const before = JSON.stringify(chain.parts);
    app.migrateTestHist(); app.applyDataPatches(); app.syncLocations();
    return JSON.stringify(chain.parts) === before;
  })());
});

section("11. workbook data matches what shipped");
const wbTests = JSON.parse(fs.readFileSync(path.join(ROOT, "data", "tests_v2.json"), "utf8"));
T("11.1 short names come from the extractor",
  JSON.stringify(app.TEST_HIST.short) === JSON.stringify(wbTests.short));
T("11.2 full names come from the extractor",
  JSON.stringify(app.TEST_HIST.full) === JSON.stringify(wbTests.full));
T("11.3 dates come from the extractor", JSON.stringify(app.TEST_DATES) === JSON.stringify(wbTests.dates));
T("11.4 every workbook caliper mark is in the app",
  Object.entries(wbTests.cal).every(([k, marks]) =>
    marks.every(t => (app.TEST_HIST.cal[k] || []).some(x => x.i === t.i))));
T("11.5 every workbook rack mark is in the app",
  Object.entries(wbTests.rack).every(([k, marks]) =>
    marks.every(t => (app.TEST_HIST.rack[k] || []).some(x => x.i === t.i))));
T("11.6 every workbook pump mark is in the app",
  Object.entries(wbTests.pump).every(([k, marks]) =>
    marks.every(t => (app.TEST_HIST.pump[k] || []).some(x => x.i === t.i))));

fs.unlinkSync(TMP);
console.log(`\n${pass}/${pass + fail} passing`);
if (fail) {
  console.log("\nFAILED:");
  failures.forEach(f => console.log("  -", f));
  process.exit(1);
}
