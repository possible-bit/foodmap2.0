alter table public.restaurants add column if not exists owner_id uuid references auth.users(id) default auth.uid();
alter table public.restaurants enable row level security;
do $$ declare p record; begin
 for p in select policyname from pg_policies where schemaname='public' and tablename='restaurants' loop
 execute format('drop policy %I on public.restaurants', p.policyname);
 end loop;
end $$;
revoke all on public.restaurants from anon;
grant select, insert, update, delete on public.restaurants to authenticated;
create policy own_restaurants on public.restaurants for all to authenticated
using (owner_id = auth.uid()) with check (owner_id = auth.uid());
update storage.buckets set public=false where id='food-photos';
create policy food_owner_read on storage.objects for select to authenticated
using (bucket_id='food-photos' and (storage.foldername(name))[1]=auth.uid()::text);
create policy food_owner_insert on storage.objects for insert to authenticated
with check (bucket_id='food-photos' and (storage.foldername(name))[1]=auth.uid()::text);
create policy food_owner_delete on storage.objects for delete to authenticated
using (bucket_id='food-photos' and (storage.foldername(name))[1]=auth.uid()::text);
notify pgrst, 'reload schema';
-- Existing ownerless records remain hidden until explicitly assigned to a user.
-- Move old photos under the intended user UUID and update their stored paths.
