alter table public.restaurants
add column if not exists visit_dates jsonb not null default '[]';

update public.restaurants
set visit_dates = jsonb_build_array(visit_date::text)
where visit_date is not null and visit_dates = '[]'::jsonb;

notify pgrst, 'reload schema';
