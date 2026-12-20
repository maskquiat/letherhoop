alter table public.programs add column lat double precision, add column lng double precision,
  add column geo_level text check (geo_level in ('town','county'));
-- Values were filled from programs.json (town or county centers from US ZIP code data).
