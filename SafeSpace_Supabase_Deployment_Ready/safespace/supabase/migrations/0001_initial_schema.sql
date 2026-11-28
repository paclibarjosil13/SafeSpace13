-- SafeSpace initial Supabase schema. Run in Supabase SQL Editor.
create extension if not exists pgcrypto;

create table if not exists public.users (
  id uuid primary key,
  display_name text not null check (length(trim(display_name)) between 1 and 120),
  email text not null unique,
  role text not null check (role in ('admin','guidance_staff')),
  active boolean not null default true,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.bullying_reports (
  id uuid primary key default gen_random_uuid(),
  reference_code text not null unique,
  reporter_type text not null check (reporter_type in ('student','parent_guardian','staff','other')),
  is_anonymous boolean not null default false,
  reporter_name text,
  reporter_contact text,
  incident_date date not null,
  incident_location text,
  incident_category text not null check (incident_category in ('physical','verbal','social_exclusion','cyberbullying','harassment','discrimination','property_damage','other')),
  description text not null,
  evidence_file_metadata text,
  people_involved text,
  witness_details text,
  urgency_level text not null check (urgency_level in ('low','medium','high')),
  status text not null default 'new' check (status in ('new','under_review','action_planned','resolved','closed')),
  assigned_staff_id uuid references public.users(id) on delete set null,
  submission_key_hash text unique,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint anonymous_name_optional check (is_anonymous or reporter_name is not null)
);

create table if not exists public.interventions (
  id uuid primary key default gen_random_uuid(),
  report_id uuid not null references public.bullying_reports(id) on delete cascade,
  handled_by_user_id uuid not null references public.users(id) on delete restrict,
  action_type text not null check (action_type in ('counseling_session','parent_contact','mediation','monitoring','check_in','referral','policy_review','other')),
  action_notes text not null,
  action_date date not null,
  next_follow_up_date date,
  created_at timestamptz not null default now()
);

create index if not exists idx_reports_created_at on public.bullying_reports(created_at desc);
create index if not exists idx_reports_status on public.bullying_reports(status);
create index if not exists idx_reports_category on public.bullying_reports(incident_category);
create index if not exists idx_reports_urgency on public.bullying_reports(urgency_level);
create index if not exists idx_reports_incident_date on public.bullying_reports(incident_date);
create index if not exists idx_interventions_report on public.interventions(report_id);
create index if not exists idx_interventions_handler on public.interventions(handled_by_user_id);

-- All browser access is denied. Flask uses the service-role key server-side only.
alter table public.users enable row level security;
alter table public.bullying_reports enable row level security;
alter table public.interventions enable row level security;
revoke all on public.users, public.bullying_reports, public.interventions from anon, authenticated;
