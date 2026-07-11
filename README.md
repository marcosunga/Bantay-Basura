# Bantay Basura — Integrated Waste Management (IWM) System

A working, end-to-end IWM system for a Philippine LGU: a live dashboard, a
transparent predictive-analytics model for waste volumes, a rule-based
chatbot for resident questions (RA 9003, segregation, schedules, composting),
and a citizen reporting tool for illegal dumping, missed collections, and
overflowing bins.

Built with **Flask (Python)** on the backend, **plain HTML/CSS/JS + Chart.js**
on the frontend, and **Supabase (Postgres)** for storage — with a built-in
offline demo dataset so the whole thing runs immediately, before any
database is connected.

---

## 1. What's included

| Page | Route | Purpose |
|---|---|---|
| Home | `/` | Orientation + quick manifest snapshot |
| Dashboard | `/dashboard` | KPIs, waste-type volumes, diversion rate vs. RA 9003 target, per-barangay ledger |
| Predictive Analytics | `/predictive` | 6-month forecast per waste type (Holt's linear trend + seasonal index), disposal-capacity runway estimate |
| Landfill Safety Monitor | `/landfill-safety` | Waste height, slope, rainfall-saturation, and benching-compliance tracking per disposal site, with auto-generated advisories — added after the January 2026 Binaliw landfill collapse in Cebu City |
| Basura Bot | `/chatbot` | Chatbot for segregation, schedules, composting, RA 9003, illegal dumping, and landfill-safety questions |
| File a Report | `/reports` | Citizen reporting form (illegal dumping, missed collection, overflowing bin, burning, landfill hazard) + recent reports feed |
| Learn RA 9003 | `/education` | Plain-language explainer of the law, composting how-to, and disposal-site safety context |

Backend API (used by the pages above, and reusable by a future mobile app):

```
GET  /api/dashboard/summary
GET  /api/predict/forecast?horizon=6&remaining_capacity_tons=1200
GET  /api/landfill/status
GET  /api/landfill/history?site_id=site-01&days=90
GET  /api/landfill/alerts?limit=30
GET  /api/landfill/sites
POST /api/chatbot            { "message": "...", "session_id": "..." }
GET  /api/reports?status=pending
POST /api/reports             { "category", "description", "barangay", ... }
```

---

## 2. Quick start (runs without any setup, using the built-in demo dataset)

```bash
git clone https://github.com/YOUR-ORG/bantay-basura.git
cd bantay-basura
python -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
python app.py
```

Open `http://localhost:5000`. Every page and API route works immediately —
`db/local_store.py` generates a deterministic, realistic 30-month dataset
(seasonality, urbanization growth, a simulated segregation-program effect)
so you can evaluate the Dashboard and Predictive pages before wiring up a
real database.

---

## 3. Connecting a real Supabase project

1. Create a project at [supabase.com](https://supabase.com).
2. Open **SQL Editor** → paste the contents of `db/schema.sql` → run it.
   This creates `barangays`, `waste_collection_data`, `waste_reports`,
   `diversion_targets`, and `chatbot_logs`, with row-level security enabled.
3. Go to **Project Settings → API** and copy:
   - `Project URL` → `SUPABASE_URL`
   - `anon public` key → `SUPABASE_ANON_KEY`
   - `service_role` key → `SUPABASE_SERVICE_KEY` (keep this secret — it's
     used server-side only, never sent to the browser)
4. Paste these into your `.env` file.
5. (Optional) Seed realistic historical data so the dashboard isn't empty on
   day one:
   ```bash
   python -m db.seed_data
   ```
   Edit `BARANGAYS` in `db/local_store.py` first to match your LGU's actual
   barangays and populations.
6. Restart the app — it will now read and write through Supabase instead of
   the local demo dataset automatically (`db/supabase_client.py` detects
   valid credentials).

Real hauler/ENRO staff can log daily collection weights directly into the
`waste_collection_data` table (via Supabase's Table Editor, a spreadsheet
import, or a future data-entry page) — the Dashboard and Predictive pages
pick up new rows automatically.

---

## 3.5 Landfill Safety Monitor — what it is and why it's here

On January 8, 2026, a roughly 35-meter waste mound collapsed at the Binaliw
sanitary landfill in Cebu City, killing 36 workers and residents and
injuring 18 others. A Mines and Geosciences Bureau review pointed to
rain-driven oversaturation of the waste mass and gaps in slope engineering
— including insufficient benching (terracing) at safe intervals — as
contributing factors; nearby residents and workers had also raised safety
concerns about the pile's height before the collapse.
([Background ↗](https://en.wikipedia.org/wiki/2026_Binaliw_landslide))

The `/landfill-safety` page tracks the same class of risk factors at an
LGU's own disposal site(s) — waste height, slope angle, rainfall
saturation, worker headcount, and benching compliance — against
configurable thresholds, and logs an automatic advisory the moment one is
crossed, rather than relying solely on scheduled inspections. It also adds
a `landfill_hazard` category to citizen reporting, so residents or workers
can flag visible cracks, unusual pile height, or standing water directly.

**Data in this module is synthetic/demo by default** (see
`db/local_store.py`, `LANDFILL_SITES` + `generate_landfill_*` functions),
same as the rest of the dashboard. `db/schema.sql` includes
`landfill_sites`, `landfill_safety_readings`, and `landfill_safety_alerts`
tables for LGUs that want to log real readings (manually, or eventually
from sensors) once a Supabase project is connected.

**Important:** the height/saturation thresholds shipped here are
illustrative demo defaults loosely informed by factors cited in
post-Binaliw reporting — they are *not* a substitute for a certified
geotechnical engineer's actual slope-stability design for any real site.
Edit `LANDFILL_SITES` in `db/local_store.py` (or the `landfill_sites`
table) to match your facility's real engineering-certified limits before
relying on this for anything beyond a demo.

---

## 4. Enabling the LLM fallback for Basura Bot (optional)

The chatbot works fully offline using the curated knowledge base in
`chatbot/knowledge_base.py`. If you want it to handle questions outside that
scope, set `ANTHROPIC_API_KEY` in `.env` — the bot will then ask the model a
tightly-scoped question only when no rule-based match is confident, and
still logs every exchange to `chatbot_logs` for the ENRO office to review.

---

## 5. Project structure

```
bantay-basura/
├── app.py                   # Flask routes (pages + JSON API)
├── config.py                 # Env-driven configuration
├── requirements.txt
├── .env.example
├── db/
│   ├── schema.sql             # Supabase/Postgres schema + RLS policies
│   ├── supabase_client.py     # Client wrapper w/ offline fallback
│   ├── local_store.py         # Deterministic synthetic dataset (demo mode)
│   ├── repository.py          # Data access layer used by app.py
│   └── seed_data.py            # One-time script to seed a real Supabase project
├── ml/
│   └── forecasting.py          # Holt's linear trend + seasonal forecasting
├── chatbot/
│   ├── knowledge_base.py       # Curated IWM intents & answers
│   └── engine.py                # Keyword-matching engine + optional LLM fallback
├── templates/                  # Jinja2 HTML pages (base.html + one per route)
├── static/
│   ├── css/style.css           # Design system (white/red, manifest-ticket motif)
│   └── js/                     # Per-page frontend logic (fetches the API above)
└── .github/workflows/ci.yml    # Boots the app and hits every route on push
```

---

## 6. Deploying

- **Render / Railway / Fly.io**: point the build at this repo, set the start
  command to `gunicorn app:app`, and add the same environment variables from
  `.env.example` in the platform's dashboard.
- **GitHub**: push this repo as-is; `.github/workflows/ci.yml` will install
  dependencies and smoke-test every route on each push to `main`.

---

## 7. Design notes

The visual language deliberately borrows from a waste-collection **manifest /
logistics ticket** — a perforated left edge, mono-spaced data, and an
ink-stamp badge for the diversion-rate figure — rather than a generic
dashboard template, while staying inside the requested white-and-red
palette (`#FCFBF8` paper, `#C8102E` primary red, `#1A1815` ink for
structure only). Typography pairs a condensed civic-signage display face
(Oswald) with Inter for body text and IBM Plex Mono for data figures.
