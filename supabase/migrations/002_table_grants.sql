grant usage on schema public to anon, authenticated;
grant select on public.programs, public.events to anon;
grant select, insert, update, delete on public.admins, public.programs, public.sources, public.verifications, public.events,
  public.contacts, public.change_proposals, public.subscribers, public.organizations to authenticated;
grant select on public.page_events to authenticated;
