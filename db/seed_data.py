"""
One-time seed script for a real Supabase project.

Usage:
    python -m db.seed_data

Requires SUPABASE_URL and SUPABASE_SERVICE_KEY in your .env (the service
role key is needed because RLS only allows public inserts on the reports
and chat_logs tables — collection data is written by trusted backend jobs).

This inserts:
  - 10 barangays (edit db/local_store.py BARANGAYS to match your LGU)
  - ~30 months of realistic, seasonally-varying collection records per
    waste type, so the Dashboard and Predictive pages have something to
    show immediately after go-live, before real hauler logs accumulate.
  - 40 sample citizen reports spread across the past ~3 months and all
    categories/statuses, so the Reports page isn't empty on day one.
"""
import datetime
import random
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db.supabase_client import get_client
from db import local_store as demo


def seed():
    client = get_client()
    if not client:
        print("No Supabase credentials found in .env — nothing to seed. "
              "The app will keep using the in-memory demo dataset instead.")
        return

    print("Seeding barangays…")
    barangay_ids = {}
    for b in demo.BARANGAYS:
        existing = client.table("barangays").select("id").eq("name", b["name"]).execute()
        if existing.data:
            barangay_ids[b["name"]] = existing.data[0]["id"]
            continue
        resp = client.table("barangays").insert({
            "name": b["name"],
            "population": b["population"],
            "households": b["households"],
        }).execute()
        barangay_ids[b["name"]] = resp.data[0]["id"]
    print(f"  {len(barangay_ids)} barangays ready.")

    print("Checking waste_collection_data…")
    existing_collection = client.table("waste_collection_data").select("id", count="exact").limit(1).execute()
    if existing_collection.count:
        print(f"  {existing_collection.count} rows already present — skipping to avoid duplicates. "
              "Truncate the table in Supabase SQL Editor first if you want to reseed from scratch.")
    else:
        print("Seeding ~30 months of collection records (this may take a minute)…")
        labels, series = demo.generate_monthly_series(30)
        rows = []
        for i, ym in enumerate(labels):
            year, month = map(int, ym.split("-"))
            collection_date = datetime.date(year, month, 15)  # mid-month representative record
            for waste_type, values in series.items():
                # Spread the month's city-wide total across barangays proportional to population
                total_population = sum(b["population"] for b in demo.BARANGAYS)
                for b in demo.BARANGAYS:
                    share = b["population"] / total_population
                    rows.append({
                        "barangay_id": barangay_ids[b["name"]],
                        "collection_date": collection_date.isoformat(),
                        "waste_type": waste_type,
                        "weight_kg": round(values[i] * share, 1),
                        "collected_by": random.choice(["Hauler Truck 01", "Hauler Truck 02", "MRF Team"]),
                        "trucks_deployed": random.randint(1, 3),
                    })

        # Batch insert in chunks to stay under request size limits
        chunk_size = 200
        for start in range(0, len(rows), chunk_size):
            chunk = rows[start:start + chunk_size]
            client.table("waste_collection_data").insert(chunk).execute()
            print(f"  inserted {start + len(chunk)}/{len(rows)} records")

    print("Seeding diversion target…")
    client.table("diversion_targets").upsert(
        {"year": datetime.date.today().year, "target_percent": 25.0},
        on_conflict="year",
    ).execute()

    print("Checking waste_reports…")
    existing_reports = client.table("waste_reports").select("id", count="exact").limit(1).execute()
    if existing_reports.count:
        print(f"  {existing_reports.count} reports already present — skipping sample report seeding to avoid duplicates. "
              "Truncate the table in Supabase SQL Editor first if you want to reseed from scratch.")
    else:
        print("Seeding sample citizen reports (past ~3 months)…")
        reporter_names = ["Maria S.", "Juan D.C.", "Concerned Resident", "Ana R.", None]
        # Same category mix and status spread as the offline demo dataset --
        # keeps the seeded data plausible instead of a flat random split.
        category_weights = [0.24, 0.22, 0.22, 0.10, 0.08, 0.14]
        status_weights = [0.28, 0.18, 0.24, 0.30]
        barangay_names = list(barangay_ids.keys())

        report_rows = []
        for _ in range(40):
            days_ago = random.randint(0, 100)
            created = datetime.datetime.now() - datetime.timedelta(days=days_ago, hours=random.randint(0, 23))
            category = random.choices(demo.REPORT_CATEGORIES, weights=category_weights)[0]
            status = random.choices(demo.STATUSES, weights=status_weights)[0]
            report_rows.append({
                "reporter_name": random.choice(reporter_names),
                "barangay_id": barangay_ids[random.choice(barangay_names)],
                "category": category,
                "description": demo._sample_description(category),
                "status": status,
                "created_at": created.isoformat(),
            })

        chunk_size = 200
        for start in range(0, len(report_rows), chunk_size):
            chunk = report_rows[start:start + chunk_size]
            client.table("waste_reports").insert(chunk).execute()
            print(f"  inserted {start + len(chunk)}/{len(report_rows)} reports")

    print("Done. Refresh the Dashboard and Reports page to see live Supabase data.")


if __name__ == "__main__":
    seed()
