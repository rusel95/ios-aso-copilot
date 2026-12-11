# Commands — the `asc` / free-endpoint cookbook, and the approval fence

App: `$APP_ID` — read from `$STORE/config.md`, per repo (`references/collect.md`, *Resolve the app and the single state store*); never hardcoded here.
Two independent `asc` credential stores exist — `asc auth` for App Store Connect
(configured) and `asc ads auth` for Apple Ads (a separate account, see `references/apple-ads.md`).
Never report "asc is not set up" — that conflates the two and is simply wrong when only one is
missing.

## The approval fence

**Implements FR-020…FR-023.** FR-020 states the fence as categories — spends money, publishes,
posts under the developer's name, changes account settings. That is not enough to bind you: nothing about
the word "publishes" tells you that `asc reviews respond` does it. So the fence is the literal list
below, and this list is the authority, not the category description.

Apply the user's existing authorization across turns. Unlisted read-only or reversible local commands can proceed after checking their help; do not invent a permission gate. For external mutations outside the authorized scope, prepare the concrete artifact before asking.

**Version note.** This list was transcribed against `asc` 3.1.1 (2026-08-19). The audit host reported `asc` 5.1.0 on 2026-09-23; help was checked for the read/local commands used in that audit, but the external-write fence below has not been revalidated against 5.1.0. Before any external write, inspect that exact command's current `--help` and confirm it remains fenced. A renamed write missing from this list is not implicitly allowed.

Code enforces the first of these: `reviews respond` refuses to run without `--queue-id Qnnn` naming an entry of `marketing/queue.md` whose `**Command**` line is exactly the reply and which has an `**Approved**:` line (`--dry-run` checks it without posting). An entry written in `auto` mode (next paragraph) has no such line and is only pending: add `**Approved**:` after the user has said yes to exactly that command, not before. The line is a mark the agent can also write, so the gate stops a slip, not a decision to bypass it. The other fenced commands still rest on this list.

In `auto` mode, hitting a fenced command does **not** abort the cycle (FR-021): write it to
`marketing/queue.md` with its exact command, its plain-language effect, and its preconditions, and
continue.

### External actions require authorization within the user's requested scope

| Command | Why it is fenced |
|---|---|
| `asc metadata apply` | writes the live App Store listing |
| `asc metadata push` | same |
| `asc localizations update` | writes listing text directly |
| `asc versions update` | changes the version record |
| `asc reviews respond` | **publishes text publicly under the developer's name** |
| `asc reviews respond-batch` | same, in bulk |
| `asc reviews response delete` | removes published content |
| `asc ads campaigns create` / `update` | **spends money** |
| `asc ads ad-groups create` / `update` | spends money |
| `asc ads budget-orders create` / `update` | spends money |
| `asc ads targeting-keywords create-bulk` / `update-bulk` / `delete` / `delete-bulk` | changes what is bid on |
| `asc ads campaign-negative-keywords` / `ad-group-negative-keywords` (writes) | changes what is bid on |
| `asc ads ads create` / `update`, `asc ads creatives` (writes) | publishes ad creative |
| `asc product-pages experiments create` / `start` / `update` | changes what a share of visitors sees |
| `asc product-pages custom-pages create` / `update` | creates public pages |
| `asc app-tags update` | changes public store-page tags |
| `asc analytics request` | creates a persistent App Store Connect account resource |
| `ios-aso-copilot publish` | pushes the page to a branch GitHub Pages serves: public to whoever has the address |
| `asc screenshots` (writes), `asc video-previews` (writes) | changes public media |
| `asc subscriptions` (writes), `asc pricing` (writes) | **money and public commercial terms** |
| `asc release` (any), `asc testflight` distribution | ships |
| anything creating, submitting or cancelling a review submission | ships |

Also fenced, beyond `asc`: publishing to any social platform, posting to Reddit or Product Hunt,
sending email, buying a subscription (Astro, aso.dev, an Apple Ads budget), entering payment
details. Several of these — payment details, account credentials — the skill must never do at all,
approval or not; it drafts and the developer executes.

### Allowed unattended — reads and local-only work

| Command | Note |
|---|---|
| `asc validate` (all forms) | candidate validation; read live/candidate version states first |
| `asc metadata pull` | writes only to a local directory |
| `asc metadata plan` | **local** — computes the diff, writes a review artifact |
| `asc metadata approve` | **local** — marks a local plan approved; does not touch Apple |
| `asc metadata status` / `validate` | local |
| `asc versions list`, `asc apps`, `asc localizations list` | reads |
| `asc analytics requests` / `view` / `reports` / `instances` / `download` | reads (creating a request is fenced) |
| `asc insights weekly` / `daily` | reads |
| `asc reviews list` / `view` / `ratings` / `summarizations` | reads |
| `asc ads reports *`, `asc ads campaigns list` / `view` | reads |
| `asc subscriptions list` / `view`, `asc pricing list` | reads |
| `python3 $STORE/scripts/pull_ga.py` | in-app GA4/Firebase funnel snapshot (read-only, local credentials) |
| `python3 $SKILL_DIR/scripts/localization_tool.py` | storefront expansion audit, plural validator, and scaffolding (local only) |
| Astro MCP: `list_apps`, `get_app_keywords`, `search_rankings`, `get_app_ratings`, `extract_competitors_keywords`, `get_keyword_suggestions`, `search_app_store` | reads |
| Astro MCP: `add_app`, `add_keywords`, `set_keyword_note`, `set_keyword_tag`, `manage_tag` | writes, but to a **local personal tool** — reversible, free, affects nobody else |
| `$SKILL_DIR/scripts/harvest_keywords.py`, `$SKILL_DIR/scripts/economics.py` | local |
| iTunes Search API, `MZSearchHints` | public reads, no key |
| all writes inside `marketing/` | the state store is the skill's own |

### The asymmetry, and why it matters

`asc metadata plan` and `asc metadata approve` sound like they cross the line and don't — both are
local. `plan` diffs local canonical files against what Apple currently holds and writes a review
artifact; `approve` marks that local artifact approved. **Only `apply` and `push` transmit
anything.** This is what makes `auto` mode worth having (FR-022): a full unattended cycle can pull
live metadata, draft a complete keyword change across all four tracked locales, validate character
limits offline, compute and read back the exact diff, and queue **one line** — `apply` — for
approval. The overnight run does the hours of work; the morning decision is yes/no on a diff already
computed. A fence that stopped one step earlier would leave nothing but an unverified suggestion.

### Queue entries

Format and the precondition re-check rule: `references/state-store.md` → *Queued action*.

---

## Release readiness (US2) — reading `asc validate`

```bash
asc validate --app $APP_ID --version $VERSION --platform IOS --output table
```

Interpret this against the actual version state from `asc versions list`. A live version failing an editability check is not a prelaunch blocker. This is a CLI validation source for candidate readiness — never a hand-maintained checklist, and
never `STATE.md` when it disagrees (FR-032, live beats stored). Each finding carries three fields
that matter:

- **severity** (`error` / `warning` / `info`)
- **blocking** (boolean) — present it first if true; **never render an advisory finding as a
  blocker**, and never render a blocker as advisory
- **remediation** — a string Apple/`asc` provides. Carry it through verbatim; do not paraphrase or
  invent your own advice for a finding that already ships one

**Actor classification** — every finding is either the skill's to resolve or the developer's:

- The skill's: anything fixable through `asc metadata`/`asc versions`/similar local-then-`plan`
  workflow, once past the fence.
- The developer's: anything requiring a web-UI action the API cannot perform — accepting terms, confirming
  a publish state, App Privacy questionnaire changes, anything App Store Connect only exposes as a
  click. For developer items, say **what they will see on the screen**, not just what to do, so they can
  confirm they're looking at the right control.

**The awaiting-review case.** `WAITING_FOR_REVIEW` / `IN_REVIEW` is a **state to wait out**, not a
defect. Apple locks the version for editing while it's under review, which `asc validate` reports as
`version.state.editable` — an error by severity, zero blocking by the flag. Identify any finding that
exists *only because the version is locked* and say so explicitly rather than listing it as
outstanding work; conflating "the version is locked for review" with "there is unfinished work"
recreates exactly the stale-notes failure this feature exists to prevent (research.md §2).

Current known state (**live-tag this, don't treat it as a fact of this file** — re-check every run):
version 1.0 was `ACCEPTED` (non-editable) as of `live:asc validate@2026-08-22`, 1 error / 2 warnings
/ 1 info, 1 blocking (the non-editable-state finding — unlike the `WAITING_FOR_REVIEW` case above,
`asc validate` flagged this one as blocking). The two warnings were missing subscription promotional
images; the info was that App Privacy publish state isn't verifiable through the public API
(Developer's, web UI only). This moved from `WAITING_FOR_REVIEW` sometime between 2026-08-19 and
2026-08-22 — `STATE.md` still says the older state as of this writing; a `manual`/`auto` run will
correct it (FR-032).

---

## Free endpoints — no key, no account

Both verified working during implementation, 2026-08-19 (this session, not carried over from
research.md unverified). Use them for keyword **discovery**; neither produces a real App Store
*rank* — see `references/aso-loop.md` for why rank still needs a tracker.

### iTunes Search API — competitor discovery

Official, documented, stable for years.

```bash
curl -s "https://itunes.apple.com/search?term=compress%20photos&country=us&entity=software&limit=25"
```

JSON. Use `trackName` and `artistName` per result. For **COMPETITOR** candidates: run each seed
keyword through this per target country, and rank the apps that come back by how many *different*
seed terms surfaced them — an app appearing for many seeds is a real competitor, one appearing for
one is noise. This index is **not** the real App Store search index (research.md §4) — do not use
its ordering as a position claim.

### `MZSearchHints` — autocomplete, ordered by real search popularity

Undocumented but stable and free. **Requires the storefront header** — without it, every query
silently returns zero hints, which looks like "no suggestions" rather than "wrong request":

```bash
curl -s \
  -H "X-Apple-Store-Front: 143441-1,29" \
  -A "iTunes/12.0 (Macintosh)" \
  "https://search.itunes.apple.com/WebObjects/MZSearchHints.woa/wa/hints?clientApplication=Software&term=compress"
```

Returns a plist XML `<array>` of `<dict>` entries, each with a `term` string, in popularity order.
Storefront IDs for the four tracked markets:

| Market | Storefront header value |
|---|---|
| US | `143441-1,29` |
| GB | `143444-1,29` |
| DE | `143443-1,29` |
| UA | `143492-1,29` |

Use this for **TARGET** candidates (head terms not yet ranked for) — harvest hints from short
prefixes of the app's own vocabulary and from competitor names, not invented words. This is also the
first thing to check whenever a new hypothesis needs a supporting popularity signal and the tracker
is unavailable (`references/aso-loop.md` degradation path).

**What neither endpoint gives you**: Apple's own popularity/difficulty scores, or any rank history
predating when tracking started. That's what a paid tracker is for, contingently — see
`references/aso-loop.md`.

---

## Astro (rank tracker) — contingent, local MCP

Not purchased as of this writing (`references/apple-ads.md` and `references/aso-loop.md` both
handle its absence as a normal condition, not an error). When present: a Mac app exposing an MCP
server on `127.0.0.1:8089`. Read tools (`search_rankings`, `get_app_keywords`, etc.) and the local
list-management writes (`add_keywords`, `set_keyword_tag`, etc.) are both unattended-safe — see the
allow list above; nothing it does leaves your machine or costs money beyond the subscription itself
(which is fenced as a purchase decision, separately, once).

## Apple Ads reads

Platform API v1 reads via `asc ads` are allowed unattended when credentials are configured:
- `asc ads reports apps search-terms` (harvesting real user search queries and conversion data)
- `asc ads reports apps keywords` / `campaigns` / `ad-groups`
- `asc ads suggestions keywords find` / `suggestions target-cpas find` (native Apple ML suggestions)
- `asc ads campaigns find`, `ad-groups find`, `targeting-keywords find`, `negative-keywords find`

Mutations (creating/updating campaigns, raising budgets, adding keywords) spend money and are strictly fenced with required user approval.

## RespectASO

Read `references/respectaso.md` for the installed MCP tool groups. Access/status and non-saving queries are reads; settings changes, saved data, background AI usage and session cancellation have distinct effects. Parse embedded errors even when MCP `isError` is false.

## Campaign Link & Channel Attribution (`campaign`)

Generate collision-protected App Store campaign links with automatic Provider Token (`pt=`) injection and inspect registered external campaigns:

```bash
# List all registered external channel campaigns and proposals
ios-aso-copilot campaign --list

# Generate a campaign link for Threads with automatic Provider Token from config.md:
ios-aso-copilot campaign --campaign threads_build_in_public --channel threads

# Generate link, check anti-collision cooldowns, and scaffold a C<NNN> hypothesis:
ios-aso-copilot campaign --campaign threads_build_in_public --channel threads --scaffold-hypo --target "Threads Indie Founders"
```

---

## Unified CLI Interface (`ios-aso-copilot` / `scripts/copilot.py`)

The skill provides a full-featured, pure-Python CLI for all operations. No Node.js runtime required.

### Global Flags
- `--debug`, `-d`: Print full debug diagnostics (command payloads, exit codes, API paths) to `stderr`.
- `--info`, `-v`: Print informational progress steps to `stderr`.
- `--quiet`, `-q`: Suppress non-essential output (clean automation).
- `--json`: Output structured machine-readable JSON to `stdout` across all commands.
- `--store <path>`: Explicit path to the marketing store directory (defaults to `./marketing`).

### Primary Commands

#### 1. System & Store Info
```bash
ios-aso-copilot info [--json] [--debug]
```
Outputs complete diagnostics: App Identity (Brand, App ID, working Version), Apple Ads config (account ID, profile, genres, topic words), local store status (hypotheses, decisions, CSV metrics count), and toolchain status (`asc`, `python3`, `git`).

#### 2. Marketing & ASO Status
```bash
ios-aso-copilot status
```
Quick high-level snapshot: live ASC version states, ratings breakdown by country, and ledger status.

#### 3. Keywords & Localization Vacuums
```bash
# Audit localization vacuums (unlocalized competitor apps in non-EN storefronts)
ios-aso-copilot keywords vacuum --country pl --term "kompresor wideo"

# Autocomplete suggestions directly from Apple's hints endpoint
ios-aso-copilot keywords hints --country pl --term "czyszczenie"

# Search term popularity in storefront, per term, from the stored weekly radar (`radar pull`):
# `head N` (Apple's 1-100), `below N` (not listed: unknown, not zero), `no data`, or `—` (never pulled)
ios-aso-copilot keywords popularity --country pl --terms "kompresor,czyszczenie"

# Competitor discovery across multiple seed queries
ios-aso-copilot keywords competitors --country pl --seeds "kompresor wideo,czyszczenie telefonu"

# Deterministic validation and review export
ios-aso-copilot keywords filter --input candidates.csv --output reviewed/ --brand myapp

# One pool of every keyword the store knows, with where each came from (offline; files in `references/state-store.md`)
ios-aso-copilot keywords registry build [--as-of 2026-11-14]     # fold ranks, tracking lists, ads/, popularity, hypotheses
ios-aso-copilot keywords registry show [--limit 15] [--json]      # counts, candidates not tracked, overlaps, apostrophe twins
ios-aso-copilot keywords registry add --market pl --source google-suggest "kompresor zdjęć" "kompresor wideo"   # --source: autocomplete-hints, google-suggest or competitor-harvest
# `--record` on `keywords hints`, `keywords competitors`, `google suggest` and `harvest_keywords.py` does the same for what they found
```

#### 4. Apple Ads Management
```bash
# List campaigns with budget, status, target country
ios-aso-copilot ads campaigns [--status ENABLED] [--country PL] [--json]

# List ad groups in a campaign
ios-aso-copilot ads adgroups --campaign-id <campaign-id>

# List targeting keywords
ios-aso-copilot ads keywords --adgroup-id 2151522366

# Add exact or broad keywords with bid cap
ios-aso-copilot ads add-keywords --adgroup-id 2151522366 --terms "kompresja mp4,zmniejsz wideo" --bid 0.30

# Pause or resume campaign
ios-aso-copilot ads pause --campaign-id <campaign-id>
ios-aso-copilot ads resume --campaign-id <campaign-id>
```

#### 5. Channel Campaigns & Multi-Layer Attribution
```bash
# List all registered external campaigns and channel proposals
ios-aso-copilot campaign --list

# Generate App Store campaign link with auto-detected Provider Token (pt=) and media type (mt=8):
ios-aso-copilot campaign --campaign threads_build_in_public --channel threads

# Generate tracked link, check anti-collision cooldowns, and scaffold a C<NNN> hypothesis:
ios-aso-copilot campaign --campaign threads_build_in_public --channel threads --scaffold-hypo --target "Threads Indie Founders"
```

**Attribution Architecture**:
1. **Apple Search Ads (Paid Store Ads)**: App enables `Purchases.shared.attribution.enableAdServicesAttributionTokenCollection()`. RevenueCat automatically contacts Apple AdServices and stamps customer profiles with `attribution_campaign` and `attribution_keyword`. Inspect via `rc charts show actives --segment attribution_campaign`.
2. **External Traffic & Social (Threads, Reddit, Web)**: Tracked via Apple App Store Campaign links (`?pt=<PROVIDER_TOKEN>&ct=<CAMPAIGN_TOKEN>&mt=8`). Auto-injects `**Provider Token**` from `marketing/config.md`. Inspect downloads, paying users, and proceeds in **App Store Connect → App Analytics → Sources → Campaigns**.

#### 5. Data Cycles, RevenueCat Cashflow & Telemetry
```bash
ios-aso-copilot collect [--ranks] [--jobs N] [--skip-pull] [--skip-ga] [--skip-rc]  # The collection pass (also spelled `cycle`): every source side by side; --ranks adds the full rank sweep
ios-aso-copilot export [--as-of YYYY-MM-DD] [--check]        # Store → data/ and STATE.md (offline)
ios-aso-copilot build [--out DIR]                            # data/ → index.html (offline)
ios-aso-copilot check                                        # Look through data/ for what must not be published
ios-aso-copilot due [--as-of YYYY-MM-DD]                     # What is due, by name, then the rank reads live hypotheses still need
ios-aso-copilot propose [--limit N] [--basket K]             # Generate the next rank hypotheses: free storefronts by money at stake
ios-aso-copilot publish [--dry-run] [--branch gh-pages]      # ACTION: push the built page to the branch GitHub Pages serves
ios-aso-copilot rc [--start YYYY-MM-DD] [--export] [--json]  # Live RevenueCat 3-tier revenue + Apple Ads Cashflow/ROAS (alias: cashflow)
ios-aso-copilot funnel [--pull]                              # ASC Funnel metrics
ios-aso-copilot reviews ratings                              # Customer reviews & ratings
ios-aso-copilot ga --days 14                                 # In-app GA4 telemetry
ios-aso-copilot telemetry [--days 30]                        # BigQuery in-app telemetry (funnel, retention, engine, paywall)
ios-aso-copilot radar report                                 # Apple search popularity & impression share
ios-aso-copilot ledger report [--all]                        # Hypotheses & keyword ledger; --all lists the judged ones too
```

#### 6. Google Search Intelligence (SEO → ASO Bridge)
See `references/google-search-intelligence.md` for complete playbooks and mathematical normalization rules.
```bash
# 1. Compare relative search interest volume across keywords in a country (0-100 index)
ios-aso-copilot google trends "compress video" "shrink video" --country US
# Discover rising/breakout queries (+80%, +160%, Breakout)
ios-aso-copilot google trends "compress video" --country US --related
# Regional interest breakdown (oblasts/states)
ios-aso-copilot google trends "compress video" "shrink video" --country US --geo

# 2. Live Google Autocomplete suggestions across storefronts and languages
ios-aso-copilot google suggest "compress video" --country US --lang en
# Deep multi-angle intent matrix (platforms, size limits, quality friction, devices, questions)
ios-aso-copilot google suggest "compress video" --country US --lang en --matrix
ios-aso-copilot google suggest "compress video" --country US --lang en --matrix

# 3. Multi-term batch against one anchor (an ORDER; put the anchor mid-list, the tool warns when its index is under 8)
ios-aso-copilot google batch \
  --anchor "<a mid-volume term>" \
  --terms "term one,term two,term three" \
  --country US

# 4. The App Store side of the same question: what Apple completes (empty list = no App Store evidence)
ios-aso-copilot keywords hints --term "<full term>" --country us
```
Google is web search, not the App Store. It can pick between two synonyms and show how people phrase a problem, and it is read
AFTER the Apple side (`keywords hints`, rank reads, Ads delivery). Rules and a worked table: `references/google-search-intelligence.md`.
1. **Synonyms**: compare candidates with `google trends` / `batch` (a mid-volume anchor), then confirm each one in Apple's autocomplete
   before it takes a title, subtitle or keyword slot. No field-weight numbers: Apple publishes none.
2. **Situations people describe** (`для телеграм`, `до 10 мб`): ideas for copy and Exact seeds; never a feature the app lacks, never
   another app's name in the keyword field (Guideline 2.3.7).
3. **Product-page copy for Google** describes real features only.
4. **`batch` is an order, not a size** when the anchor's index is low; it prints `n/a` instead of a number it cannot support.
#### 7. App Store Category Charts
```bash
# Check ranking in primary categories (Utilities, Photo & Video) in Ukraine (default)
ios-aso-copilot charts

# Check specific storefront and category with custom depth
ios-aso-copilot charts --country ua --genre utilities --limit 100

# Multi-country or multi-genre check with JSON output
ios-aso-copilot charts --country ua,pl,us --genre utilities,photo_video --json

# Top Paid or Top Grossing charts
ios-aso-copilot charts --country ua --genre utilities --chart-type top-paid
```
Queries Apple's official, open iTunes RSS feed directly. Discovers real-time category standings (Top Free, Top Paid, Top Grossing) across storefronts without authentication. Returns the exact rank and neighboring apps if in Top 100, or the threshold cut-off app.

## Bundled scripts

Run only the needed script. Check its `--help` for the supported flags; not every script is dependency-free
or has `--self-check`. Provider pulls need the app's configured credentials and may require the project
virtual environment. Do not install packages or credentials as part of a status check.

- `copilot.py`: CLI for live status reads, review/funnel/GA commands, the consolidated collection pass (`collect`, also `cycle`), and the offline `export`, `build`, `check` and `due`; see the route table in `references/collect.md` for scope and side effects.
- `localization_tool.py`: audits storefront coverage across in-app String Catalogs (.xcstrings), metadata, and Xcode knownRegions; validates CLDR plural rules; scaffolds new market expansion packages.
- `ledger.py`: the run-opening report above; `ingest` appends a snapshot to `metrics/ranks.csv` and
  refuses any position deeper than the result list that query returned — a value carried over from an
  older snapshot is not an observation.
- `ledger.py draft`: the scaffolding above, written to `hypotheses/<id>-<market>-<first query>.md`; refuses an unmeasurable basket, warns on collisions.
- `ledger.py refresh`: re-queries the tracked basket per storefront and ingests each as it finishes (exit 3
  if incomplete); `--failed-only` retries keys whose latest request status is `error`. Every command reports the store rows it could
  not use, not just `report`.
- `funnel_visualizer.py`: observed counts with explicit absence; no automatic health or cash estimate.
- `rank_audit.py`: iTunes discovery snapshots, exact bundle identity and per-query error status.
  Supply `--bundle`, `--niche` and target `--markets`; existing seed profiles are examples, not app identity.
- `diff_snapshots.py`: comparable JSON query pairs only; legacy missing provenance blocks numeric claims.
- `harvest_keywords.py`: autocomplete candidates and visible competitor metadata; no measured volume.
- `ads_keywords.py`: local validation/export of model-reviewed Exact phrases; protects seeds, normalizes and deduplicates
  deterministically, rejects brand tokens, labels word-order families, keeps accepted/rejected CSV with reasons.
  It neither certifies native fluency nor uploads anything.
- `economics.py`: explicit sensitivity scenario, not a forecast or an instruction to increase spending.
- `campaign_link.py`: local campaign links and channel ledger; a generated URL is not a published campaign.

Initialize a missing store only when authorized: copy missing files from `assets/store-template/`
without overwriting existing content. Fill in the app's identity before running app-specific commands.
