-- Several places per program (home base, practice gyms, camps), contact fields,
-- new click types, and location changes carried in the update form.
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
-- (full statement set applied through Supabase; see chat log Dec 20, 2026)
