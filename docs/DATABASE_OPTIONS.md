# Making the app multi-user — how to give it a database

## The problem

The app is one HTML file and keeps its data in the browser (`localStorage` plus
an optional shared file). That means one person, one machine. Two people
editing produce two different truths, and a cleared browser cache loses the lot.

HTML on its own has no database — but it does not need to become a different
kind of app to get one. **The app stays a single HTML file.** Only the storage
layer changes: today `saveData()` writes to `localStorage`, tomorrow it writes
to an HTTP endpoint. Everything else — tables, filters, Test Prep, undo — is
untouched.

## Options

| | Where data lives | Login | Offline at a test | Work to build | Škoda IT |
|---|---|---|---|---|---|
| **A. Supabase** | Hosted Postgres (EU) | built in | yes, with sync | small | needs approval — data leaves Škoda |
| **B. Microsoft 365** | SharePoint list, inside Škoda | Škoda account | weak | medium | easiest to approve |
| **C. Google Sheets** | Google Sheet + Apps Script | Google account | no | small | data leaves Škoda |
| **D. Internal server** | Škoda machine, Postgres/SQLite | anything | yes | medium | full control, needs an owner |

Option C is a spreadsheet pretending to be a database — it will not hold up at
200+ parts with a change log. Not recommended.

## Recommendation: A, unless IT says no — then B

Supabase is hosted Postgres. It gives a real SQL database, user accounts, and a
REST API without writing any server code, and it has a free tier that this data
volume never gets close to. The app keeps working exactly as it does now, and
gets read to everyone with the link.

**Do it in two phases so it is usable after the first one.**

### Phase 1 — shared data, fast

Store the same JSON document the app already produces in one Postgres row.

- everyone gets a URL and a login
- the app loads from the server on start, saves on every change
- `localStorage` stays as the offline cache — at Nardo with no signal you keep
  working, and it syncs when you are back
- a version counter catches "someone else edited while you had it open" instead
  of silently overwriting them

Limitation to be aware of: because the whole document is saved at once, two
people editing *at the same minute* still means one of them gets a warning and
has to reload. Fine for a small team, not fine for ten people at once.

### Phase 2 — proper tables

Normalise into real tables, so edits are per part and two people can work at
once without stepping on each other:

```
parts        id, cat, sub, pn, sn, status, loc, km, comment,
             set, pos, fluid, seal, hose_spec, dia, sensors, plug, ...
tests        id, code, name, date, surface
part_tests   part_id, test_id, mark          -- who ran which test
preps        id, name, cw, spec, car, date, location, notes
prep_parts   prep_id, part_id, excluded
log          ts, who, action, part, from, to, detail
```

This is also what makes the change log answer *who* changed something, not just
what — the current log has no user on it. And it makes the Excel questions
(duplicate serials, parts with no location) enforceable at the database instead
of caught by an audit afterwards.

## What is needed to start

1. **Decision on where data may live** — Supabase (outside Škoda) or M365
   (inside). This is the only real blocker; everything else follows from it.
2. **Who edits, who reads** — one shared password is fastest, per-user accounts
   are what makes the log worth reading.
3. **Whether it must work without signal** at a test. If yes, offline-first is
   part of phase 1 rather than an afterthought.

## What the app needs either way

Independent of the answer, these are worth doing:

- the storage layer needs to be one function pair instead of the current mix of
  `window.storage`, `localStorage` and the File System Access API
- the change log needs a `who` field
- the Excel data-quality findings (67 calipers with no location, 9 duplicate
  serials, placeholder `??` serials) should be fixed before a migration, not
  after — a database will happily store the same mess.
