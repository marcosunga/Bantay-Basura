-- ============================================================================
-- BANTAY BASURA — Integrated Waste Management (IWM) System
-- Supabase / PostgreSQL schema
-- Run this in the Supabase SQL editor (Project > SQL Editor > New query)
-- ============================================================================

create extension if not exists "uuid-ossp";

-- ----------------------------------------------------------------------------
-- 1. Local government reference data
-- ----------------------------------------------------------------------------
create table if not exists barangays (
    id            uuid primary key default uuid_generate_v4(),
    name          text not null unique,
    district      text,
    population    integer not null default 0,
    households    integer not null default 0,
    area_sq_km    numeric(10,2),
    created_at    timestamptz not null default now()
);

-- ----------------------------------------------------------------------------
-- 2. Daily / weekly collection records logged by haulers or barangay ENRO staff
-- ----------------------------------------------------------------------------
create table if not exists waste_collection_data (
    id              uuid primary key default uuid_generate_v4(),
    barangay_id     uuid references barangays(id) on delete set null,
    collection_date date not null,
    waste_type      text not null check (waste_type in ('biodegradable','recyclable','residual','special')),
    weight_kg       numeric(10,2) not null check (weight_kg >= 0),
    collected_by    text,                       -- hauler / MRF / truck plate
    trucks_deployed integer default 1,
    notes           text,
    created_at      timestamptz not null default now()
);

create index if not exists idx_wcd_date on waste_collection_data (collection_date);
create index if not exists idx_wcd_type on waste_collection_data (waste_type);
create index if not exists idx_wcd_barangay on waste_collection_data (barangay_id);

-- ----------------------------------------------------------------------------
-- 3. Citizen-submitted reports (illegal dumping, missed collection, overflow)
-- ----------------------------------------------------------------------------
create table if not exists waste_reports (
    id              uuid primary key default uuid_generate_v4(),
    reporter_name   text,
    contact_number  text,
    barangay_id     uuid references barangays(id) on delete set null,
    category        text not null check (category in ('illegal_dumping','missed_collection','overflowing_bin','burning','landfill_hazard','other')),
    description     text not null,
    photo_url       text,
    latitude        numeric(9,6),
    longitude       numeric(9,6),
    status          text not null default 'pending' check (status in ('pending','acknowledged','in_progress','resolved')),
    created_at      timestamptz not null default now(),
    resolved_at     timestamptz
);

create index if not exists idx_reports_status on waste_reports (status);
create index if not exists idx_reports_created on waste_reports (created_at desc);

-- ----------------------------------------------------------------------------
-- 4. Diversion / compliance targets (RA 9003 requires LGUs to divert waste
--    from disposal facilities through segregation, composting, recycling)
-- ----------------------------------------------------------------------------
create table if not exists diversion_targets (
    id              uuid primary key default uuid_generate_v4(),
    year            integer not null unique,
    target_percent  numeric(5,2) not null default 25.00
);

-- ----------------------------------------------------------------------------
-- 5. Chatbot conversation logs (for QA + future retraining of intents)
-- ----------------------------------------------------------------------------
create table if not exists chatbot_logs (
    id           uuid primary key default uuid_generate_v4(),
    session_id   text not null,
    message      text not null,
    response     text not null,
    intent       text,
    created_at   timestamptz not null default now()
);

create index if not exists idx_chatlogs_session on chatbot_logs (session_id);

-- ----------------------------------------------------------------------------
-- 6. Landfill Safety Monitor
--    Added after the January 8, 2026 Binaliw landfill collapse in Cebu City
--    (36 fatalities), where MGB investigators cited excessive waste height,
--    inadequate slope benching, and rain-driven oversaturation as
--    contributing factors. Lets the ENRO office log a reading per disposal
--    site (manually, or from a future sensor feed) and auto-flag when a
--    threshold is crossed rather than relying on ad hoc inspection.
-- ----------------------------------------------------------------------------
create table if not exists landfill_sites (
    id                  uuid primary key default uuid_generate_v4(),
    name                text not null,
    barangay_id         uuid references barangays(id) on delete set null,
    max_safe_height_m   numeric(6,2) not null default 15.00,
    critical_height_m   numeric(6,2) not null default 20.00,
    bench_interval_m    numeric(6,2) not null default 6.00,
    max_workers_onsite  integer not null default 40,
    created_at          timestamptz not null default now()
);

create table if not exists landfill_safety_readings (
    id                  uuid primary key default uuid_generate_v4(),
    site_id             uuid references landfill_sites(id) on delete cascade,
    height_m            numeric(6,2) not null,
    slope_deg           numeric(5,2),
    saturation_pct      numeric(5,2) not null check (saturation_pct between 0 and 100),
    rainfall_72h_mm     numeric(7,2),
    benching_compliant  boolean not null default true,
    workers_onsite      integer not null default 0,
    status              text not null check (status in ('safe','watch','critical')),
    recorded_by         text,                      -- ENRO staff / device ID
    as_of               timestamptz not null default now()
);

create index if not exists idx_landfill_readings_site on landfill_safety_readings (site_id);
create index if not exists idx_landfill_readings_asof on landfill_safety_readings (as_of desc);

create table if not exists landfill_safety_alerts (
    id           uuid primary key default uuid_generate_v4(),
    site_id      uuid references landfill_sites(id) on delete cascade,
    level        text not null check (level in ('watch','critical','resolved')),
    message      text not null,
    created_at   timestamptz not null default now()
);

create index if not exists idx_landfill_alerts_created on landfill_safety_alerts (created_at desc);

-- ----------------------------------------------------------------------------
-- Row Level Security
-- ----------------------------------------------------------------------------
alter table barangays enable row level security;
alter table waste_collection_data enable row level security;
alter table waste_reports enable row level security;
alter table diversion_targets enable row level security;
alter table chatbot_logs enable row level security;
alter table landfill_sites enable row level security;
alter table landfill_safety_readings enable row level security;
alter table landfill_safety_alerts enable row level security;

-- Public (anon) read access to aggregated / reference data for the dashboard
create policy "public read barangays" on barangays for select using (true);
create policy "public read collection data" on waste_collection_data for select using (true);
create policy "public read diversion targets" on diversion_targets for select using (true);

-- Landfill safety status is public-interest information -- residents near a
-- site should be able to see current status, same as the dashboard.
create policy "public read landfill sites" on landfill_sites for select using (true);
create policy "public read landfill readings" on landfill_safety_readings for select using (true);
create policy "public read landfill alerts" on landfill_safety_alerts for select using (true);
-- Inserts (new readings/alerts) are written by the Flask backend using the
-- Supabase service role key, which bypasses RLS -- not exposed to anon users.

-- Anyone can file a citizen report and read the public status of reports
create policy "public insert reports" on waste_reports for insert with check (true);
create policy "public read reports" on waste_reports for select using (true);

-- Chatbot logs: insert-only from the app (service role handles reads for QA)
create policy "public insert chat logs" on chatbot_logs for insert with check (true);

-- NOTE: waste_collection_data inserts/updates are done by the Flask backend
-- using the Supabase *service role* key (bypasses RLS) — see db/supabase_client.py.
