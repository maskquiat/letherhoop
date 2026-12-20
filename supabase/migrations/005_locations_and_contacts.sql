create table public.program_locations (
  id uuid primary key default gen_random_uuid(),
  program_id uuid not null references public.programs on delete cascade,
  town text not null, venue text, address text,
  roles text[] not null default '{}', is_home boolean not null default false,
  lat double precision, lng double precision,
  geo_level text check (geo_level in ('town','county','address')),
  active boolean not null default true,
  created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);
create index program_locations_program_idx on public.program_locations (program_id);
create unique index program_locations_one_home on public.program_locations (program_id) where is_home and active;
alter table public.program_locations enable row level security;
create policy "public reads locations of published programs" on public.program_locations for select to anon, authenticated
  using (active and exists (select 1 from public.programs p where p.id = program_id and p.published));
create policy "admins manage locations" on public.program_locations for all to authenticated
  using ((select private.is_admin())) with check ((select private.is_admin()));
grant select on public.program_locations to anon;
grant select, insert, update, delete on public.program_locations to authenticated;
create trigger program_locations_touch before update on public.program_locations for each row execute function public.touch_updated_at();

alter table public.events add column location_id uuid references public.program_locations on delete set null;
create index events_location_idx on public.events (location_id);
alter table public.programs add column phone text;

alter table public.page_events drop constraint page_events_kind_check;
alter table public.page_events add constraint page_events_kind_check
  check (kind in ('listing_view','site_click','email_click','phone_click','social_click','search','alert_signup','update_sent'));

create or replace function public.log_page_event(p_kind text, p_program_slug text default null, p_detail text default null)
returns void language plpgsql security definer set search_path = '' as $$
begin
  if p_kind not in ('listing_view','site_click','email_click','phone_click','social_click','search') then return; end if;
  insert into public.page_events (program_id, kind, detail)
    values ((select id from public.programs where slug = p_program_slug), p_kind, left(p_detail, 120));
end $$;

drop function public.submit_listing_update(text,text,text,text,text,text,text,text,boolean);
create function public.submit_listing_update(
  p_kind text, p_program_slug text, p_program_name text, p_details text, p_source_url text,
  p_name text, p_email text, p_role text, p_newsletter boolean default false, p_changes jsonb default '{}'::jsonb
) returns uuid
language plpgsql security definer set search_path = '' as $$
declare v_contact uuid; v_program uuid; v_id uuid;
begin
  if p_kind not in ('new_program','update','claim','report_problem','tryout_date') then raise exception 'bad kind'; end if;
  if p_email is null or p_email !~* '^[^@\s]+@[^@\s]+\.[^@\s]+$' or length(p_email) > 254 then raise exception 'bad email'; end if;
  if coalesce(length(p_details),0) > 4000 or coalesce(length(p_source_url),0) > 1000
     or coalesce(length(p_name),0) > 200 or coalesce(length(p_program_name),0) > 300 or coalesce(length(p_role),0) > 100
     or length(coalesce(p_changes,'{}'::jsonb)::text) > 4000 or jsonb_typeof(coalesce(p_changes,'{}'::jsonb)) <> 'object' then
    raise exception 'too long';
  end if;
  select id into v_program from public.programs where slug = p_program_slug;
  insert into public.contacts (name, email, role, newsletter_optin)
    values (nullif(trim(p_name),''), lower(trim(p_email)), nullif(trim(p_role),''), coalesce(p_newsletter,false))
    returning id into v_contact;
  insert into public.change_proposals (program_id, program_name, contact_id, submitted_by, kind, details, source_url, changes)
    values (v_program, coalesce(nullif(trim(p_program_name),''), (select name from public.programs where id = v_program)),
            v_contact, 'public', p_kind, nullif(trim(p_details),''), nullif(trim(p_source_url),''), coalesce(p_changes,'{}'::jsonb))
    returning id into v_id;
  insert into public.page_events (program_id, kind) values (v_program, 'update_sent');
  return v_id;
end $$;
revoke all on function public.submit_listing_update(text,text,text,text,text,text,text,text,boolean,jsonb) from public;
grant execute on function public.submit_listing_update(text,text,text,text,text,text,text,text,boolean,jsonb) to anon, authenticated;
-- Data: 133 locations and 69 program websites loaded from programs.json (tools/locations.py), Dec 20, 2026.
