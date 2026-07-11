"""
Deterministic synthetic data generator.

Used only when no Supabase credentials are configured, so the whole system
(dashboard, forecasting, chatbot) is fully demo-able offline. The generator
is seeded, so numbers are stable across restarts -- it is not random noise
pretending to be live data.

Once Supabase is configured (see db/schema.sql + db/seed_data.py), this
module is bypassed entirely and real rows are used instead.
"""
import random
import datetime
import math

random.seed(42)

BARANGAYS = [
    {"name": "Poblacion",      "population": 8400,  "households": 1850},
    {"name": "San Vicente",    "population": 6200,  "households": 1320},
    {"name": "San Roque",      "population": 5100,  "households": 1080},
    {"name": "Santo Niño",     "population": 4700,  "households": 990},
    {"name": "San Isidro Sur", "population": 3950,  "households": 860},
    {"name": "Malaya",         "population": 3600,  "households": 790},
    {"name": "Bagong Silang",  "population": 5350,  "households": 1150},
    {"name": "Mabini",         "population": 2980,  "households": 640},
    {"name": "Rizal",          "population": 4100,  "households": 900},
    {"name": "San Antonio",    "population": 3400,  "households": 740},
]

WASTE_TYPES = ["biodegradable", "recyclable", "residual", "special"]
BASE_SHARE = {"biodegradable": 0.52, "recyclable": 0.16, "residual": 0.28, "special": 0.04}

# per-capita waste generation, kg/day, RA 9003 NSWMC baseline range is ~0.3-0.5 kg/day
PER_CAPITA_KG_DAY = 0.38

REPORT_CATEGORIES = ["illegal_dumping", "missed_collection", "overflowing_bin", "burning", "landfill_hazard", "other"]
STATUSES = ["pending", "acknowledged", "in_progress", "resolved"]

TODAY = datetime.date.today()


def _month_range(n_months: int):
    """Return n_months calendar months ending this month, oldest first."""
    months = []
    y, m = TODAY.year, TODAY.month
    for _ in range(n_months):
        months.append((y, m))
        m -= 1
        if m == 0:
            m = 12
            y -= 1
    return list(reversed(months))


def _seasonal_multiplier(month: int) -> float:
    # Holiday season (Nov-Jan) spikes; June-Aug rainy season slightly lower collection.
    if month in (11, 12, 1):
        return 1.22
    if month in (6, 7, 8):
        return 0.92
    return 1.0


def generate_monthly_series(n_months: int = 30):
    """
    Generate n_months of city-wide waste collection totals per waste_type,
    reflecting: population-driven baseline + gentle urbanization growth trend
    + seasonality + modest random noise + a slow improvement in diversion
    (recyclable/biodegradable share rising, residual share falling) driven
    by an assumed IEC/segregation program rollout starting ~14 months ago.
    """
    total_population = sum(b["population"] for b in BARANGAYS)
    months = _month_range(n_months)
    series = {wt: [] for wt in WASTE_TYPES}
    labels = []

    for i, (y, m) in enumerate(months):
        days_in_month = 30
        growth = 1 + 0.0035 * i                      # ~0.35%/month urbanization growth
        season = _seasonal_multiplier(m)
        noise = 1 + random.uniform(-0.035, 0.035)

        # Program effect: after month index 16, segregation improves diversion
        program_progress = max(0, i - 16) / max(1, n_months - 16)
        shift = min(0.10, program_progress * 0.10)    # up to +10pp shifted away from residual

        base_total_kg = total_population * PER_CAPITA_KG_DAY * days_in_month
        month_total = base_total_kg * growth * season * noise

        shares = dict(BASE_SHARE)
        shares["residual"] -= shift
        shares["recyclable"] += shift * 0.55
        shares["biodegradable"] += shift * 0.45

        for wt in WASTE_TYPES:
            series[wt].append(round(month_total * shares[wt], 1))

        labels.append(f"{y}-{m:02d}")

    return labels, series


def generate_barangay_snapshot():
    """Latest-month collection snapshot per barangay, for the dashboard map/table."""
    rows = []
    total_population = sum(b["population"] for b in BARANGAYS)
    for b in BARANGAYS:
        share = b["population"] / total_population
        monthly_kg = share * total_population * PER_CAPITA_KG_DAY * 30
        collected_pct = round(random.uniform(0.82, 0.99), 3)
        rows.append({
            "name": b["name"],
            "population": b["population"],
            "households": b["households"],
            "monthly_kg": round(monthly_kg, 1),
            "collection_rate": collected_pct,
            "missed_collections_30d": random.randint(0, 3),
        })
    return rows


def generate_reports(n: int = 24):
    reports = []
    # Give landfill_hazard a modest, realistic share rather than an even split
    # with the other five categories -- it's a rarer but higher-priority report type.
    category_weights = [0.24, 0.22, 0.22, 0.10, 0.08, 0.14]
    for i in range(n):
        days_ago = random.randint(0, 100)
        created = datetime.datetime.now() - datetime.timedelta(days=days_ago, hours=random.randint(0, 23))
        status = random.choices(STATUSES, weights=[0.28, 0.18, 0.24, 0.30])[0]
        category = random.choices(REPORT_CATEGORIES, weights=category_weights)[0]
        reports.append({
            "id": f"demo-{i+1:03d}",
            "reporter_name": random.choice(["Maria S.", "Juan D.C.", "Concerned Resident", "Ana R.", None]),
            "barangay": random.choice(BARANGAYS)["name"],
            "category": category,
            "description": _sample_description(category),
            "status": status,
            "created_at": created.isoformat(),
        })
    return sorted(reports, key=lambda r: r["created_at"], reverse=True)


def _sample_description(category: str = None):
    samples_by_category = {
        "landfill_hazard": [
            "Visible cracks forming on the slope near the MRF building at the disposal site.",
            "Waste pile looks much higher than usual after this week's rain -- worried about stability.",
            "Standing water pooling at the base of the waste mound, hasn't drained in days.",
            "Workers at the site mentioned the pile is getting close to the top of the safety fence.",
        ],
        "generic": [
            "Uncollected garbage piling up along the creek for over a week.",
            "Truck did not pass on scheduled Tuesday route.",
            "Residents burning mixed waste near the basketball court at night.",
            "Communal bin overflowing, waste scattered by stray animals.",
            "Construction debris dumped on vacant lot beside the chapel.",
            "Segregation not being followed at the public market stalls.",
        ],
    }
    pool = samples_by_category.get(category, samples_by_category["generic"])
    return random.choice(pool)


#: Not all biodegradable/recyclable waste is actually recovered — only the
#: share that reaches composting or a functioning MRF counts as "diverted".
#: These capture-efficiency assumptions keep the diversion rate realistic
#: (LGUs nationally range roughly 20-40%) rather than double-counting every
#: compostable/recyclable kilogram as if it were already diverted.
BIODEGRADABLE_CAPTURE_RATE = 0.35
RECYCLABLE_CAPTURE_RATE = 0.60


def diversion_rate_history(n_months: int = 12):
    """Approximate LGU diversion rate (%) trend against the RA 9003 target."""
    labels, series = generate_monthly_series(n_months)
    rates = []
    for i in range(n_months):
        total = sum(series[wt][i] for wt in WASTE_TYPES)
        diverted = (series["biodegradable"][i] * BIODEGRADABLE_CAPTURE_RATE
                    + series["recyclable"][i] * RECYCLABLE_CAPTURE_RATE)
        rates.append(round(100 * diverted / total, 1))
    return labels, rates


# ---------------------------------------------------------------------------
# Landfill Safety Monitor
#
# Added following the January 8, 2026 Binaliw landfill collapse in Cebu
# City, where a waste mound investigators later measured at roughly 35m
# (about 10 storeys) gave way, killing 36 workers and residents. A Mines
# and Geosciences Bureau review pointed to rain-driven oversaturation of
# the waste mass plus gaps in slope engineering -- including inadequate
# benching (terracing) at safe intervals -- as contributing causes. Nearby
# residents and workers had also raised safety concerns about the pile's
# height for some time before the collapse.
#
# This module gives an LGU's ENRO office a simple, always-on way to track
# the same kind of risk factors at its own disposal site(s), and to log an
# alert automatically when a threshold is crossed rather than relying on
# an ad hoc site visit. Thresholds below are illustrative demo defaults,
# loosely modeled on the factors cited in post-incident reporting on
# Binaliw (mound height, benching/terracing, saturation from rainfall) --
# they are NOT a substitute for a certified geotechnical engineer's actual
# slope-stability design for any real site.
# ---------------------------------------------------------------------------

LANDFILL_SITES = [
    {
        "id": "site-01",
        "name": "San Isidro Sanitary Landfill",
        "barangay": "Malaya",
        "max_safe_height_m": 15.0,
        "critical_height_m": 20.0,
        "bench_interval_m": 6.0,
        "max_workers_onsite": 40,
    },
    {
        "id": "site-02",
        "name": "San Isidro MRF Annex",
        "barangay": "Bagong Silang",
        "max_safe_height_m": 10.0,
        "critical_height_m": 15.0,
        "bench_interval_m": 5.0,
        "max_workers_onsite": 18,
    },
]


def _status_for(height_m, max_safe, critical, saturation_pct, benching_ok):
    if height_m >= critical or saturation_pct >= 90 or not benching_ok:
        return "critical"
    if height_m >= max_safe or saturation_pct >= 70:
        return "watch"
    return "safe"


def generate_landfill_safety_status():
    """Current-moment synthetic reading per monitored site."""
    rows = []
    for i, site in enumerate(LANDFILL_SITES):
        r = random.Random(1000 + i)
        height = round(r.uniform(site["max_safe_height_m"] * 0.55, site["max_safe_height_m"] * 1.05), 1)
        slope_deg = round(r.uniform(24, 34), 1)
        saturation = round(r.uniform(35, 78), 1)
        benching_ok = r.random() > 0.18
        workers = r.randint(int(site["max_workers_onsite"] * 0.4), site["max_workers_onsite"])
        rainfall_72h_mm = round(r.uniform(5, 95), 1)

        status = _status_for(height, site["max_safe_height_m"], site["critical_height_m"], saturation, benching_ok)

        rows.append({
            "id": site["id"],
            "name": site["name"],
            "barangay": site["barangay"],
            "height_m": height,
            "max_safe_height_m": site["max_safe_height_m"],
            "critical_height_m": site["critical_height_m"],
            "bench_interval_m": site["bench_interval_m"],
            "benching_compliant": benching_ok,
            "slope_deg": slope_deg,
            "saturation_pct": saturation,
            "rainfall_72h_mm": rainfall_72h_mm,
            "workers_onsite": workers,
            "max_workers_onsite": site["max_workers_onsite"],
            "status": status,
            "as_of": datetime.datetime.now().isoformat(),
        })
    return rows


def generate_landfill_history(site_id: str, n_days: int = 90):
    """Synthetic day-by-day height & saturation trend for one site, for the trend chart."""
    site = next((s for s in LANDFILL_SITES if s["id"] == site_id), LANDFILL_SITES[0])
    seed_idx = LANDFILL_SITES.index(site)
    r = random.Random(2000 + seed_idx)

    labels, heights, saturations = [], [], []
    height = site["max_safe_height_m"] * 0.6
    today = datetime.date.today()
    for d in range(n_days, 0, -1):
        day = today - datetime.timedelta(days=d)
        height += r.uniform(-0.05, 0.09)
        if height > site["max_safe_height_m"] * 1.05:
            height = site["max_safe_height_m"] * 0.65
        season = 1.3 if day.month in (6, 7, 8, 9) else 1.0
        saturation = max(15, min(96, 45 * season + r.uniform(-18, 18)))

        labels.append(day.isoformat())
        heights.append(round(height, 2))
        saturations.append(round(saturation, 1))

    return {"site_id": site["id"], "site_name": site["name"], "labels": labels,
            "height_m": heights, "saturation_pct": saturations,
            "max_safe_height_m": site["max_safe_height_m"], "critical_height_m": site["critical_height_m"]}


# ---------------------------------------------------------------------------
# National IWM context (Philippines map)
#
# Region centroid coordinates below are approximate regional-center points
# (static geography, not survey data). The narrative figures in
# NATIONAL_IWM_CONTEXT are deliberately kept few, rounded, and sourced only
# to widely-cited, non-controversial figures (RA 9003 itself, and the NSWMC's
# last commonly-cited nationwide diversion-rate assessment) — we do NOT
# fabricate a precise, current, per-region breakdown here, since no
# authoritative live dataset for that is wired into this app. The intent is
# to give viewers general national context next to this LGU's own real
# numbers, not to imply region-by-region performance data.
# ---------------------------------------------------------------------------
PH_REGIONS = [
    {"code": "NCR", "name": "National Capital Region", "lat": 14.5995, "lng": 120.9842},
    {"code": "CAR", "name": "Cordillera Administrative Region", "lat": 16.4023, "lng": 120.5960},
    {"code": "R1", "name": "Ilocos Region", "lat": 16.6159, "lng": 120.3209},
    {"code": "R2", "name": "Cagayan Valley", "lat": 17.6132, "lng": 121.7270},
    {"code": "R3", "name": "Central Luzon", "lat": 15.0349, "lng": 120.6850},
    {"code": "R4A", "name": "CALABARZON", "lat": 14.2117, "lng": 121.1653},
    {"code": "MIMAROPA", "name": "MIMAROPA", "lat": 13.4115, "lng": 121.1803},
    {"code": "R5", "name": "Bicol Region", "lat": 13.1391, "lng": 123.7438},
    {"code": "R6", "name": "Western Visayas", "lat": 10.7202, "lng": 122.5621},
    {"code": "R7", "name": "Central Visayas", "lat": 10.3157, "lng": 123.8854},
    {"code": "R8", "name": "Eastern Visayas", "lat": 11.2421, "lng": 125.0029},
    {"code": "R9", "name": "Zamboanga Peninsula", "lat": 7.8257, "lng": 123.4363},
    {"code": "R10", "name": "Northern Mindanao", "lat": 8.4822, "lng": 124.6472},
    {"code": "R11", "name": "Davao Region", "lat": 7.1907, "lng": 125.4553},
    {"code": "R12", "name": "SOCCSKSARGEN", "lat": 6.5031, "lng": 124.8467},
    {"code": "R13", "name": "Caraga", "lat": 8.9475, "lng": 125.5406},
    {"code": "BARMM", "name": "Bangsamoro Autonomous Region", "lat": 7.2231, "lng": 124.2452},
]

NATIONAL_IWM_CONTEXT = {
    "ra9003_diversion_target_pct": 25,
    "last_reported_national_avg_diversion_pct": 47,
    "last_reported_year": 2015,
    "avg_per_capita_generation_kg_day": 0.40,
    "note": (
        "RA 9003 (the Ecological Solid Waste Management Act) requires every "
        "LGU to divert at least 25% of its waste through recycling and "
        "composting. The most recent nationwide diversion figure widely "
        "cited by NSWMC/EMB dates to 2015; actual results vary a lot by LGU, "
        "so treat the national number as historical background rather than "
        "a current benchmark. This LGU's own rate below is live from this "
        "system."
    ),
    "source": "RA 9003 (2000); NSWMC/EMB nationwide reporting (most recent widely-cited figures, 2015).",
}


def generate_landfill_alerts(n: int = 12):
    """Synthetic alert log, as if auto-generated whenever a site crossed a threshold."""
    templates = [
        ("watch", "{site}: waste height reached {h}m, at the {pct}% mark of the certified safe working "
                   "height ({max}m). Flagged for ENRO site inspection."),
        ("watch", "{site}: saturation index reached {sat}% after sustained rainfall -- monitoring advised "
                   "before resuming active tipping."),
        ("critical", "{site}: saturation index reached {sat}% following heavy rainfall. Tipping suspended "
                     "pending drainage and slope inspection, per post-Binaliw safety protocol."),
        ("resolved", "{site}: waste relocated/graded, height brought back to {h}m. Advisory cleared."),
        ("watch", "{site}: benching interval deviation logged during routine inspection -- scheduled for "
                   "correction within 7 days."),
    ]
    alerts = []
    r = random.Random(3000)
    for i in range(n):
        site = r.choice(LANDFILL_SITES)
        level, tpl = r.choice(templates)
        days_ago = r.randint(0, 60)
        created = datetime.datetime.now() - datetime.timedelta(days=days_ago, hours=r.randint(0, 23))
        h = round(r.uniform(site["max_safe_height_m"] * 0.7, site["critical_height_m"]), 1)
        pct = int(100 * h / site["max_safe_height_m"])
        sat = round(r.uniform(90, 98), 1) if level == "critical" else round(r.uniform(70, 89), 1)
        message = tpl.format(site=site["name"], h=h, pct=pct, max=site["max_safe_height_m"], sat=sat)
        alerts.append({
            "id": f"alert-{i+1:03d}",
            "site_id": site["id"],
            "site_name": site["name"],
            "level": level,
            "message": message,
            "created_at": created.isoformat(),
        })
    return sorted(alerts, key=lambda a: a["created_at"], reverse=True)
