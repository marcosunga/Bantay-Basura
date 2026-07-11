"""
Repository layer — every route in app.py goes through here instead of
touching Supabase or the local fallback directly. This keeps app.py clean
and makes it trivial to swap the storage backend later.

IMPORTANT — resilience: every function that talks to Supabase is wrapped in
try/except and falls back to the offline demo dataset on *any* failure
(bad credentials, empty tables, network timeout, table not created yet).
Previously a couple of these calls had no error handling at all, so a
misconfigured or unreachable Supabase project would raise an uncaught
exception (or hang on the network call) instead of degrading gracefully —
that's the main cause behind "dashboard takes forever and shows nothing."
See supabase_client.py for the matching request-timeout settings.
"""
import datetime
import time
import uuid

from config import Config
from db.supabase_client import get_client
from db import local_store as demo


# ---------------------------------------------------------------------------
# Tiny in-process TTL cache — avoids hitting Supabase (or regenerating demo
# data) more than once every few seconds when several people load the
# dashboard back-to-back. Not a substitute for real caching (e.g. Redis) in
# a multi-worker production deployment, but removes the most common source
# of duplicate round trips on a single worker.
# ---------------------------------------------------------------------------
_cache = {}
_CACHE_TTL_SECONDS = 30


def _cached(key, fn):
    now = time.monotonic()
    hit = _cache.get(key)
    if hit and now - hit[0] < _CACHE_TTL_SECONDS:
        return hit[1]
    value = fn()
    _cache[key] = (now, value)
    return value


# ---------------------------------------------------------------------------
# Barangays / collection data
# ---------------------------------------------------------------------------
def get_monthly_series(n_months: int = 30):
    def _fetch():
        client = get_client()
        if client:
            try:
                # Pull raw rows and aggregate month-by-month + waste_type in
                # Python, since this keeps SQL portable across free-tier
                # Supabase projects.
                resp = client.table("waste_collection_data").select(
                    "collection_date, waste_type, weight_kg"
                ).order("collection_date").execute()
                rows = resp.data or []
                if rows:
                    buckets = {}
                    for r in rows:
                        month_key = r["collection_date"][:7]
                        buckets.setdefault(month_key, {}).setdefault(r["waste_type"], 0)
                        buckets[month_key][r["waste_type"]] += float(r["weight_kg"])
                    labels = sorted(buckets.keys())[-n_months:]
                    series = {wt: [round(buckets.get(l, {}).get(wt, 0), 1) for l in labels]
                              for wt in ["biodegradable", "recyclable", "residual", "special"]}
                    return labels, series
            except Exception as exc:
                # Bad credentials, missing table, DNS/timeout, etc. — never
                # let this bubble up as a 500; just fall back below.
                print(f"[repository] get_monthly_series: Supabase fetch failed, using demo data: {exc}")
        # fallback
        return demo.generate_monthly_series(n_months)

    return _cached(f"monthly_series:{n_months}", _fetch)


def get_barangay_snapshot():
    def _fetch():
        client = get_client()
        if client:
            try:
                b_resp = client.table("barangays").select("*").execute()
                barangays = b_resp.data or []
                if not barangays:
                    return demo.generate_barangay_snapshot()

                # Monthly waste per barangay: same month-bucketing approach as
                # get_monthly_series, but grouped by barangay instead of
                # city-wide, then we just use the most recent month present.
                coll_resp = client.table("waste_collection_data").select(
                    "barangay_id, collection_date, weight_kg"
                ).order("collection_date").execute()
                coll_rows = coll_resp.data or []

                kg_by_barangay_month = {}
                latest_month = None
                for r in coll_rows:
                    bid = r.get("barangay_id")
                    if not bid or not r.get("collection_date"):
                        continue
                    month_key = r["collection_date"][:7]
                    if latest_month is None or month_key > latest_month:
                        latest_month = month_key
                    kg_by_barangay_month.setdefault(bid, {}).setdefault(month_key, 0)
                    kg_by_barangay_month[bid][month_key] += float(r.get("weight_kg") or 0)

                # Missed-collection reports filed in the last 30 days, per
                # barangay -- ties the table to the actual citizen reports
                # rather than a random placeholder number.
                cutoff = (datetime.datetime.now() - datetime.timedelta(days=30)).isoformat()
                reports_resp = client.table("waste_reports").select(
                    "barangay_id, category, created_at"
                ).eq("category", "missed_collection").gte("created_at", cutoff).execute()
                report_rows = reports_resp.data or []
                missed_by_barangay = {}
                for r in report_rows:
                    bid = r.get("barangay_id")
                    if not bid:
                        continue
                    missed_by_barangay[bid] = missed_by_barangay.get(bid, 0) + 1

                rows = []
                for b in barangays:
                    bid = b["id"]
                    monthly_kg = round(kg_by_barangay_month.get(bid, {}).get(latest_month, 0), 1) if latest_month else 0
                    missed = missed_by_barangay.get(bid, 0)
                    # The schema has no concept of "scheduled pickups," so
                    # there's no exact numerator/denominator for a collection
                    # rate. Approximate it from missed-collection reports
                    # instead of showing a fixed/fake percentage.
                    collection_rate = round(max(0.5, 1 - missed * 0.05), 3)
                    rows.append({
                        "name": b.get("name"),
                        "population": b.get("population", 0),
                        "households": b.get("households", 0),
                        "monthly_kg": monthly_kg,
                        "collection_rate": collection_rate,
                        "missed_collections_30d": missed,
                    })
                return rows
            except Exception as exc:
                print(f"[repository] get_barangay_snapshot: Supabase fetch failed, using demo data: {exc}")
        return demo.generate_barangay_snapshot()

    return _cached("barangay_snapshot", _fetch)


def get_diversion_history(n_months: int = 12, labels=None, series=None):
    """
    Compute diversion-rate history. If labels/series are already available
    (e.g. the dashboard endpoint already fetched them for the volume chart),
    pass them in to skip a second network round trip to Supabase — this cut
    the dashboard's slowest path in half in the Supabase-backed configuration.
    """
    try:
        if labels is None or series is None:
            labels, series = get_monthly_series(n_months)
        rates = []
        for i in range(len(labels)):
            total = sum(series[wt][i] for wt in series)
            diverted = (series["biodegradable"][i] * demo.BIODEGRADABLE_CAPTURE_RATE
                        + series["recyclable"][i] * demo.RECYCLABLE_CAPTURE_RATE)
            rates.append(round(100 * diverted / total, 1) if total else 0)
        return labels, rates
    except Exception as exc:
        print(f"[repository] get_diversion_history: falling back to demo data: {exc}")
        return demo.diversion_rate_history(n_months)


# ---------------------------------------------------------------------------
# Citizen reports
# ---------------------------------------------------------------------------
def list_reports(status: str = None, limit: int = 50, months: int = None):
    client = get_client()
    if client:
        try:
            q = client.table("waste_reports").select("*").order("created_at", desc=True).limit(limit)
            if status:
                q = q.eq("status", status)
            if months:
                cutoff = (datetime.datetime.now() - datetime.timedelta(days=months * 30)).isoformat()
                q = q.gte("created_at", cutoff)
            resp = q.execute()
            return resp.data or []
        except Exception as exc:
            print(f"[repository] list_reports: Supabase fetch failed, using demo data: {exc}")

    reports = demo.generate_reports(60)
    if status:
        reports = [r for r in reports if r["status"] == status]
    if months:
        cutoff = datetime.datetime.now() - datetime.timedelta(days=months * 30)
        reports = [r for r in reports if datetime.datetime.fromisoformat(r["created_at"]) >= cutoff]
    return reports[:limit]


def get_reports_by_ids(ids: list):
    """Look up specific reports by ID -- used by the "My Reports" panel so a
    citizen can check the live status of reports they filed from this
    browser. Only works against a real Supabase project: the offline demo
    dataset is regenerated randomly on every request, so IDs from an earlier
    request would never match anything and would incorrectly look "not
    found" -- returning an empty list in that case is more honest than a
    false match.
    """
    if not ids:
        return []
    client = get_client()
    if client:
        try:
            resp = client.table("waste_reports").select("*").in_("id", ids).execute()
            return resp.data or []
        except Exception as exc:
            print(f"[repository] get_reports_by_ids: Supabase fetch failed: {exc}")
    return []


def insert_report(payload: dict):
    client = get_client()
    record = {
        "reporter_name": payload.get("reporter_name") or "Anonymous",
        "contact_number": payload.get("contact_number"),
        "category": payload.get("category", "other"),
        "description": payload.get("description", "").strip(),
        "latitude": payload.get("latitude"),
        "longitude": payload.get("longitude"),
        "status": "pending",
    }
    if client:
        try:
            resp = client.table("waste_reports").insert(record).execute()
            return resp.data[0] if resp.data else record
        except Exception as exc:
            # Still hand the report back to the citizen-facing form instead of
            # erroring out — it just won't be persisted server-side this time.
            print(f"[repository] insert_report: Supabase insert failed, returning unsaved record: {exc}")

    record["id"] = str(uuid.uuid4())
    record["created_at"] = datetime.datetime.now().isoformat()
    record["barangay"] = payload.get("barangay", "Unspecified")
    return record


# ---------------------------------------------------------------------------
# Landfill Safety Monitor
# ---------------------------------------------------------------------------
def get_landfill_status():
    client = get_client()
    if client:
        try:
            resp = client.table("landfill_safety_readings").select("*").execute()
            if resp.data:
                return resp.data
        except Exception:
            pass  # table may not exist yet on this project -- fall back to demo
    return demo.generate_landfill_safety_status()


def get_landfill_history(site_id: str = None, n_days: int = 90):
    if not site_id:
        site_id = demo.LANDFILL_SITES[0]["id"]
    # Historical trend is demo-only for now; a real deployment would query
    # a time-series table (e.g. one row per sensor reading per day).
    return demo.generate_landfill_history(site_id, n_days)


def get_landfill_alerts(limit: int = 30):
    client = get_client()
    if client:
        try:
            resp = client.table("landfill_safety_alerts").select("*").order(
                "created_at", desc=True
            ).limit(limit).execute()
            if resp.data:
                return resp.data
        except Exception:
            pass
    return demo.generate_landfill_alerts(limit)


def get_landfill_sites():
    return demo.LANDFILL_SITES


# ---------------------------------------------------------------------------
# National IWM context (Philippines map)
# ---------------------------------------------------------------------------
def get_national_overview():
    """
    Data for the "Philippines — National IWM Context" map on the dashboard.
    This LGU's own current diversion rate (real for this deployment, demo in
    the offline build) is layered on top of the national RA 9003 reference
    points, which are static/well-documented and never fabricated per-region
    figures we can't verify — see db/local_store.py for source notes.
    """
    try:
        _, div_rates = get_diversion_history(n_months=1)
        local_rate = div_rates[-1] if div_rates else 0
    except Exception as exc:
        print(f"[repository] get_national_overview: diversion lookup failed, defaulting to 0: {exc}")
        local_rate = 0

    return {
        "regions": demo.PH_REGIONS,
        "lgu": {
            "name": Config.LGU_NAME,
            "province": Config.LGU_PROVINCE,
            "region": Config.LGU_REGION,
            "lat": Config.LGU_LAT,
            "lng": Config.LGU_LNG,
            "diversion_rate": local_rate,
        },
        "context": demo.NATIONAL_IWM_CONTEXT,
    }


# ---------------------------------------------------------------------------
# Chatbot logging
# ---------------------------------------------------------------------------
def log_chat(session_id: str, message: str, response: str, intent: str = None):
    client = get_client()
    if client:
        try:
            client.table("chatbot_logs").insert({
                "session_id": session_id,
                "message": message,
                "response": response,
                "intent": intent,
            }).execute()
        except Exception as exc:  # never let logging break the chatbot
            print(f"[repository] chat log failed: {exc}")
    # local mode: intentionally not persisted (stateless demo)
