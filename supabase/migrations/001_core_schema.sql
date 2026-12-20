-- Let Her Hoop: core schema
-- Public visitors can read published listings and dated events, and can submit forms
-- only through the submit_* functions below. They can never read or change other tables.
-- Admins (rows in public.admins, tied to a Supabase login) can do everything.

create extension if not exists citext;

-- Admins -------------------------------------------------------------------
create table public.admins (
  user_id    uuid primary key references auth.users on delete cascade,
  email      text not null,
  name       text,
  created_at timestamptz not null default now()
);

create or replace function public.is_admin() returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (select 1 from public.admins where user_id = (select auth.uid()));
$$;

-- Programs -----------------------------------------------------------------
create table public.programs (
  id             uuid primary key default gen_random_uuid(),
  slug           text unique not null,
  name           text not null,
  region         text not null,
  area           text,
  type_text      text,
  category       text not null,
  girls_offering text,
  girls_only     boolean not null default false,
  ages_text      text,
  levels         text[] not null default '{}',
  website        text,
  public_email   text,
  status         text not null default 'Unverified'
                 check (status in ('Active','Likely active','Unverified','Inactive')),
  status_text    text,
  last_confirmed_label text,
  evidence       text,
  source_url     text,
  featured_until date,
  claimed_by     uuid,
  published      boolean not null default true,
  created_at     timestamptz not null default now(),
  updated_at     timestamptz not null default now()
);
create index programs_region_idx on public.programs (region);

create table public.sources (
  id          uuid primary key default gen_random_uuid(),
  program_id  uuid not null references public.programs on delete cascade,
  url         text not null,
  kind        text,
  note        text,
  seen_at     date not null default current_date
);
create index sources_program_idx on public.sources (program_id);

create table public.verifications (
  id          uuid primary key default gen_random_uuid(),
  program_id  uuid not null references public.programs on delete cascade,
  checked_at  timestamptz not null default now(),
  checked_by  text not null,
  result      text not null check (result in ('confirmed_active','no_change','possibly_inactive','link_broken','changed','imported')),
  evidence    text,
  source_url  text
);
create index verifications_program_idx on public.verifications (program_id);

create table public.events (
  id          uuid primary key default gen_random_uuid(),
  key         text unique not null,
  program_id  uuid not null references public.programs on delete cascade,
  kind        text not null check (kind in ('tryout','registration','deadline','camp','clinic','season')),
  title       text not null,
  starts_on   date not null,
  ends_on     date not null,
  time_text   text,
  ages_text   text,
  girls_only  boolean not null default false,
  location    text,
  source_url  text not null,
  checked_on  date not null default current_date,
  verified    boolean not null default true,
  created_at  timestamptz not null default now(),
  check (ends_on >= starts_on)
);
create index events_program_idx on public.events (program_id);
create index events_dates_idx on public.events (starts_on, ends_on);

-- People who write in (program updates, suggestions, claims) -----------------
create table public.contacts (
  id               uuid primary key default gen_random_uuid(),
  name             text,
  email            citext not null,
  role             text,
  email_verified   boolean not null default false,
  newsletter_optin boolean not null default false,
  created_at       timestamptz not null default now()
);
create index contacts_email_idx on public.contacts (email);

-- The review queue ------------------------------------------------------------
create table public.change_proposals (
  id           uuid primary key default gen_random_uuid(),
  program_id   uuid references public.programs on delete set null,
  program_name text,
  contact_id   uuid references public.contacts on delete set null,
  submitted_by text not null,
  kind         text not null check (kind in ('new_program','update','status_change','tryout_date','claim','report_problem')),
  changes      jsonb not null default '{}',
  details      text,
  source_url   text,
  evidence     text,
  confidence   text check (confidence in ('high','medium','low')),
  state        text not null default 'pending'
               check (state in ('pending','auto_approved','approved','rejected','needs_info')),
  reviewed_by  text,
  review_note  text,
  reviewed_at  timestamptz,
  created_at   timestamptz not null default now()
);
create index proposals_state_idx on public.change_proposals (state, created_at);
create index proposals_program_idx on public.change_proposals (program_id);
create index proposals_contact_idx on public.change_proposals (contact_id);

-- Families: parent email + region + level only. Never anything about a child.
create table public.subscribers (
  id           uuid primary key default gen_random_uuid(),
  email        citext unique not null,
  region       text not null,
  level        text,
  wants_alerts boolean not null default true,
  wants_newsletter boolean not null default false,
  confirmed    boolean not null default false,
  unsubscribed boolean not null default false,
  created_at   timestamptz not null default now()
);

create table public.organizations (
  id                 uuid primary key default gen_random_uuid(),
  name               text not null,
  contact_id         uuid references public.contacts on delete set null,
  verified_owner     boolean not null default false,
  stripe_customer_id text,
  plan               text not null default 'free' check (plan in ('free','tryout_boost','featured','county_sponsor')),
  plan_ends          date,
  created_at         timestamptz not null default now()
);
create index organizations_contact_idx on public.organizations (contact_id);
alter table public.programs add constraint programs_claimed_by_fkey foreign key (claimed_by) references public.organizations on delete set null;
create index programs_claimed_by_idx on public.programs (claimed_by);

-- Anonymous listing views and clicks (no names, emails or IP addresses)
create table public.page_events (
  id          bigint generated always as identity primary key,
  program_id  uuid references public.programs on delete cascade,
  kind        text not null check (kind in ('listing_view','site_click','search','alert_signup','update_sent')),
  detail      text,
  created_at  timestamptz not null default now()
);
create index page_events_program_idx on public.page_events (program_id, kind, created_at);

-- Row-level security ---------------------------------------------------------
alter table public.admins           enable row level security;
alter table public.programs         enable row level security;
alter table public.sources          enable row level security;
alter table public.verifications    enable row level security;
alter table public.events           enable row level security;
alter table public.contacts         enable row level security;
alter table public.change_proposals enable row level security;
alter table public.subscribers      enable row level security;
alter table public.organizations    enable row level security;
alter table public.page_events      enable row level security;

create policy "public reads published programs" on public.programs for select to anon, authenticated using (published);
create policy "public reads verified events" on public.events for select to anon, authenticated using (verified);

create policy "admins manage admins"        on public.admins           for all to authenticated using ((select public.is_admin())) with check ((select public.is_admin()));
create policy "admins manage programs"      on public.programs         for all to authenticated using ((select public.is_admin())) with check ((select public.is_admin()));
create policy "admins manage sources"       on public.sources          for all to authenticated using ((select public.is_admin())) with check ((select public.is_admin()));
create policy "admins manage verifications" on public.verifications    for all to authenticated using ((select public.is_admin())) with check ((select public.is_admin()));
create policy "admins manage events"        on public.events           for all to authenticated using ((select public.is_admin())) with check ((select public.is_admin()));
create policy "admins manage contacts"      on public.contacts         for all to authenticated using ((select public.is_admin())) with check ((select public.is_admin()));
create policy "admins manage proposals"     on public.change_proposals for all to authenticated using ((select public.is_admin())) with check ((select public.is_admin()));
create policy "admins manage subscribers"   on public.subscribers      for all to authenticated using ((select public.is_admin())) with check ((select public.is_admin()));
create policy "admins manage organizations" on public.organizations    for all to authenticated using ((select public.is_admin())) with check ((select public.is_admin()));
create policy "admins read page events"     on public.page_events      for select to authenticated using ((select public.is_admin()));

-- Form functions: the only way visitors can write -----------------------------
create or replace function public.submit_listing_update(
  p_kind text, p_program_slug text, p_program_name text, p_details text, p_source_url text,
  p_name text, p_email text, p_role text, p_newsletter boolean default false
) returns uuid
language plpgsql security definer set search_path = '' as $$
declare v_contact uuid; v_program uuid; v_id uuid;
begin
  if p_kind not in ('new_program','update','claim','report_problem','tryout_date') then raise exception 'bad kind'; end if;
  if p_email is null or p_email !~* '^[^@\s]+@[^@\s]+\.[^@\s]+$' or length(p_email) > 254 then raise exception 'bad email'; end if;
  if coalesce(length(p_details),0) > 4000 or coalesce(length(p_source_url),0) > 1000
     or coalesce(length(p_name),0) > 200 or coalesce(length(p_program_name),0) > 300 or coalesce(length(p_role),0) > 100 then
    raise exception 'too long';
  end if;
  select id into v_program from public.programs where slug = p_program_slug;
  insert into public.contacts (name, email, role, newsletter_optin)
    values (nullif(trim(p_name),''), lower(trim(p_email)), nullif(trim(p_role),''), coalesce(p_newsletter,false))
    returning id into v_contact;
  insert into public.change_proposals (program_id, program_name, contact_id, submitted_by, kind, details, source_url)
    values (v_program, coalesce(nullif(trim(p_program_name),''), (select name from public.programs where id = v_program)),
            v_contact, 'public', p_kind, nullif(trim(p_details),''), nullif(trim(p_source_url),''))
    returning id into v_id;
  insert into public.page_events (program_id, kind) values (v_program, 'update_sent');
  return v_id;
end $$;

create or replace function public.subscribe(p_email text, p_region text, p_level text, p_newsletter boolean default true)
returns void language plpgsql security definer set search_path = '' as $$
begin
  if p_email is null or p_email !~* '^[^@\s]+@[^@\s]+\.[^@\s]+$' or length(p_email) > 254 then raise exception 'bad email'; end if;
  if coalesce(length(p_region),0) not between 1 and 80 or coalesce(length(p_level),0) > 40 then raise exception 'bad region'; end if;
  insert into public.subscribers (email, region, level, wants_newsletter)
    values (lower(trim(p_email)), p_region, nullif(p_level,''), coalesce(p_newsletter,true))
  on conflict (email) do update set region = excluded.region, level = excluded.level,
    wants_newsletter = public.subscribers.wants_newsletter or excluded.wants_newsletter, unsubscribed = false;
  insert into public.page_events (kind, detail) values ('alert_signup', p_region);
end $$;

create or replace function public.log_page_event(p_kind text, p_program_slug text default null, p_detail text default null)
returns void language plpgsql security definer set search_path = '' as $$
begin
  if p_kind not in ('listing_view','site_click','search') then return; end if;
  insert into public.page_events (program_id, kind, detail)
    values ((select id from public.programs where slug = p_program_slug), p_kind, left(p_detail, 120));
end $$;

revoke all on function public.submit_listing_update(text,text,text,text,text,text,text,text,boolean) from public;
revoke all on function public.subscribe(text,text,text,boolean) from public;
revoke all on function public.log_page_event(text,text,text) from public;
revoke all on function public.is_admin() from public;
grant execute on function public.submit_listing_update(text,text,text,text,text,text,text,text,boolean) to anon, authenticated;
grant execute on function public.subscribe(text,text,text,boolean) to anon, authenticated;
grant execute on function public.log_page_event(text,text,text) to anon, authenticated;
grant execute on function public.is_admin() to authenticated;

-- Keep updated_at current
create or replace function public.touch_updated_at() returns trigger
language plpgsql set search_path = '' as $$ begin new.updated_at = now(); return new; end $$;
create trigger programs_touch before update on public.programs for each row execute function public.touch_updated_at();
