#!/usr/bin/env python3
"""Pull in-depth product telemetry and cohort analytics directly from BigQuery (Firebase / GA4 raw events).

Pillars analyzed:
1. Full Activation & Conversion Funnel (first_open -> permissions -> scan -> core actions -> paywall -> purchase)
2. Core Feature Value Engine (Compression performance by media type, GB saved, cleanup volume)
3. Retention & Cohort Dynamics (D1/D3/D7/D14/D30 retention curves, active days frequency)
4. Monetization Breakdown (Paywall entries, purchase rates, cancellation reasons)
5. Acquisition source (new people by Apple Ads vs organic, and how many of each started a trial or bought)

Usage:
  python3 pull_bigquery_telemetry.py --store /path/to/marketing [--days 30] [--export-md]
"""

import argparse
import datetime as dt
import functools
import json
import os
from pathlib import Path
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aso.dashboard.weeks import closed, monday  # noqa: E402
from aso.store import append_changed, read_csv  # noqa: E402

TELEMETRY_COLS = ["week_start", "section", "metric", "numerator", "denominator", "source", "captured"]


def parse_config(store_dir: Path):
    config_file = store_dir / "config.md"
    if not config_file.exists():
        raise FileNotFoundError(f"config.md not found in {store_dir}")

    config = {}
    with open(config_file, "r", encoding="utf-8") as f:
        for line in f:
            match = re.match(r"\*\*([^*]+)\*\*:\s*(.*)", line.strip())
            if match:
                key, val = match.group(1).strip(), match.group(2).strip()
                config[key] = val
    return config


def run_bq_query(project_id: str, query: str):
    env = dict(os.environ)
    curr_env = env.get("CLOUDSDK_METRICS_ENVIRONMENT", "")
    env["CLOUDSDK_METRICS_ENVIRONMENT"] = f"{curr_env} datacloud.antigravity".strip()

    cmd = [
        "bq", "query",
        "--use_legacy_sql=false",
        "--format=json",
        "--label", "datacloud:antigravity",
        "--project_id", project_id,
        query
    ]

    res = subprocess.run(cmd, capture_output=True, text=True, env=env)
    if res.returncode != 0:
        raise RuntimeError(f"BigQuery query failed (exit {res.returncode}):\n{res.stderr}\nQuery was:\n{query}")

    try:
        return json.loads(res.stdout) if res.stdout.strip() else []
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Failed to parse BigQuery JSON output: {res.stdout}") from exc


def retention_and_activity(project_id: str, dataset_id: str, overview: dict):
    """Retention curves and active-day buckets, over all time."""
    # 4. Retention & Frequency
    max_d = overview.get("max_date", "20261025")
    retention_sql = f"""
    WITH user_first_day AS (
      SELECT
        user_pseudo_id,
        MIN(PARSE_DATE("%Y%m%d", _TABLE_SUFFIX)) as first_date
      FROM `{project_id}.{dataset_id}.events_*`
      GROUP BY user_pseudo_id
    ),
    user_activity_days AS (
      SELECT DISTINCT
        user_pseudo_id,
        PARSE_DATE("%Y%m%d", _TABLE_SUFFIX) as activity_date
      FROM `{project_id}.{dataset_id}.events_*`
      WHERE event_name IN ("user_engagement", "session_start", "media_swiped", "compression_completed", "cleanup_completed")
    ),
    retention_raw AS (
      SELECT
        u.user_pseudo_id,
        u.first_date,
        DATE_DIFF(a.activity_date, u.first_date, DAY) as day_diff
      FROM user_first_day u
      JOIN user_activity_days a ON u.user_pseudo_id = a.user_pseudo_id
    )
    SELECT
      COUNT(DISTINCT user_pseudo_id) as total_users,
      COUNT(DISTINCT IF(day_diff = 0, user_pseudo_id, NULL)) as d0_users,
      COUNT(DISTINCT IF(day_diff = 1, user_pseudo_id, NULL)) as d1_users,
      ROUND(SAFE_DIVIDE(COUNT(DISTINCT IF(day_diff = 1, user_pseudo_id, NULL)), COUNT(DISTINCT IF(day_diff = 0 AND DATE_DIFF(PARSE_DATE("%Y%m%d", "{max_d}"), first_date, DAY) >= 1, user_pseudo_id, NULL))) * 100, 1) as d1_pct,
      COUNT(DISTINCT IF(day_diff = 3, user_pseudo_id, NULL)) as d3_users,
      ROUND(SAFE_DIVIDE(COUNT(DISTINCT IF(day_diff = 3, user_pseudo_id, NULL)), COUNT(DISTINCT IF(day_diff = 0 AND DATE_DIFF(PARSE_DATE("%Y%m%d", "{max_d}"), first_date, DAY) >= 3, user_pseudo_id, NULL))) * 100, 1) as d3_pct,
      COUNT(DISTINCT IF(day_diff = 7, user_pseudo_id, NULL)) as d7_users,
      ROUND(SAFE_DIVIDE(COUNT(DISTINCT IF(day_diff = 7, user_pseudo_id, NULL)), COUNT(DISTINCT IF(day_diff = 0 AND DATE_DIFF(PARSE_DATE("%Y%m%d", "{max_d}"), first_date, DAY) >= 7, user_pseudo_id, NULL))) * 100, 1) as d7_pct,
      COUNT(DISTINCT IF(day_diff = 14, user_pseudo_id, NULL)) as d14_users,
      ROUND(SAFE_DIVIDE(COUNT(DISTINCT IF(day_diff = 14, user_pseudo_id, NULL)), COUNT(DISTINCT IF(day_diff = 0 AND DATE_DIFF(PARSE_DATE("%Y%m%d", "{max_d}"), first_date, DAY) >= 14, user_pseudo_id, NULL))) * 100, 1) as d14_pct,
      COUNT(DISTINCT IF(day_diff = 30, user_pseudo_id, NULL)) as d30_users,
      ROUND(SAFE_DIVIDE(COUNT(DISTINCT IF(day_diff = 30, user_pseudo_id, NULL)), COUNT(DISTINCT IF(day_diff = 0 AND DATE_DIFF(PARSE_DATE("%Y%m%d", "{max_d}"), first_date, DAY) >= 30, user_pseudo_id, NULL))) * 100, 1) as d30_pct
    FROM retention_raw
    """
    retention_data = run_bq_query(project_id, retention_sql)
    retention = retention_data[0] if retention_data else {}

    # Active days distribution
    activity_sql = f"""
    WITH active_days AS (
      SELECT
        user_pseudo_id,
        COUNT(DISTINCT _TABLE_SUFFIX) as days_active
      FROM `{project_id}.{dataset_id}.events_*`
      GROUP BY user_pseudo_id
    )
    SELECT
      CASE
        WHEN days_active = 1 THEN "1 day only"
        WHEN days_active = 2 THEN "2 days"
        WHEN days_active BETWEEN 3 AND 5 THEN "3-5 days"
        WHEN days_active BETWEEN 6 AND 10 THEN "6-10 days"
        ELSE "11+ days"
      END as activity_bucket,
      COUNT(1) as users,
      ROUND(COUNT(1) * 100.0 / SUM(COUNT(1)) OVER(), 1) as pct
    FROM active_days
    GROUP BY activity_bucket, CASE
        WHEN days_active = 1 THEN 1
        WHEN days_active = 2 THEN 2
        WHEN days_active BETWEEN 3 AND 5 THEN 3
        WHEN days_active BETWEEN 6 AND 10 THEN 4
        ELSE 5
      END
    ORDER BY 1
    """
    activity_data = run_bq_query(project_id, activity_sql)
    return retention, activity_data


def app_condition(bundle) -> str:
    """The condition that keeps one app's events when a Firebase property holds several; "" for no app. The id is
    written into the query, so anything but an identifier is refused."""
    if not bundle:
        return ""
    if not re.fullmatch(r"[A-Za-z0-9._-]+", bundle):
        raise ValueError(f"the bundle id {bundle!r} is not an identifier")
    return f"app_info.id = '{bundle}'"


def bundle_id(value):
    """The app bundle id `config.md` names, or None when the line is blank, still exactly the template's `<app bundle id>`, or
    `TODO`. Anything else must be an identifier (backticks around it are allowed)."""
    text = (value or "").strip().strip("`").strip()
    if not text or text.upper() in ("TODO", "<APP BUNDLE ID>"):
        return None
    app_condition(text)
    return text


def date_clause(days: int = 0, start=None, end=None, bundle=None) -> str:
    """The WHERE clause that bounds the daily event tables: one period by its own two days, which gives the same
    answer whenever it is asked, or the last `days` days counted back from the day of the query; with `bundle`, one
    app's events only."""
    conditions = []
    if start and end:
        conditions.append(f'_TABLE_SUFFIX BETWEEN "{start:%Y%m%d}" AND "{end:%Y%m%d}"')
    elif days > 0:
        conditions.append(f'_TABLE_SUFFIX >= FORMAT_DATE("%Y%m%d", DATE_SUB(CURRENT_DATE(), INTERVAL {days} DAY))')
    if bundle:
        conditions.append(app_condition(bundle))
    return "WHERE " + " AND ".join(conditions) if conditions else ""


ACQUISITION_SOURCES = ("apple_ads", "organic")


def acquisition_by_source(project_id: str, dataset_id: str, start: dt.date, end: dt.date, bundle=None) -> list:
    """The people whose first open fell in [start, end], counted by where they came from. For an ad install Firebase
    writes a `firebase_campaign` event from Apple's AdServices token; everyone else is organic (search, Browse, other
    apps, the website, a friend). Two days past the week are read for that event, because it can land the day after
    the first open (only a `firebase_campaign` event with source `Apple` and medium `search` counts, which is how
    Google documents an Apple Search Ad install; a tagged universal link carries other values and stays organic);
    trials and purchases count to the week's end. TestFlight installs and App Review look-alikes
    (under a second of use, never reached the app) are left out, as pull_funnel.py does. [{src, users, trials, purchased}]."""
    only_app = f"AND {app_condition(bundle)}" if bundle else ""
    sql = f"""
    WITH e AS (
      SELECT DISTINCT user_pseudo_id u, event_name n, event_timestamp ts, PARSE_DATE('%Y%m%d', event_date) d, app_info.install_source isrc,
        (SELECT value.int_value FROM UNNEST(event_params) WHERE key = 'engagement_time_msec') eng,
        (SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'source') camp_source,
        (SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'medium') camp_medium,
        (SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'result') res
      FROM `{project_id}.{dataset_id}.events_*`
      WHERE _TABLE_SUFFIX BETWEEN '{start:%Y%m%d}' AND '{end + dt.timedelta(days=2):%Y%m%d}' {only_app}
    ), people AS (
      SELECT u, IF(IFNULL(LOGICAL_OR(n = 'firebase_campaign' AND LOWER(camp_source) = 'apple' AND LOWER(camp_medium) = 'search'), FALSE),
        'apple_ads', 'organic') src,
        IFNULL(LOGICAL_OR(isrc = 'manual_install'), FALSE) testflight,
        SUM(IF(d <= DATE '{end}', IFNULL(eng, 0), 0)) / 1000 engaged_s,
        COUNTIF(d <= DATE '{end}' AND n IN ('photo_access_granted', 'photo_access_limited', 'control_tapped', 'media_swiped')) > 0 reached,
        COUNTIF(d <= DATE '{end}' AND n = 'purchase_finished' AND res = 'purchased') > 0 purchased,
        COUNTIF(d <= DATE '{end}' AND n = 'trial_reminder_scheduled') > 0 trial
      FROM e
      WHERE u IN (SELECT u FROM e WHERE n = 'first_open' AND d BETWEEN DATE '{start}' AND DATE '{end}')
      GROUP BY u
    )
    SELECT src, COUNT(*) users, COUNTIF(trial) trials, COUNTIF(purchased) purchased
    FROM people WHERE NOT testflight AND NOT (engaged_s < 1 AND NOT reached) GROUP BY src
    """
    return run_bq_query(project_id, sql)


def analyze_telemetry(project_id: str, dataset_id: str, days: int = 0, start=None, end=None, bundle=None):
    """Funnel, engine and monetization counts for a window. With `start` and `end` it is one period, asked without
    the retention and activity queries, which look across all time and are not stored by week. With `bundle` every
    weekly count is of that one app; the all-time retention and activity queries do not take it."""
    date_filter = date_clause(days, start, end, bundle)
    weekly = bool(start and end)

    # 1. Overview
    overview_sql = f"""
    SELECT
      MIN(_TABLE_SUFFIX) as min_date,
      MAX(_TABLE_SUFFIX) as max_date,
      COUNT(DISTINCT _TABLE_SUFFIX) as total_days,
      COUNT(1) as total_events,
      COUNT(DISTINCT user_pseudo_id) as total_users
    FROM `{project_id}.{dataset_id}.events_*`
    {date_filter}
    """
    overview_data = run_bq_query(project_id, overview_sql)
    overview = overview_data[0] if overview_data else {}

    # 2. Funnel Milestones
    funnel_sql = f"""
    WITH user_events AS (
      SELECT
        user_pseudo_id,
        LOGICAL_OR(event_name = "first_open") as has_first_open,
        LOGICAL_OR(event_name = "photo_access_gate_shown") as has_gate_shown,
        LOGICAL_OR(event_name = "photo_access_granted") as has_photo_granted,
        LOGICAL_OR(event_name = "photo_access_limited") as has_photo_limited,
        LOGICAL_OR(event_name = "photo_access_denied") as has_photo_denied,
        LOGICAL_OR(event_name = "cold_scan_finished") as has_cold_scan,
        LOGICAL_OR(event_name = "onboarding_completed") as has_onboarding_completed,
        LOGICAL_OR(event_name = "media_swiped") as has_media_swiped,
        LOGICAL_OR(event_name = "cleanup_completed") as has_cleanup_completed,
        LOGICAL_OR(event_name = "paywall_shown") as has_paywall_shown,
        LOGICAL_OR(event_name = "paywall_plan_selected") as has_plan_selected,
        LOGICAL_OR(event_name = "purchase_started") as has_purchase_started,
        LOGICAL_OR(event_name = "purchase_finished" AND (SELECT value.string_value FROM UNNEST(event_params) WHERE key = "result") = "purchased") as has_purchased
      FROM `{project_id}.{dataset_id}.events_*`
      {date_filter}
      GROUP BY user_pseudo_id
    )
    SELECT
      COUNT(1) as total_users,
      COUNTIF(has_first_open) as step1_first_open,
      COUNTIF(has_gate_shown) as step2_gate_shown,
      COUNTIF(has_photo_granted) as step3_photo_granted,
      COUNTIF(has_photo_limited) as step3_photo_limited,
      COUNTIF(has_photo_denied) as step3_photo_denied,
      COUNTIF(has_cold_scan) as step4_cold_scan,
      COUNTIF(has_media_swiped) as step5_media_swiped,
      COUNTIF(has_cleanup_completed) as step6_cleanup_completed,
      COUNTIF(has_paywall_shown) as step7_paywall_shown,
      COUNTIF(has_plan_selected) as step8_plan_selected,
      COUNTIF(has_purchase_started) as step9_purchase_started,
      COUNTIF(has_purchased) as step10_purchased
    FROM user_events
    """
    funnel_data = run_bq_query(project_id, funnel_sql)
    funnel = funnel_data[0] if funnel_data else {}

    # 3. Compression Core Engine
    compression_sql = f"""
    SELECT
      COALESCE((SELECT value.string_value FROM UNNEST(event_params) WHERE key = "media_type"), "unknown") as media_type,
      COUNTIF(event_name = "compression_initiated") as initiated,
      COUNTIF(event_name = "compression_completed") as completed,
      COUNTIF(event_name = "compression_failed") as failed,
      SAFE_DIVIDE(COUNTIF(event_name = "compression_completed"), COUNTIF(event_name = "compression_initiated")) * 100 as completion_rate,
      COUNT(DISTINCT IF(event_name = "compression_initiated", user_pseudo_id, NULL)) as users_initiated,
      COUNT(DISTINCT IF(event_name = "compression_completed", user_pseudo_id, NULL)) as users_completed,
      ROUND(SUM(IF(event_name = "compression_completed", (SELECT COALESCE(value.int_value, CAST(value.string_value AS INT64), CAST(value.double_value AS INT64)) FROM UNNEST(event_params) WHERE key = "bytes_saved"), 0)) / 1024 / 1024 / 1024, 2) as total_gb_saved,
      ROUND(AVG(IF(event_name = "compression_completed", (SELECT COALESCE(value.int_value, CAST(value.string_value AS INT64), CAST(value.double_value AS INT64)) FROM UNNEST(event_params) WHERE key = "bytes_saved"), NULL)) / 1024 / 1024, 2) as avg_mb_saved
    FROM `{project_id}.{dataset_id}.events_*`
    WHERE event_name IN ("compression_initiated", "compression_completed", "compression_failed")
    {("AND " + date_filter[6:]) if date_filter else ""}
    GROUP BY media_type
    ORDER BY initiated DESC
    """
    compression_data = run_bq_query(project_id, compression_sql)

    retention, activity_data = ({}, []) if weekly else retention_and_activity(project_id, dataset_id, overview)

    # 5. Monetization by Entry Point
    monetization_sql = f"""
    SELECT
      COALESCE((SELECT value.string_value FROM UNNEST(event_params) WHERE key = "entry"), "unspecified") as entry_point,
      COUNTIF(event_name = "paywall_shown") as paywall_views,
      COUNT(DISTINCT IF(event_name = "paywall_shown", user_pseudo_id, NULL)) as paywall_users,
      COUNTIF(event_name = "purchase_started") as purchase_attempts,
      COUNTIF(event_name = "purchase_finished" AND (SELECT value.string_value FROM UNNEST(event_params) WHERE key = "result") = "purchased") as purchases_completed,
      COUNT(DISTINCT IF(event_name = "purchase_finished" AND (SELECT value.string_value FROM UNNEST(event_params) WHERE key = "result") = "purchased", user_pseudo_id, NULL)) as buyers,
      ROUND(SAFE_DIVIDE(COUNT(DISTINCT IF(event_name = "purchase_finished" AND (SELECT value.string_value FROM UNNEST(event_params) WHERE key = "result") = "purchased", user_pseudo_id, NULL)), COUNT(DISTINCT IF(event_name = "paywall_shown", user_pseudo_id, NULL))) * 100, 1) as cvr_pct
    FROM `{project_id}.{dataset_id}.events_*`
    WHERE event_name IN ("paywall_shown", "purchase_started", "purchase_finished")
    {("AND " + date_filter[6:]) if date_filter else ""}
    GROUP BY entry_point
    ORDER BY paywall_views DESC
    """
    monetization_data = run_bq_query(project_id, monetization_sql)

    result = {
        "overview": overview,
        "funnel": funnel,
        "compression": compression_data,
        "retention": retention,
        "activity": activity_data,
        "monetization": monetization_data
    }
    return result


def slug(text) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(text).lower()).strip("_") or "unknown"


def as_number(value):
    """A count as `bq --format=json` gives it, which is as text; None for nothing."""
    if value is None or value == "":
        return None
    number = float(value)
    return int(number) if number.is_integer() else number


def telemetry_rows(data: dict, week_start: dt.date, captured: str) -> list:
    """One row per number of a week's funnel, engine and monetization answers. A share is stored as its two totals,
    numerator and denominator, never as a percentage; a number the query did not give is no row, not a zero."""
    rows = []

    def add(section, metric, numerator, denominator=""):
        if numerator is not None and denominator is not None:
            rows.append({"week_start": week_start.isoformat(), "section": section, "metric": metric, "numerator": numerator,
                         "denominator": denominator, "source": "bigquery", "captured": captured})

    funnel = data.get("funnel") or {}
    add("funnel", "users", as_number(funnel.get("total_users")))
    steps = sorted((k for k in funnel if re.match(r"step\d+_", k)), key=lambda k: (int(re.match(r"step(\d+)_", k).group(1)), k))
    for key in steps:
        add("funnel", re.sub(r"^step\d+_", "", key), as_number(funnel[key]))
    for media in data.get("compression") or []:
        name = slug(media.get("media_type"))
        for count in ("initiated", "completed", "failed"):
            add("compression", f"{name}_{count}", as_number(media.get(count)))
        add("compression", f"{name}_completed_share", as_number(media.get("completed")), as_number(media.get("initiated")))
        add("compression", f"{name}_gb_saved", as_number(media.get("total_gb_saved")))
    for entry in data.get("monetization") or []:
        name = slug(entry.get("entry_point"))
        for count in ("paywall_views", "paywall_users", "purchase_attempts", "purchases_completed", "buyers"):
            add("monetization", f"{name}_{count}", as_number(entry.get(count)))
        add("monetization", f"{name}_buyers_share", as_number(entry.get("buyers")), as_number(entry.get("paywall_users")))
    answered = data.get("acquisition") is not None          # [] is an answer too: a week nobody new came in is a week of zeros
    people = {slug(r.get("src")): r for r in data.get("acquisition") or []}
    total = sum(as_number(r.get("users")) or 0 for r in people.values())
    for name in ACQUISITION_SOURCES if answered else ():    # the query answered, so a source nobody came from is a zero
        users, trials, bought = (as_number(people.get(name, {}).get(k)) or 0 for k in ("users", "trials", "purchased"))
        add("acquisition", f"{name}_users", users)
        add("acquisition", f"{name}_trials", trials)
        add("acquisition", f"{name}_purchased", bought)
        add("acquisition", f"{name}_user_share", users, total)
        add("acquisition", f"{name}_purchased_share", bought, users)
    return rows


def append_week(path: Path, rows: list) -> int:
    return append_changed(path, TELEMETRY_COLS, rows, ("week_start", "section", "metric"))


def table_days(project_id: str, dataset_id: str, query=None) -> tuple:
    """(first, last) day the dataset holds a daily events table for, or (None, None). A read of table names only."""
    rows = (query or run_bq_query)(project_id, (
        f"SELECT MIN(table_id) AS first, MAX(table_id) AS last FROM `{project_id}.{dataset_id}.__TABLES_SUMMARY__` "
        "WHERE REGEXP_CONTAINS(table_id, r'^events_[0-9]{8}$')"))
    found = rows[0] if rows else {}
    try:
        return tuple(dt.datetime.strptime(found[k], "events_%Y%m%d").date() for k in ("first", "last"))
    except (KeyError, TypeError, ValueError):
        return None, None


def store_weeks(store: Path, project_id: str, dataset_id: str, today: dt.date, limit=None, run=None, days=None, acq=None) -> list:
    """Ask for every closed week the store does not hold yet, newest first, back to the first week the event tables
    hold whole, and append each as it answers; `limit` caps the weeks of one run. A week before the first table has
    no data, which is not a week of zeros, and a week the tables cover in part is not a week: neither is asked for.
    A week that fails stops the run; the weeks already appended stay. The acquisition section (from `acq`) is asked
    for once the tables hold two days past the week, because an attribution can land after the first open; a week
    stored before that, or before the section existed, gets that section alone on a later pass. Without `run` (the
    real run) both are the BigQuery ones, for the bundle id the store's config.md names; a caller that passes its
    own `run` asks for no acquisition unless it passes `acq`. Returns the weeks stored."""
    if run is None:
        try:
            bundle = bundle_id(parse_config(store).get("Firebase Bundle ID"))
        except ValueError as exc:
            print(f"  telemetry: {exc}; fix **Firebase Bundle ID** in config.md (or leave it blank for every app); nothing asked")
            return []
        run = functools.partial(analyze_telemetry, bundle=bundle)
        acq = acq or functools.partial(acquisition_by_source, bundle=bundle)
    first, last = (days or table_days)(project_id, dataset_id)
    if first is None:
        print("  telemetry: the dataset holds no daily events table yet; nothing asked")
        return []
    path = store / "metrics" / "telemetry.csv"
    stored_rows = read_csv(path)
    held = {r["week_start"] for r in stored_rows}
    has_acquisition = {r["week_start"] for r in stored_rows if r["section"] == "acquisition"}
    week, wanted = monday(today), []
    while week >= first:                                  # the Monday itself must be a day the tables hold
        if closed(week, today) and week + dt.timedelta(days=6) <= last:
            settled = week + dt.timedelta(days=8) <= last         # the two days an attribution can land late are held too
            if week.isoformat() not in held:
                wanted.append((week, False, settled))
            elif acq and settled and week.isoformat() not in has_acquisition:
                wanted.append((week, True, settled))
        week -= dt.timedelta(days=7)
    stored = []
    for week, only_acquisition, settled in wanted[:limit]:
        try:
            end = week + dt.timedelta(days=6)
            data = {} if only_acquisition else run(project_id, dataset_id, start=week, end=end)
            if acq and settled:
                try:
                    data = dict(data, acquisition=acq(project_id, dataset_id, week, end))
                except RuntimeError as exc:
                    if only_acquisition:
                        raise
                    print(f"  telemetry: the acquisition of the week of {week} failed ({str(exc).splitlines()[0]}); "
                          "its in-app rows are stored, the section waits for the next pass")
        except RuntimeError as exc:
            print(f"  telemetry: the week of {week} failed ({str(exc).splitlines()[0]}); stopping, {len(stored)} stored")
            break
        gained = append_week(path, telemetry_rows(data, week, today.isoformat()))
        print(f"  telemetry: week of {week} +{gained} rows")
        stored.append(week.isoformat())
    return stored


def format_markdown_report(data: dict) -> str:
    ov = data["overview"]
    fn = data["funnel"]
    rt = data["retention"]
    
    total_u = int(fn.get("total_users", 0) or 1)
    first_open = int(fn.get("step1_first_open", 0) or 1)
    
    lines = [
        "# BigQuery Product Telemetry & In-App Analytics Report",
        "",
        f"**Date Range**: {ov.get('min_date', '-')} to {ov.get('max_date', '-')} ({ov.get('total_days', 0)} recorded days)",
        f"**Total Events**: {int(ov.get('total_events', 0) or 0):,} | **Total Unique Users**: {int(ov.get('total_users', 0) or 0):,}",
        "",
        "## 1. Activation & Conversion Funnel",
        "",
        "| Step | Event / Milestone | Users | % of First Open | Step Conversion |",
        "| :---: | :--- | :---: | :---: | :---: |",
        f"| 1 | `first_open` | {fn.get('step1_first_open', 0)} | 100.0% | — |",
        f"| 2 | Photo Permission Gate Shown | {fn.get('step2_gate_shown', 0)} | {int(fn.get('step2_gate_shown',0))*100/first_open:.1f}% | {int(fn.get('step2_gate_shown',0))*100/first_open:.1f}% |",
        f"| 3 | Full Photo Access Granted | {fn.get('step3_photo_granted', 0)} | {int(fn.get('step3_photo_granted',0))*100/first_open:.1f}% | {int(fn.get('step3_photo_granted',0))*100/max(1, int(fn.get('step2_gate_shown',0))):.1f}% |",
        f"| 4 | Cold Scan Finished | {fn.get('step4_cold_scan', 0)} | {int(fn.get('step4_cold_scan',0))*100/first_open:.1f}% | {int(fn.get('step4_cold_scan',0))*100/max(1, int(fn.get('step3_photo_granted',0))):.1f}% |",
        f"| 5 | Media Swiped (Core Action) | {fn.get('step5_media_swiped', 0)} | {int(fn.get('step5_media_swiped',0))*100/first_open:.1f}% | {int(fn.get('step5_media_swiped',0))*100/max(1, int(fn.get('step4_cold_scan',0))):.1f}% |",
        f"| 6 | Cleanup Completed | {fn.get('step6_cleanup_completed', 0)} | {int(fn.get('step6_cleanup_completed',0))*100/first_open:.1f}% | {int(fn.get('step6_cleanup_completed',0))*100/max(1, int(fn.get('step5_media_swiped',0))):.1f}% |",
        f"| 7 | Paywall Shown | {fn.get('step7_paywall_shown', 0)} | {int(fn.get('step7_paywall_shown',0))*100/first_open:.1f}% | — |",
        f"| 8 | Purchase Started | {fn.get('step9_purchase_started', 0)} | {int(fn.get('step9_purchase_started',0))*100/first_open:.1f}% | {int(fn.get('step9_purchase_started',0))*100/max(1, int(fn.get('step7_paywall_shown',0))):.1f}% |",
        f"| 9 | Pro Purchase Completed | {fn.get('step10_purchased', 0)} | {int(fn.get('step10_purchased',0))*100/first_open:.1f}% | {int(fn.get('step10_purchased',0))*100/max(1, int(fn.get('step7_paywall_shown',0))):.1f}% |",
        "",
        "## 2. Core Value Engine (Media Compression)",
        "",
        "| Media Type | Initiated | Completed | Failed | Success Rate | Saved (GB) | Avg Saved/Item | Users |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |"
    ]
    
    total_gb = 0.0
    for row in data["compression"]:
        gb = float(row.get("total_gb_saved", 0) or 0)
        total_gb += gb
        rate = float(row.get("completion_rate", 0) or 0)
        lines.append(
            f"| **{row.get('media_type')}** | {row.get('initiated')} | {row.get('completed')} | {row.get('failed')} | {rate:.1f}% | {gb:.2f} GB | {row.get('avg_mb_saved')} MB | {row.get('users_completed')} |"
        )
    lines.append(f"**Total Volume Saved Across All Types**: **{total_gb:.2f} GB**")
    lines.append("")
    
    lines.extend([
        "## 3. Retention & User Churn Curve",
        "",
        "| Cohort Metric | D1 Retention | D3 Retention | D7 Retention | D14 Retention | D30 Retention |",
        "| :--- | :---: | :---: | :---: | :---: | :---: |",
        f"| **Return Rate** | **{rt.get('d1_pct')}%** ({rt.get('d1_users')} users) | **{rt.get('d3_pct')}%** ({rt.get('d3_users')} users) | **{rt.get('d7_pct')}%** ({rt.get('d7_users')} users) | **{rt.get('d14_pct')}%** ({rt.get('d14_users')} users) | **{rt.get('d30_pct')}%** ({rt.get('d30_users')} users) |",
        "",
        "### User Lifetime Activity Days Distribution:",
        "| Activity Depth | Users | Percentage |",
        "| :--- | :---: | :---: |"
    ])
    for act in data["activity"]:
        lines.append(f"| {act.get('activity_bucket')} | {act.get('users')} | {act.get('pct')}% |")
        
    lines.extend([
        "",
        "## 4. Paywall & Monetization Entry Points",
        "",
        "| Entry Trigger | Paywall Views | Paywall Users | Purchase Attempts | Completed Buyers | Paywall CVR |",
        "| :--- | :---: | :---: | :---: | :---: | :---: |"
    ])
    for mon in data["monetization"]:
        lines.append(
            f"| **{mon.get('entry_point')}** | {mon.get('paywall_views')} | {mon.get('paywall_users')} | {mon.get('purchase_attempts')} | {mon.get('buyers')} | **{mon.get('cvr_pct')}%** |"
        )
        
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Pull BigQuery in-app telemetry.")
    parser.add_argument("--store", default="marketing", help="Path to marketing store folder")
    parser.add_argument("--days", type=int, default=0, help="Days to look back (0 for all-time)")
    parser.add_argument("--export-md", action="store_true", help="Save markdown report to metrics/telemetry_latest.md")
    parser.add_argument("--export-json", action="store_true", help="Save raw JSON to metrics/telemetry_latest.json")
    parser.add_argument("--weekly", action="store_true",
                        help="Store every closed week the event tables hold whole and metrics/telemetry.csv does not, then stop")
    args = parser.parse_args()

    store_path = Path(args.store).resolve()
    config = parse_config(store_path)

    project_id = config.get("Firebase Project ID") or config.get("BigQuery Project ID")
    ga_prop = config.get("GA4 Property ID")
    dataset_id = config.get("BigQuery Dataset") or (f"analytics_{ga_prop}" if ga_prop else None)

    if not project_id:
        print("Error: 'Firebase Project ID' or 'BigQuery Project ID' must be set in config.md", file=sys.stderr)
        return 1
    if not dataset_id:
        print("Error: 'BigQuery Dataset' or 'GA4 Property ID' must be set in config.md", file=sys.stderr)
        return 1

    if args.weekly:
        stored = store_weeks(store_path, project_id, dataset_id, dt.date.today())
        print(f"telemetry: {len(stored)} closed week(s) stored" + (f": {', '.join(stored)}" if stored else ""))
        return 0

    print(f"Executing BigQuery telemetry analysis for {project_id}:{dataset_id}...")
    data = analyze_telemetry(project_id, dataset_id, args.days)

    report_md = format_markdown_report(data)
    print("\n" + report_md + "\n")

    metrics_dir = store_path / "metrics"
    metrics_dir.mkdir(parents=True, exist_ok=True)

    if args.export_md:
        md_file = metrics_dir / "telemetry_latest.md"
        with open(md_file, "w", encoding="utf-8") as f:
            f.write(report_md)
        print(f"Report exported to {md_file}")

    if args.export_json:
        json_file = metrics_dir / "telemetry_latest.json"
        with open(json_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        print(f"Raw data exported to {json_file}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
