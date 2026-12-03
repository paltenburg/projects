-- Supabase: central development list. Apply in a dedicated project.
-- Set the access credential server-side after applying; never commit it.
-- auth_digest = SHA256(SHA256(access code bytes) encoded as lower-case hex).
begin;
create schema if not exists devlist_private;
revoke all on schema devlist_private from public, anon, authenticated;
create table if not exists devlist_private.state (
  id integer primary key check (id = 1),
  revision bigint not null default 0,
  items jsonb not null default '[]'::jsonb,
  updated_at timestamptz not null default now()
);
insert into devlist_private.state(id) values (1) on conflict do nothing;
create table if not exists devlist_private.access (
  id integer primary key check (id = 1),
  auth_digest text not null check (auth_digest ~ '^[0-9a-f]{64}$')
);
revoke all on all tables in schema devlist_private from public, anon, authenticated;
create or replace function public.ontwikkelpunten_sync(
  p_token text,
  p_expected_revision bigint default null,
  p_items jsonb default null
) returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  s devlist_private.state%rowtype;
begin
  if p_token is null or p_token !~ '^[0-9a-f]{64}$' or not exists (
    select 1 from devlist_private.access a
    where a.id = 1 and a.auth_digest =
      pg_catalog.encode(pg_catalog.sha256(pg_catalog.convert_to(p_token,'UTF8')),'hex')
  ) then
    raise sqlstate 'PT401' using message = 'Ongeldige toegangscode';
  end if;
  if p_items is null then
    select * into strict s from devlist_private.state where id = 1;
    return jsonb_build_object('ok',true,'revision',s.revision,'items',s.items,'updated_at',s.updated_at);
  end if;
  if p_expected_revision is null then
    raise sqlstate 'PT400' using message = 'Revisie ontbreekt';
  end if;
  if jsonb_typeof(p_items) <> 'array' or pg_column_size(p_items) > 524288 then
    raise sqlstate 'PT400' using message = 'Ongeldige lijst';
  end if;
  if jsonb_array_length(p_items) > 2000 then
    raise sqlstate 'PT400' using message = 'Te veel punten';
  end if;
  if exists (
    select 1 from jsonb_array_elements(p_items) as x(item)
    where jsonb_typeof(item) <> 'object'
      or coalesce(jsonb_typeof(item->'id'),'') <> 'string'
      or coalesce(jsonb_typeof(item->'text'),'') <> 'string'
      or length(item->>'id') not between 1 and 128
      or length(item->>'text') not between 1 and 4000
  ) or (select count(distinct item->>'id') from jsonb_array_elements(p_items) x(item)) <> jsonb_array_length(p_items)
  then
    raise sqlstate 'PT400' using message = 'Ongeldige of dubbele punten';
  end if;
  select * into strict s from devlist_private.state where id = 1 for update;
  if s.revision <> p_expected_revision then
    return jsonb_build_object('ok',false,'conflict',true,'revision',s.revision,'items',s.items,'updated_at',s.updated_at);
  end if;
  update devlist_private.state set items=p_items,revision=revision+1,updated_at=now()
    where id=1 returning * into s;
  return jsonb_build_object('ok',true,'revision',s.revision,'items',s.items,'updated_at',s.updated_at);
end;
$$;
revoke all on function public.ontwikkelpunten_sync(text,bigint,jsonb) from public;
grant execute on function public.ontwikkelpunten_sync(text,bigint,jsonb) to anon, authenticated;
commit;
-- Provision a new high-entropy shared code out of band. Insert only its double digest:
-- insert into devlist_private.access(id,auth_digest) values (1,'<SERVER_CONFIGURED_DIGEST>')
-- on conflict(id) do update set auth_digest=excluded.auth_digest;
