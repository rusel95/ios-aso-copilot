# In-App Product Telemetry via BigQuery (Firebase / GA4 Raw Events)

Use `python3 scripts/copilot.py telemetry --store "$STORE" [--days N] [--export-md]`.

BigQuery exports raw, unaggregated, row-level Firebase / GA4 event streams (`analytics_<propertyId>.events_*`).
Unlike App Store Connect (which only tracks impressions and downloads) and the GA4 Data API (which suffers from
sampling, strict API quotas, and fixed dimensions), BigQuery provides complete visibility into in-app behavior,
core feature utility, retention decay, and monetization mechanisms.

## The 4 Telemetry Pillars

### 1. Activation & Conversion Funnel
A true ordered sequence of user milestones from download to purchase:
- `first_open` (100% baseline)
- `photo_access_gate_shown` → `photo_access_granted` (Permission gate drop-off)
- `cold_scan_finished` (Library analysis completion)
- Core interaction: `media_swiped` (User actively engaged with the core mechanic)
- Value delivery: `cleanup_completed` / `compression_completed`
- Monetization: `paywall_shown` → `purchase_started` → `purchase_finished` (`result = 'purchased'`)

### 2. Core Feature Value Engine
Measures whether the app is delivering its core promise and how much tangible utility is produced:
- **Compression Efficiency**: `compression_initiated` vs `compression_completed` vs `compression_failed` by `media_type` (`video`, `live_photo`, `image`).
- **Storage Volume Saved**: `bytes_saved` aggregated into Total GB saved and Average MB saved per item.
- **Swipe & Triage Depth**: Total swipes, average swipes per active user, and review confirmations.

### 3. Retention & Churn Dynamics
- **Cohort Day-N Retention**: True D1, D3, D7, D14, and D30 return rates based on active user engagement.
- **Activity Depth Spectrum**: Breakdown of user lifespan (1 day only, 2 days, 3-5 days, 6-10 days, 11+ days).
- For utility and cleaner apps, an 80%+ 1-day concentration is standard; retention is driven by re-engagement triggers (e.g. notifications when camera roll accumulates new media) rather than natural daily habit.

### 4. Paywall & Monetization Entry Points
Breakdown of paywall performance by trigger context (`entry` parameter):
- `onboarding`: First-session paywall during onboarding.
- `hard`: Paywall triggered by hitting a free-tier usage limit.
- `settings`: Intent-driven paywall opened via user navigation in settings.
- `soft`: Dismissible optional paywalls.
Calculates unique paywall viewers, purchase attempts, completed buyers, and true CVR by entry point.

### 5. Acquisition source (stored by week as `acquisition.*`)
Who the new people are, split into **Apple Ads** and **organic**. Firebase writes a `firebase_campaign` event from Apple's
AdServices token for an ad install; a person without one is organic (search, Browse, another app, the website, a
friend). It is stored with the in-app weeks in `telemetry.csv`, for each of `apple_ads` and `organic`: `<src>_users`,
`<src>_trials` (`trial_reminder_scheduled`), `<src>_purchased` (`purchase_finished`, `result = 'purchased'`),
`<src>_user_share` (of everyone new that week) and `<src>_purchased_share` (of that source's own people).
- A person is counted in the week of their first open; the attribution event is read two days past the week because
  it can land the day after. A trial or a purchase counts only until the week's end, so a late converter is not in the
  row: read the shares as a floor and a trend, never as lifetime conversion. The funnel, engine and monetization rows of a closed week are stored once; the acquisition rows can be added to it
  later (see the last point).
- TestFlight (`install_source = manual_install`) and App Review look-alikes (under a second of use and never reached the
  app) are left out, as the project's funnel script does. `**Firebase Bundle ID**` in `config.md` limits the read to the
  app when the property holds several (see Configuration below).
- Only people whose telemetry is on and who run a real-device release build are in Firebase. Compare the source totals
  with Apple Ads' own installs before trusting the split (about 92% on the first read of one app).
- Firebase and RevenueCat share no user id, so revenue by source is an estimate (crossing countries), not a join. Say so.
- Only a `firebase_campaign` event with source `Apple` and medium `search` marks an ad install (Google documents Apple
  Search Ad installs that way); a tagged universal link, or a campaign on any other event, stays organic.
- The week's other rows are stored on the first pass after it closes. The acquisition rows wait until the event tables
  hold the two days past the week. On a Monday pass that is never the week that just closed, so its acquisition rows
  come with the next Monday's pass, a week after its in-app rows. A week stored before that, or before this
  section existed, gets this section alone on the next pass that finds it settled. A week with no new people that
  qualify is stored as zeros, so it is not asked for again.

## Configuration & Safety

In `$STORE/config.md`, ensure the following are declared:
```markdown
**Firebase Project ID**: <gcp-project-id>
**GA4 Property ID**: <numeric-property-id>
**Firebase Bundle ID**: <app bundle id>
```
`Firebase Bundle ID` is optional. Put only the identifier after the colon, nothing else on the line. Left blank, as the
`<app bundle id>` template, or `TODO`, it means every app in the property; anything else that is not a bare identifier
stops the weekly run with a message. Set, it limits every weekly in-app count (funnel, compression, monetization and
acquisition), so the rows of one week describe one app.
Rows already stored are not rewritten when the id is added later: for a property with several apps, delete the weeks
from `metrics/telemetry.csv` and collect again so every row of a week is of the same app.
A bundle id that matches no app in the property stores zeros, and a stored week is not asked for again: if every week
reads zero, check the id against `app_info.id` in the events tables, then delete those weeks and collect again.

When executing BigQuery queries via CLI or scripts, mandatory attribution must always be applied:
- Environment variable: `CLOUDSDK_METRICS_ENVIRONMENT="... datacloud.antigravity"`
- CLI label flag: `--label datacloud:antigravity`
