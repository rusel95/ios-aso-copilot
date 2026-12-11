# Changelog

What has landed, newest first. `ROADMAP.md` holds what has not.

Each entry names the roadmap items it closes. A number that disappears from the roadmap can be
followed here. Changes are pushed to [github.com/rusel95/ios-aso-copilot](https://github.com/rusel95/ios-aso-copilot).

---

## Unreleased

- `evals/evals.json`: three agent-level cases (orientation, judging a closed window, and a near miss that must not fire). Written, not run yet.
- `collect` holds `marketing/.lock` and refuses a second pass on the same store, and writes `marketing/runs/<utc time>.json`: per stage its status (`not run` for one the pass never reached) and seconds, and for the pass the files touched and the rows each series gained. Closes roadmap item R-12 in part: there is still no resume.
- A test scans every file in `references/` for backticked repository paths and fails on one that does not exist. The references no longer lean on a `specs/` folder that is not in the repository, `README.md` no longer describes the removed npx installer, `references/judge.md` states one demand rule (an unlisted term is below the cut, never zero) in place of a fixed popularity band, and `references/actions.md` has no orphan step numbers.
- `.github/workflows/tests.yml` runs the unit tests on every push and pull request, on macOS and Python 3.13 (the SwiftBar plugin reads dates with BSD `date`; the help goldens are recorded on 3.13+, and older versions print `--country, -c COUNTRY` differently). It needs no secrets and reaches no service.
- `reviews respond` needs `--queue-id Qnnn`: it refuses unless `queue.md` holds that entry with exactly this command and an `**Approved**:` line (an entry `auto` mode wrote is pending, not approved), takes a claim in `.claims/` before calling `asc`, runs it once, and appends "Qnnn approved, executed" to `decisions.md`; the export no longer lists an executed entry as waiting. A run killed after the call, or an `asc` that exits non-zero, leaves its claim and the next run refuses until a person looks. The approval line must start with a date, a duplicate or malformed entry is refused, and only a `## <day> — Qnnn approved, executed` heading of `decisions.md` counts as an execution (the export honours `--as-of` for it). The mark is text an agent can also write: the gate stops a slip, it does not prove consent. `--dry-run` checks without posting. The other fenced commands still rest on the list in `references/commands.md`.

## 3.2.0 — what was tried, what runs, what is next

An audit on two real stores: the data was there, and a reader still could not tell what had been tried, what was
running and what was planned. A hypothesis lost its description at every step: the export, the page, the report.

- **A hypothesis says what it changes.** `hypotheses.json` gains `change` and `mechanism`, as the file's frontmatter
  holds them; the card shows them above the prediction. Two new keys of every hypothesis, so `export` again before
  `build`.
- **In flight and Planned on the Ledger.** Two lists beside Judge: the open windows with the days left, and the
  hypotheses written and not shipped, nearest to the store first (`staged`, `queued`, `draft`), each with what it
  changes. A row opens its card.
- **Section A lists what still asks for something.** Due, open and not shipped, each with its title; the judged ones
  are one line of counts by verdict, and `ledger report --all` lists them. `status` and `brief` print the same
  section, so they are shorter by the same rows.
- **The report counts what the page counts.** It reads channel experiments (`C###`) too, as the export does; one is
  marked `channel — not rank-measured`, not as a rank record with no markets.
- **Only a live, unjudged hypothesis holds a storefront.** A draft that never shipped no longer turns every key of its
  storefront into `open hypothesis, not yet dominant` in section C and in `keys.json`, and is no longer named as "in
  flight" in a new draft. `status: abandoned` closes a hypothesis with no verdict: it is counted as judged,
  `abandoned`, not as waiting to ship.
- **`ledger draft` writes the file.** Into `hypotheses/<id>-<market>-<first query>.md` (`--out` for another place):
  two drafts printed and not saved were handed the same id. A query is found whatever case the store holds its key
  in; the line `propose` prints was refused for a key stored with capitals.
- **`propose` describes the draft a storefront already has**: its id, status and what it changes.
- **`due` names what is due first**, then the rank reads still needed: a window can be due with every read taken.
- **Less to scroll.** `export` names the files it wrote and counts the rest. On the page the charts the app is not in
  and the table of every tracked key are folded, and the sources strip moved below the figures.
- **The answer's order** (`references/judge.md`): what was tried and what came of it, what is running, what is next;
  the funnel and the money after, as context.
- Removed `scripts/measure_velocity.py`: nothing called it.

## 3.1.0 — the reasoning on the page

The Ledger tab said which hypotheses worked, and not why. The judgement lived only in the store's markdown files.
Now it is carried to the page, as written, and nothing on the page computes or judges it.

- **The reasoning behind each verdict.** `hypotheses.json` gains `reasoning`: the latest `Verdict reasoning`
  section of the hypothesis file (`{date, text}`, or `null`). The newest day in the heading wins; an undated
  section loses to a dated one. Read as the file stands today, whatever `--as-of` says, like the verdict.
- **Every hypothesis, and a card for each.** The Ledger lists all of them, newest first, with a filter by verdict or
  state (`#/ledger?mark=worked`, a link, so it can be shared). A square or a row opens its card: title, verdict, live day
  and window, prediction, kill criterion, confounds, the reads against the window, and the reasoning.
- **A Notes tab.** The new `notes.json` carries the newest eight entries of `decisions.md` (dated on or before the
  day exported) and the latest `reports/*cycle*.md` (by the day in its name). Plain escaped text; a long one is cut at
  a line end and says so.
- **`check` reads it too.** The new text sits in `data/`, so the clean check refuses an address, a key or an
  account identifier in it, by file and kind, never by value; the export masks the store's own identifiers there
  as it does in a confound.
- **A new entity file, so re-export.** `notes.json` is the fourth entity file and `reasoning` a new key of every
  hypothesis; `build` refuses an older `data/` until `export` has been run again. The contract stays `@1`: the
  producer and the page are one skill.
- **A brand query is never tracked** (#9). `ledger.py refresh` does not ask Apple for it, `ledger.py ingest` skips
  it, and `ledger.py drop-brand` removes the rows an older store holds, whole records, through a file it swaps in. A
  brand token is a whole word in every script: `сон` is no longer a hit inside `сонник`.
- **A verdict word the page has no colour for** (`superseded`) is drawn as judged and named in the legend, instead
  of an empty square.
- **A menu-bar face, SwiftBar** (#7). Per store: hypotheses due, the last rank sweep, links to the page and the
  folder, and collect, page and publish in Terminal (`assets/swiftbar/`, `references/swiftbar.md`). A store it cannot
  read leaves the title at `?`, never `✓`.
- **One rank sweep per machine, enforced.** `ledger.py refresh` holds `~/.cache/ios-aso-copilot/rank-sweep.lock`
  and refuses a second sweep, whichever command, menu or project starts it; the lock goes with the process.

---

## 3.0.0 — collect, export, page

The skill now has three boundaries. `collect` reads the sources and appends to the store. `export` turns
the store into `marketing/data/`, offline and for a stated day. `build` turns `data/` into one
self-contained page. The same store and day give the same bytes.

- **A page with history.** `ios-aso-copilot export` writes the contract `aso-copilot/dashboard-data@1`:
  flows by closed Monday week, stocks by snapshot day, and three entity files (hypotheses, tracked keys,
  queue and releases). `ios-aso-copilot build` writes `index.html` with Overview, Ledger, Keywords, Store
  funnel, Money, Apple Ads, In-app and How data gets here. The page computes nothing; a figure the store
  cannot give is `unavailable` with a code and a reason.
- **One owner per figure.** The ledger's functions moved into `scripts/aso/` and the export calls them, so
  the ledger report, the data files, the page and `STATE.md` cannot disagree. `STATE.md` is written by the
  export; a hand-written one is kept until it is archived.
- **Series that had no history now have one.** `lifecycle.csv` (opt-in installs and deletions by week),
  `cashflow_weekly.csv`, `ads.csv`, `revenue.csv`, `telemetry.csv`, `ratings.csv`, `charts.csv`,
  `releases.csv`. Each is appended by one stage of the pass.
- **The pass reads its sources side by side.** `collect` (also `cycle`) runs its stages at once and prints
  them in stage order; `--ranks` adds the full rank sweep beside them and the ledger report waits for all;
  `--jobs 1` runs them one after another. The funnel collector reads its three reports at once, keeps the
  daily reports per app under `~/.cache/ios-aso-copilot/funnel/<app id>` and asks only for new days. A pull
  that App Store Connect rate-limits keeps what it has and the next one goes on from there.
- **The whole history.** Each stage asks its source for everything since the app was first released that the
  store lacks: search popularity and impression share for every week Apple still answers for, revenue and
  Apple Ads results from the release day (Apple Ads in ninety-day pieces, and for a store with no
  subscription provider too), in-app weeks from the first whole week of event tables, and the funnel also from
  the app's one-time snapshot request. Apple's weekly figures are dated by the week they measure, and the page
  draws each term's popularity across the weeks held.
- **New commands.** `due` lists the rank reads live hypotheses need at the end of their windows. `check`
  looks through `data/` for what must not be published. `propose` generates the next rank hypotheses from the
  store: the storefronts with no window in flight, by money at stake, each with its basket and the line that
  drafts it; writing the drafts is now the closing step of a full run.
- `publish` pushes the built page, and only the page, to the `gh-pages` branch of the app's repository, after
  the data and the clean check pass; the app's checkout is not touched. With `**Pages repository**`, `**Pages branch**`
  and `**Pages path**` in `config.md` it adds the page to a folder of a repository that already serves pages,
  as one commit on top. The export masks the store's own
  account identifiers where a text holds one, and the page carries `noindex`.
- Chart positions are read for every storefront the store tracks a key in, with no config line; the count of
  written reviews is stored beside the ratings.
- **Many projects.** One store per project; every command takes `--store` and writes only inside it. A
  project names its own credentials file; when it is not on the machine, the machine's settings are used
  and the pull says so.
- **Smaller files, one CLI.** No Python file under `scripts/` is over 600 lines (the largest was 2,751).
  Entry files keep their paths. Commands that change something outside the store live in one module that
  `collect` never reaches.
- **Tests.** `python3 -m unittest discover -s tests -t .`: recorded help texts and ledger report, a golden
  manifest of an invented sample store's data files, `STATE.md` and page, and boundary tests (no network
  or clock in the export, no socket in a self-check).
- `SKILL.md` is a router of a quarter of its size; its detail moved to `references/collect.md`,
  `export-and-page.md`, `judge.md`, `actions.md` and `commands.md`.
- **What the review of this release found, fixed before it shipped.** `publish` without a folder replaces its
  branch whole, so it now refuses a branch that holds anything but the page. The clean check refuses until the
  owner has said what must not be published (`**Never publish**:` in `config.md`, or `none`). `rc` starts from the
  app's first release, and a pull never stores the part of a week it began in as a week; the subscription
  overview is dated by the day it was read; spend of a campaign that ran in several storefronts is
  unattributed, not given to one. `--as-of` replays the ranks and demand of its day in the ledger report, and a
  change that goes live after that day is not yet live. A funnel week is written only from the later of its
  two reports' first whole Monday. The export names a row with stray cells, and a re-read week with a blank
  replaces its earlier row. `info` reports the version of `package.json`. The scheduled rank reads rebase and
  retry a push that lost a race.
- **What a run on a real store found, fixed before it shipped.** A second `collect` that got no Apple Ads install
  count appended every ads row again with a blank, and the export took the blank: installs and CPI read "nothing to
  measure" for every week. A blank install count now never replaces a known one (`append_changed(..., keep=)`), and
  a row that differs in nothing else is not appended. An In-app share above a whole (more `completed` than
  `initiated`, from app versions that sent no start event) is unavailable, not 1481%. The funnel digest shows the
  newest week, not every week a history pull recorded. A GA4 failure prints the error that ended it, one line.
- **What was left of that review.** A series file of an older version no longer stops a pass with a `KeyError`: its
  rows are kept and gain the new columns blank, and a header that is not a part of ours is refused, not guessed at.
  A store that already holds a blank install count heals on read. `export` refuses a day before the one `data/`
  holds (it would delete the later files) unless `--rewind` is given. The in-app weeks ignore a `TODO` placeholder,
  read `Firebase Property ID` as the property, and take the newest eight weeks a pass. The radar keeps an empty
  answer for a week Apple has settled instead of asking again every pass. `status` reads the chart of the store's
  own storefront, not always Ukraine. The committed `.claude/launch.json` that named one machine's scratch folder
  is gone, and a test fails on a tracked file that names one.
- **What a second run on the real store found in that.** `status` shows the chart of the storefront that brings
  the most first downloads in the funnel (config.md's first `Charts storefronts` still decides), not the one with
  the most tracked keys: a basket is widest where it is searched, which is not where the app lives. A `Charts
  genres` line with no genre the skill knows says so instead of "list index out of range".
- **One pool of keywords.** Candidates lived in `ranks.csv`, the tracking lists, `ads/`, the hypotheses' `queries:`
  and the popularity files, and what `keywords hints`, `keywords competitors` and `google suggest` found was only
  printed. `keywords registry build` folds all of it, offline, into `keywords/registry.csv`: one logical row per
  market and query, with where it came from (`sources`), whether the rank ledger tracks it, its latest position and
  request status, its popularity (`below N` stays unknown, not zero), the hypotheses that name it, and an
  own-metadata flag (the row is kept and left out of candidates and overlaps). A brand key (a whole-word hit of a
  config.md brand token) is never tracked: every way in refuses it, and `build` drops one an older registry holds.
  Append-only, no clock beyond `--as-of`, and a second build appends nothing. `keywords registry show` gives the counts by market and source, the
  candidates not yet tracked and the largest overlaps; `keywords registry add`, and `--record` on `keywords hints`,
  `keywords competitors`, `google suggest` and `harvest_keywords.py`, put what the network found into it with its
  source. The two apostrophes stay two rows (U+0027 and U+2019 are two queries to Apple); `show` lists the pairs.
  `add` takes only what a network command finds, and refuses (and names) a term starting with `=`, `+`, `-` or `@`; a key a
  tracking list names is not shown as a candidate; a file with no `text` column, an unreadable text file, a basket for a market
  that is no storefront and a store with no brand tokens are reported, not skipped quietly.

**Changed behaviour to know about.** The pass pulls the funnel with the skill's own `pull_funnel.py` even
when the app's store carries a script of that name: only the skill's collector writes closed Monday weeks,
which is all the export shows. No funnel week is written unless both reports were read. The key join between
a hypothesis's queries and the tracked keys is exact first, then by case, spacing and apostrophe form; two
tracked keys that differ only that way are never merged. The template no longer carries a `STATE.md`. The revenue pull no longer starts at a date typed into the code
(it was one app's release day). A week before the first BigQuery events table is no longer stored as zeros.

---

## Unreleased — de-identified for the public repo

- Removed the author's own app data: app and bundle IDs, the two-app showcase in the README, Apple Ads account and campaign IDs, hypothesis IDs, one-app worked examples and personal paths. Each example is now a placeholder or a pattern.
- Removed the single-app launch plan (`references/directory-launch-strategy.md`). The channel playbook keeps its structure with placeholders.
- Country defaults moved from Ukraine (`UA`) to the United States (`US`) in `copilot.py` (`google`, and the commands that read `--country`). Pass `--country` explicitly.
- `pull_ga.py` looks for `GoogleService-Info.plist` one folder below the repo root instead of a hard-coded app folder.
- The §10.B auction assumption in `apple-ads.md` is marked unverified; the v2.9.1 entry no longer claims a validated result.

## v2.9.1 — The "Budget Exhaustion Snatcher" (Floor Sweeper ASA Playbook) — 2026-10-18

Documents the "Budget Exhaustion Snatcher" strategy in `references/apple-ads.md` §10.B:
- **Concept:** High-volume head and mid terms (`cleaner`, `очистити пам'ять`, `storage cleaner`, `видалити фото`) are normally dominated by high-bidding competitors ($0.60–$1.50+ CPT) whose finite daily budgets ($15–$50/day) deplete rapidly by midday or early afternoon.
- **Mechanics (unverified):** if aggressive competitors exhaust their daily caps, the clearing price may fall toward the reserve floor ($0.15–$0.30 CPT). Apple does not document this; it is a hypothesis to measure, not a fact.
- **Safety Boundaries:** Pure EXACT match, Search Match OFF, negative keywords active, and a strict daily budget ceiling to ensure zero risk during peak competitor hours ($0.00 spend) and bounded loss protection.
- Per-country EXACT basket expanded and re-capped in one live flight (a configuration change; no measured result yet).

## v2.9.0 — Google search intelligence that says when it cannot tell — 2026-10-18

Closes R-45 (and partially R-11). Google Trends and Google Autocomplete next to the Apple-side tools, read AFTER them:
- `copilot.py google trends` — head-to-head interest for up to 5 terms; `--related` for top and rising queries, `--geo` for the
  regional split.
- `copilot.py google suggest` — live Google Autocomplete for a seed; `--matrix` expands it over question, platform, size, device and
  tool modifiers.
- `copilot.py google batch` — many terms against one anchor, four candidates plus the anchor per Trends request. It never prints a
  number it cannot support: an anchor that reads 0 or a throttled (empty) response is `n/a`, a candidate Trends rounds to 0 next to
  the anchor is "below Trends' floor", and an anchor whose weekly index averages under 8 prints a warning that the table is only an
  order and names a mid-volume term to re-run with. `--json` carries `notes`, `unavailable`, `anchor_means` and `warnings`.
- One pytrends loader for both commands (`<skill>/.venv`, no home-directory path: the repo is public and shared across apps); a
  self-check covers the normalisation (`copilot.py --self-check`).
- `references/google-search-intelligence.md`: the evidence order (Apple autocomplete, ranks, Ads delivery, then Google), what Trends
  is (web search, mixed languages, relative), the traps seen in real runs, and a worked Google-against-Apple table. It states no field
  weights: Apple publishes none.

## v2.7.4 — per-country hand-written Exact lists, and two attribution traps — 2026-10-11

- `references/apple-ads.md` §10: a per-country hand-written basket is built in stages: (1) a research brief per storefront from a native-level agent (vocabulary, typing habits, errors, triggers, a category plan, autocomplete seeds); (2) a SERIAL Apple autocomplete pull (MZSearchHints answers HTTP 429 when several storefronts run in parallel: 221 of ~1,700 calls; treat `ERROR` rows as unknown and re-fetch them serially at >= 1.2 s); (3) the agent writes the phrases by hand in a strict TSV with an English gloss, no generators; (4) a different agent reviews every row (core / adjacent / reject plus a reason); (5) `ads_keywords.py`. The writers stopped at 700-890 phrases rather than pad with variants Exact already absorbs: report the true count, not the quota.
- Before calling an earlier basket "machine-generated", read `decisions.md`: an earlier basket already held model-written natural phrases (added at a lower bid for ~2.5 days), so "hand-written vs scripted" was not the new variable; the bid level and the full window were.
- Brief key writers with the real business model: for a paid app, price-intent words (free, gratis, ilmainen, ilmaiseksi, kostenlos, ...) and typos of them are rejected, "free up space" (storage) stays. Briefs that said "free tier" put 101 such keys live before anyone caught it; they were paused the same day.
- A price ladder is part of a hypothesis only when its steps are written before launch (phase, trigger, who approves); a bid that clears nothing at $0.20 can mean price, not demand, so say which in the verdict.

## v2.7.3 — brand-token keys leave section B and `draft` — 2026-10-09

- `ledger.py report`: section B now skips brand-token keys (whole word, `**Brand tokens**:` in config.md) and prints how many it dropped, as section C and `bands` already did. `draft` refuses a basket that contains a brand-token query. Self-check covers both (section B with and without a brand token).
- `SKILL.md` evidence rule reworded to say brand queries are out of every count; they remain an indexation check only. Landed in `cc61cc6`; the changelog entry and the section B assertion were added afterwards.

## v2.7.2 — attribution check for Apple Ads flights — 2026-10-09

- `references/apple-ads.md` §1: a flight is credited with a rank or install result only after the per-keyword report shows the named keys delivered; save the exports at close because an expired campaign's live lookup can return 0 keywords. Found when a saved September export showed that an Israeli flight credited to four Hebrew keys had delivered only through one English keyword.

## v2.7.1 — honest cycle stages, per-market rank ingest, per-term popularity — 2026-10-08

Found while running the full cycle for a real app on 2026-10-07 (ASC analytics 429, a hung `us` storefront).

- `copilot.py brief`: one screen with App Store Connect state (health, blockers, build, TestFlight, versions, subscriptions, IAP), the Top-200
  bands per storefront (`ledger.py bands`: keys in top10/30/100/200/out now, inside the top 200 at first observation / previous refresh /
  now), every hypothesis with its state, and the store funnel digest. It reads and writes nothing.
- `copilot.py cycle` prints a **FUNNEL DIGEST** before the stage table: the App Store funnel by country (impressions, page views,
  first-time downloads, PV/impr, dl/impr, dl/PV, trials) and the opt-in install lifecycle (installs, deleted %, ≤1 day), read from
  `weekly.csv`/`lifecycle.csv`, flagged STALE after 3 days; the GA4 report is shown whole (cap 250 lines, was 80, which cut off the
  sequential funnel).
- `copilot.py cycle`: closes with a `STAGE SUMMARY` table (stage / ok·partial·failed·skipped / reason). The funnel
  step streams `pull_funnel.py` and names its cause (e.g. the 429) in the warning instead of "exited with code 1".
- `ledger.py`: a query the API answers with **zero results** is recorded as `no-results`, not `beyond-depth`. Native queries in
  si, bg, lt, lv, ee, md and the Dravidian scripts return an empty list, so "absent from the top 200" was never true; those keys
  (38 in one app) are dropped from every comparison while their latest reading is empty (a key that later answers is measurable again; one empty answer never erases history), named in the coverage line and flagged per hypothesis in section A
  (`+N zero-result: unmeasurable`). Older rows of such keys are dropped too, so no migration is needed.
- `ledger.py ingest_by_observed_day(..., group=)`: callers can track extra baskets (e.g. Apple Ads keywords that served
  impressions, group `asa-observed`) without a second ingest path.
- `ledger.py refresh` keeps each key's own `group` (it would have relabelled `asa-observed` keys as `target`).
- `copilot.py cycle`: a GA4 pull that exits 2 (partial) keeps its tables and says why, instead of "GA4 pull failed: exit 2"
  with the data dropped; the funnel failure cause is the last error line (the exception), not a traceback source line.
- `ledger.py refresh`: ingests each storefront as it finishes, dating rows by their own `observed_at` (it used to
  ingest once at the end under the start day, so a crash or a hung storefront lost every finished market and a
  run crossing midnight mis-dated rows). Exits **3** when a storefront failed or keys got no response (it exited 0).
  A retry such as `--markets us` no longer overwrites the earlier `snapshot_<day>.json` with `{}`.
- `rank_audit.py`: `_get` has a 30 s TOTAL deadline. `timeout=8` only bounds each socket wait, so a throttled server dripping the
  body kept the `us` storefront stuck for 46 minutes, twice; it is now an `error` row like any failed request.
- `rank_audit.py`: with `--keywords-file` / `--keywords` the header says `[explicit basket]` and the real query
  count, not "[Niche: whitenoise]" and "fallback keyword lists".
- `copilot.py keywords popularity --terms`: answers per term from the stored radar (`head N` / `below N` /
  `no data` / `—`); it used to ignore `--terms` and print the whole radar report when the market had no rows.
- `references/funnel-analytics.md`: how an app's `pull_funnel.py` should treat a failed Purchases or
  Installation report (write the week, blank trials) versus a failed Discovery or Downloads report (refuse).

---

## v2.6.1 — 4 high-converting intent clusters, popularity API thresholds, and localization vacuum checks — 2026-10-03

- **The 4 High-Converting Intent Clusters**: Codified generation of international Exact keywords across four
  empirically proven clusters (Action + local "app/program" noun suffixes, third-party messenger/sharing constraints,
  acute storage exhaustion triggers, and heavy format targets) based on multi-country telemetry.
- **Apple Ads Search Popularity API Mechanics**: Documented `asc ads insights search-term-popularity find` behavior,
  clarifying that Apple only indexes head terms (Pop >= 45–50). Absence in this index represents mid/long-tail
  sweet-spot opportunities where $0.15–$0.25 bids clear taps without institutional competitor pressure.
- **Localization Vacuum Audit**: Added pre-launch probe guidance using the iTunes Search API to detect markets
  where local search demand is served exclusively by unlocalized foreign apps, signaling prime conversion ground.
- Updated `references/apple-ads.md`, `SKILL.md` step 2b, and `FINDINGS.md`.

---

## v2.6.0 — natural Exact phrases, protected seeds and honest delivery — 2026-10-02

- `ads_keywords.py`: local accepted/rejected exports from whole-phrase model generation and a separate semantic pass.
  Deterministic NFC/case/space dedup, protected seeds before the cap, whole-word brand filtering and word-order labels.
  No matrix filler, random set slice, semantic score or automatic upload. One offline self-check covers the failure modes.
- `radar.py`: an empty report says delivery is unknown; bid-keyword traffic is no longer described as actual per-query data.
- Ads playbook replaces unsupported reserve-price/auction formulas, equal budget splitting, daily hard-cap promises and
  zero-impressions → automatic bid escalation. Adds native end-time controls, staged repairs with complete read-back,
  distinct evidence types, stable 14/28-day rotation heuristics and attribution limits. Existing authorization persists.
- Verified offline self-checks and used the exports for an authorized Hebrew/English repair; app-specific
  payloads, current budgets and live results belong in that app's marketing store, not in the generic skill.

---

## v2.5.2 — the radar survives a campaign that has not shown yet — 2026-10-01

- `radar.py` **bug**: Apple answers a report for a campaign with no impressions with `{"result": {}}`, no `rows` key, and
  `paged_rows` indexed it, so `radar keywords` stopped with `⚠️ 'rows'` on exactly the campaigns a new launch produces.
  An empty report is now an empty list, and `keywords` prints "No impressions in this window. N keywords loaded, bids
  $a–$b." The self-check has a campaign whose reports carry no `rows`.
- `references/apple-ads.md` §10: the Penny Bids playbook said "Zero Financial Downside" and stated the reserve-price rule
  as fact. The bid cap bounds a tap's price and the daily budget bounds the loss; whether a tap pays back is the §3c ceiling
  (about $0.10–0.12 at a $25–30-net storefront, $0.04–0.06 at $10–15). The reserve-price rule is marked a folk model next to
  the first observation (two 5,000-term campaigns, 0 impressions after about a day), and zero impressions is called a volume
  problem as often as a bid problem: read `radar keywords`, wait the five days, raise one step in one market first.

---

## v2.5.1 — the radar reads every tracked key — 2026-09-29

- `radar.py` **bug**: the basket was each market's latest `ranks.csv` date. A partial refresh (a few new keys observed on a
  later date) shrinks that to those keys, so the next `pull`, which is also step 5 of `cycle`, would have stopped recording
  about 120 tracked keys in those markets, and the first report missed a tracked head term. The basket is now every key
  ever tracked, the set the ledger counts and `ledger.py refresh` re-queries; a position comes from that key's own latest
  row, and a failed request reads "unknown (request failed)", not "beyond depth". The self-check now has a later date
  that holds one term and a failed look.
- The demand lookup and the report match by term, not by how a row was picked at pull time: a head row stored as `topic`
  counts as tracked once the term is tracked, so the ledger's Demand column and the tracked table follow the basket.
- The app's count is 7 of 728 tracked non-brand pairs inside Apple's head (v2.5.0 printed 6: it missed `video compressor`
  in the US).

---

## v2.5.0 — Apple demand radar; brand filter by whole word; no invented figures in templates — 2026-09-29

Partially closes R-10 (Apple demand source) and R-26 (per-keyword paid reporting).

- `scripts/radar.py` (`copilot.py radar pull|report|keywords`, step 5 of 6 in `cycle`): weekly Apple search
  popularity through the app's own Apple Ads account, stored in `metrics/popularity.csv` with the per-storefront cut in
  `popularity_cut.csv`, plus impression share in `impression_share.csv`. A tracked term that is not listed is *below the
  cut*, never zero; storefronts Apple lists nothing for are `no data`; a lagging week falls back once; a stored week is not
  pulled twice. `keywords` joins the keyword report to keyword text and prints how much spend sits under withheld
  (<10 impression) search terms. Config: four optional `**Apple Ads …**` labels; without profile and account it refuses.
- `ledger.py`: section C gains a **Demand** column (`head N`, `below N`, `no data`, `—`) when the radar has data. It
  informs the order and does not enter the score.
- `ledger.py` **bug**: a brand token was matched as a substring, so a short brand token dropped every generic query containing it (`pixelator` for `pixel`) from
  section C. On one real app that hid 282 of 778 tracked pairs (332 excluded, now 50). Brand tokens now match as whole words.
- `economics.py --net-per-payer … --pay-rate … --tap-to-install … [--cpt …]`: the per-tap bid ceiling the README already
  promised, with a `derived:` tag naming every input.
- `campaign_link.py` **bug class**: templates shipped unmeasured figures ("24 GB in 3 minutes", "90 % of your storage",
  "$3/mo") and claims that are false for an app with a paywall ("no subscriptions"). They are placeholders now, and the
  self-check fails on any percentage (other than an architectural 100 %), dollar amount or GB/MB figure in a template.
- Docs: `apple-ads.md` §3c (radar, per-tap ceiling, ads → ASO loop, why ad matching is not keyword-field matching),
  `state-store.md` schemas, `ugc-playbook.md` §8 photo carousels, `channel-playbooks.md` Threads build-in-public angle.
- Verified against a real app: real pull for 39 storefronts (week 2026-09-20), report, ledger with the Demand column,
  `copilot.py --self-check`, `radar.py --self-check`, `ledger.py --self-check`, `economics.py --self-check`,
  `campaign_link.py --self-check`. Not yet run on a second store.

---

## v2.4.0 — App identity and partial-run correctness — 2026-09-23

Partially closes R-12; automatic bounded retries and persistent run manifests remain open.

- `copilot.py` now requires a numeric configured App Store ID and working version instead of silently
  using another app's fallback identity. It verifies the funnel helper's literal App ID, checks support
  for `--raw-dir`, writes each pull to a unique app-scoped temporary directory, and refuses the helper's
  shared destructive default. GA4 uses only the configured property or an explicit one-off override;
  environment/state/app mappings and broad credential-file discovery are removed.
- Full cycles now return a partial/failure exit status when collection is incomplete, distinguish
  unavailable review evidence from zero reviews, treat empty GA output as unknown, and retain the full
  bounded GA output for diagnosis. ASC version/rating/review payloads are reduced to bounded summaries;
  review bodies stay out of the cycle output.
- `ledger.py` supports an explicit `--as-of` for replayable reports/drafts and rejects refresh delays
  below its local minimum. These controls improve consistency; live provider responses can still change.
- Verified against a real app with isolated before/after cycles and a same-input ledger comparison.
  The same-input report was identical; live timing was not comparable because the source export sizes differed.

---

## v2.3.0 — `refresh` stopped losing keywords silently — 2026-09-20

Closes R-12 (bounded, error-visible retries) and R-20 (per-market progress) for `ledger.py refresh`
and `rank_audit.py`. Found while running a full 725-pair basket refresh on a live app: the command
reported success every time while three separate mechanisms quietly kept part of the basket stale,
each with a clean exit code and no error line anywhere.

- **Fixed: an explicit `--keywords` list was silently sliced to a per-market query budget.**
  `rank_audit.py`'s market-weight budget exists to cap autocomplete/hint fan-out; applied to a
  caller-supplied keyword list it dropped whatever came after the cap with no message. Measured
  impact on one app's basket before the fix: 34 keyword observations across 14 markets (including
  three storefronts with a live paid campaign) would have gone unrefreshed on every single
  `refresh` run, indefinitely, while the command reported `N queries…` for the pre-slice count. An
  explicit list past the budget is no longer truncated; a still-larger hard ceiling exists and logs
  exactly which keywords it drops if one is ever hit.
- **Fixed: `refresh` never checked whether every requested keyword actually came back.**
  A clean subprocess exit was treated as a complete market. It printed the *requested* count, not
  the *returned* count, so the truncation above (and the comma bug below) had no visible symptom.
  `refresh` now diffs requested against returned per market, names every missing keyword in a `⚠
  MISSING` line the moment it happens, and the final line either states cleanly that every requested
  keyword in every requested storefront returned a response, or prints `⚠⚠ INCOMPLETE REFRESH` with
  the full per-market list — it cannot go unnoticed in normal output.
- **Fixed: a keyword containing a comma broke on the comma-joined `--keywords` CLI argument.**
  Terms like `compress photos, resize image` or `клінер: очищення пам'яті, кешу` were silently
  split into two shorter strings at the point where they crossed process boundaries, so the real
  term was never requeried — six such keywords across five storefronts (cn, hk, tw, ua, us) had sat
  stale since 2026-09-05 with no error ever logged, only found once the previous fix made the
  discrepancy visible. `rank_audit.py` gained `--keywords-file` (newline-delimited, comma-safe);
  `refresh` now writes the basket to a temp file for every subprocess call instead of joining it
  with the delimiter it is trying to preserve.
- **Added: live per-query progress inside a market batch.** A 50-90 query market at the mandatory
  ~3s Apple rate limit ran for several minutes with zero output — indistinguishable from a hang.
  `rank_audit.py` now prints one marker per completed query (`.` ok, `x` errored, a running count
  every 10) as it happens. `refresh` used to buffer the whole subprocess's stdout via
  `capture_output=True` and only show it after the market finished, defeating the point; it now
  streams the child process's output line by line while still capturing it for the failure-tail
  message on a non-zero exit.
- Verified end to end: re-ran the full 725-pair basket after each fix landed. Final state: 725/725
  pairs carry a 2026-09-20 observation, zero missing, zero truncated, self-checks green on both
  scripts.

---

## v2.2.0 — Modernized In-App & Storefront Localization Engine — 2026-09-10

- **Modernized iOS Localization Integration**: Fuses in-app String Catalog (`.xcstrings`) engineering directly into the ASO growth engine (`references/localization-playbook.md`).
- **Full CLDR Pluralization Rules Engine**: Implements strict CLDR plural category matrices across all 39 App Store Connect supported locales (1-form, standard 2-form, 4-form Slavic, 4-form West Slavic, 4-form Czech/Slovak, and 6-form Semitic).
- **Top 30 Anti-Patterns Auditing**: Intercepts AI failure patterns including missing positional format specifiers (`%1$@`), string concatenation, unlocalized accessibility, unformatted currencies/dates, and hardcoded left/right constraints.
- **Storefront Localization CLI (`scripts/localization_tool.py`)**:
  - `audit`: Instant cross-audit of in-app `.xcstrings`, Xcode `knownRegions`, App Store Connect metadata limits, and zero-waste token overlap between Title, Subtitle, and Keywords.
  - `validate-plurals`: Validates every plural key against exact language family requirements, catching missing inflection categories at compile-time.
  - `scaffold`: Scaffolds end-to-end storefront expansion files (metadata, marketing launch hypotheses, and screenshot framing snippets).

---

## v2.1.0 — In-App Product Funnel & Google Analytics 4 Telemetry — 2026-09-10

- **In-App Funnel & Velocity Telemetry**: Bridge App Store Connect storefront acquisition (impressions, product page views, downloads) with in-app product activation via Google Analytics 4 / Firebase (`scripts/pull_ga.py`).
- **Core Engagement Metrics**: Ingests `media_swiped` velocity, total swipes, unique swipers, and average swipes per user alongside `first_open`, `session_start`, `paywall_shown`, `cleanup_completed`, and `rating_prompt_requested`.
- **Downstream Monetization Reconciliation**: Reconciles top-of-funnel downloads against real in-app product usage and paywall exposure to identify drop-off before paywall presentation.

---

## v2.0.0 — Rename to ios-aso-copilot & Astro MCP Free Alternative — 2026-09-09

- **Rebranded to `ios-aso-copilot`**: Clear, indie-focused name reflecting its role as an AI Copilot for App Store Optimization & Growth.
- **Astro MCP Free Alternative**: Established as a 100% free, agent-native alternative to Astro ($108/yr), covering live App Store keyword search hints, rank audits, and competitor review velocity without background GUI app lock-in.
- **Full Anonymization**: All internal test project identifiers and App IDs purged from repo history and examples.
- **`npx skills` distribution**: Fully compatible with `npx skills add rusel95/ios-aso-copilot`.

---

- Opens every run with a deterministic hypothesis/rank/value ledger and refuses fabricated outcomes,
  stale carried ranks, request-error zeros, non-comparable deltas and unobserved draft baskets.
- Replaced predictive opportunity and ROI claims with source-labelled observations and explicit
  uncertainty; RespectASO, ASC, Apple Ads, PPO and CPP now have documented evidence boundaries.
- Added validation for the `markets` and `queries` fields required to join a rank hypothesis to its
  observations. Legacy records stay visible as malformed until their scope is verified.
- Added the open capability roadmap for ASC imports, paired history, exposure reconciliation,
  localization QA, creative tests, paid-query learning, cohorts and proceeds reconciliation.

## v0.4.0 — Market scale weighting, ASA Strike Zone, and instant JSON re-analysis — 2026-09-05

- **Storefront Market Scale Weighting**: Differentiates relative local Search Popularity (0–100 or 1–5 dots) from estimated absolute search volume. Prevents small-market traps (e.g., Ukraine where native niche terms have high relative score but tiny absolute volume) by scaling traffic potential across Tier 1, Tier 2, and Tier 3 markets.
- **ASA Strike Zone & Sweet Spot Scoring**: Dedicated scoring algorithm to identify high-ROI Apple Search Ads opportunities to push organic rank into the Top 3. Heavily rewards ranks #4–#15, weak competitor defense (<500 reviews), and open title gaps. Classifies actions: `🚀 ASA Strike Zone`, `⚡ Title Gap + ASA`, `🧪 Discovery Match`, `🛡️ Brand Defense`, and `📝 ASO First`.
- **Instant JSON Re-Analysis (`--reanalyze`)**: Enables sub-second recalculation of all scores and tactical recommendations on existing audit JSON files without querying Apple Search APIs.
- **Multi-Niche Adaptability (`--niche`)**: Built-in support for `baby` and `whitenoise` seed trees across 25 storefronts.

---

## v0.3.0 — Multi-market hypothesis concurrency & full JSON snapshot engine — 2026-09-04

- **Market concurrency rule**: Explicitly formalized that multiple market-specific hypotheses (1 per market) can run concurrently in the same app release across up to 25 regional App Store markets (regional App Stores are disjoint ecosystems that do not cross-contaminate).
- **Market query basket & snapshots**: Hypotheses now evaluate against the full market query basket (20–100 queries) rather than a single isolated keyword.
- **rank_audit.py JSON snapshots**: Automatically saves structured JSON alongside Markdown reports (`*.json`) capturing full top-200 state, competitor data, and opportunity scores for automated diffing.
- **diff_snapshots.py**: New comparison tool to compute exact before/after diffs between any two snapshots across all markets.

---

## v0.2.0 — rank_audit.py + hint expansion + npx installer — 2026-08-26

Closes roadmap items: R-01, R-02, R-03, R-04.

**rank_audit.py** — new script for full keyword rank audit with opportunity scoring.
- Market-proportional query budgets (US=90, DE=50, UA=20, …) instead of fixed 20 per market
- `--expand-from-hints` mode: uses Apple's autocomplete endpoint to generate queries from seeds
  (what users actually type, not what we guess)
- Opportunity score formula: `market_weight × volume_proxy × rank_reachability × (1 − difficulty)`
- `--self-check` flag for API connectivity validation
- Saves full Markdown report to `$STORE/reports/aso_rank_audit_YYYY-MM-DD.md`

**SKILL.md** — added rank_audit.py documentation, market-proportional budget table, and
instruction to use hint expansion rather than manual keyword lists.

**npx installer** — `bin/cli.js` enables `npx ios-marketing-ops install` to symlink the skill
into `~/.claude/skills/` or `~/.kiro/skills/` with `--kiro`/`--path` flags.

**Repository** — extracted from a local skills folder into a standalone git repo
and pushed to a public repository.
The local skills folder is now a symlink to that repo.

**Files changed:**
- `scripts/rank_audit.py` — new, 400 lines
- `SKILL.md` — rank_audit section added
- `bin/cli.js` — new npx installer
- `package.json` — new
- `README.md` — new
- `CHANGELOG.md` — new (this file)
- `ROADMAP.md` — new
- `FINDINGS.md` — new

---

## v0.1.0 — initial skill extraction — 2026-08-19

Initial extraction from production iOS app marketing operations.

**What shipped:**
- `SKILL.md` — full ASO iteration cycle: status/manual/auto modes, phase detection,
  hypothesis lifecycle, metadata fence
- `scripts/harvest_keywords.py` — Apple autocomplete hints + competitor discovery
- `scripts/economics.py` — LTV / break-even / scaling verdict
- `references/` — aso-loop.md, commands.md, provenance.md, state-store.md,
  apple-ads.md, playbooks.md
- `assets/store-template/` — seed files for marketing/ store initialization

**Context:** born out of real-world App Store ASO work (early keyword hypotheses,
multi-locale metadata pipelines, ASC metadata management).
