create table if not exists public.restaurants (
 id uuid primary key,
 status text not null check (status in ('VISITED','WISHLIST')),
 place_id text unique,
 name text not null,
 address text default '',
 lat double precision,
 lng double precision,
 google_rating double precision,
 summary text default '',
 visit_date date,
 rating numeric check (rating between 1 and 5 and mod(rating * 2, 1) = 0),
 categories jsonb not null default '[]',
 wishlist_note text default '',
 review text default '',
 photos jsonb not null default '[]',
 created_at timestamptz not null default now(),
 check (status <> 'VISITED' or (visit_date is not null and rating is not null))
);
alter table public.restaurants enable row level security;
alter table public.restaurants add column if not exists visit_dates jsonb not null default '[]';
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('food-photos','food-photos',false,10485760,array['image/jpeg','image/png','image/webp'])
on conflict (id) do nothing;
