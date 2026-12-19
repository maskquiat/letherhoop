-- Let Her Hoop: database schema (draft, not yet applied)
-- Public can read published listings and submit forms. Agents submit proposals
-- through an Edge Function with their own key. Only admins change live data.

create table programs (
  id            uuid primary key default gen_random_uuid(),
  slug          text unique not null,            -- used for program page URLs
  name          text not null,
  region        text not null,                   -- e.g. Mid-Hudson
  county        text,
  town          text,
  category      text not null,                   -- AAU / travel club, Rec league, CYO, Training, Camp or clinic, Town travel
  girls_offering text,                           -- Girls-only, Girls teams, Co-ed ...
  girls_only    boolean not null default false,
  levels        text[] default '{}',             -- Elementary, Middle school, High school
  ages_text     text,
  website       text,
  social_links  text[] default '{}',
  public_email  text,                            -- the program's public contact only
  status        text not null default 'unverified'
                check (status in ('active','likely_active','unverified','inactive')),
  last_confirmed date,
  last_confirmed_label text,                     -- e.g. "2026-27 season"
  featured_until date,                           -- set by Stripe webhook, never by agents
  claimed_by    uuid,                            -- organization account that claimed it
  published     boolean not null default true,
  created_at    timestamptz default now(),
  updated_at    timestamptz default now()
);

-- Every fact links to where it came from
create table sources (
  id          uuid primary key default gen_random_uuid(),
  program_id  uuid references programs on delete cascade,
  url         text not null,
  kind        text,                              -- official_site, league_site, news, social, directory
  note        text,
  seen_at     date not null default current_date
);

-- Dated log of every check, by an agent or a person
create table verifications (
  id          uuid primary key default gen_random_uuid(),
  program_id  uuid references programs on delete cascade,
  checked_at  timestamptz default now(),
  checked_by  text not null,                     -- 'agent:claude', 'agent:muse', 'human:ken'
  result      text not null check (result in ('confirmed_active','no_change','possibly_inactive','link_broken','changed')),
  evidence    text,
  source_url  text
);

-- The queue that agents and the public write to
create table change_proposals (
  id          uuid primary key default gen_random_uuid(),
  program_id  uuid references programs on delete cascade,  -- null = new program
  submitted_by text not null,                    -- agent name, 'public', or org id
  kind        text not null check (kind in ('new_program','update','status_change','tryout_date','report_problem')),
  changes     jsonb not null,                    -- field -> new value
  source_url  text,
  evidence    text,
  confidence  numeric check (confidence between 0 and 1),
  state       text not null default 'pending'
              check (state in ('pending','auto_approved','approved','rejected','needs_info')),
  reviewed_by text,
  reviewed_at timestamptz,
  created_at  timestamptz default now()
);

-- Tryouts, registration windows and camps (powers alerts and the calendar)
create table events (
  id          uuid primary key default gen_random_uuid(),
  program_id  uuid references programs on delete cascade,
  kind        text check (kind in ('tryout','registration','camp','clinic','season')),
  title       text,
  starts_on   date,
  ends_on     date,
  levels      text[] default '{}',
  url         text,
  verified    boolean default false
);

-- Families: parent email + region + level only. Never anything about a child.
create table subscribers (
  id          uuid primary key default gen_random_uuid(),
  email       text unique not null,
  region      text not null,
  level       text,
  confirmed   boolean default false,             -- double opt-in
  unsubscribed boolean default false,
  created_at  timestamptz default now()
);

-- Program directors who claim listings and buy plans
create table organizations (
  id          uuid primary key default gen_random_uuid(),
  name        text not null,
  contact_email text not null,
  verified_owner boolean default false,          -- a person confirmed they run the program
  stripe_customer_id text,
  plan        text check (plan in ('free','tryout_boost','featured','county_sponsor')) default 'free',
  plan_ends   date,
  created_at  timestamptz default now()
);

-- Row-level security: the public reads published programs and can only insert into
-- change_proposals (kind = new_program/report_problem) and subscribers.
alter table programs enable row level security;
alter table sources enable row level security;
alter table verifications enable row level security;
alter table change_proposals enable row level security;
alter table events enable row level security;
alter table subscribers enable row level security;
alter table organizations enable row level security;

create policy "public reads published programs" on programs for select using (published);
create policy "public reads sources" on sources for select using (true);
create policy "public reads verified events" on events for select using (verified);
create policy "public suggests programs" on change_proposals for insert
  with check (submitted_by = 'public' and kind in ('new_program','report_problem') and state = 'pending');
create policy "public subscribes" on subscribers for insert with check (confirmed = false);

-- Auto-approve rules (run in the agent Edge Function, documented here):
--  * tryout_date or last_confirmed update where source_url is on the program's own website domain
--    and confidence >= 0.8  -> auto_approved, logged in verifications
--  * link_broken checks -> logged only, no listing change
--  * everything else (new_program, status_change to inactive, contact/price changes,
--    social-media-only sources, confidence < 0.8) -> pending for human review
