-- Tabella dei parametri. Da eseguire una volta sola nel SQL Editor di Supabase,
-- dopo aver creato il proprio utente in Authentication → Users.
--
-- In parole semplici: chiunque può leggere i parametri (non sono segreti, e così il monitor non ha
-- bisogno di una password), ma solo il primo utente registrato può cambiarli.

create table public.parametri (
    ricerca           text primary key,           -- lo stesso nome usato in monitor/ricerche.py
    posizione         smallint not null,          -- ordine nella pagina
    attiva            boolean not null default true,
    prezzo_min        integer not null check (prezzo_min >= 0),
    prezzo_max        integer not null,
    prezzo_min_vinted integer check (prezzo_min_vinted between 0 and prezzo_max),
    recensioni_vinted integer not null default 0 check (recensioni_vinted >= 0),
    stelle_vinted     numeric(2, 1) not null default 0 check (stelle_vinted between 0 and 5),
    -- elenco di {"dove": "titolo" | "descrizione" | "ovunque", "parole": ["…"], "in_ordine": false}
    esclusioni        jsonb not null default '[]' check (jsonb_typeof(esclusioni) = 'array'),
    regole_spente     text[] not null default '{}',   -- id delle regole di monitor/ricerche.py
    proprietario      uuid not null references auth.users,
    check (prezzo_min <= prezzo_max)
);

-- Row Level Security: ogni accesso è negato, tranne quelli permessi qui sotto.
alter table public.parametri enable row level security;

grant select on public.parametri to anon, authenticated;
grant update (attiva, prezzo_min, prezzo_max, prezzo_min_vinted, recensioni_vinted, stelle_vinted, esclusioni,
              regole_spente)
    on public.parametri to authenticated;

create policy "lettura per tutti" on public.parametri
    for select to anon, authenticated using (true);
create policy "modifica solo del proprietario" on public.parametri
    for update to authenticated using (auth.uid() = proprietario);

-- Valori di partenza: gli stessi di monitor/ricerche.py.
insert into public.parametri
    (ricerca, posizione, prezzo_min, prezzo_max, prezzo_min_vinted, recensioni_vinted, stelle_vinted, proprietario)
select valori.*, (select id from auth.users order by created_at limit 1)
from (values
    ('MacBook Pro 16',    1, 250, 1750, null::integer, 0, 0),
    ('iPad Pro 11 M4/M5', 2, 150,  500, null,          6, 4.5),
    ('PS5 Pro',           3, 100,  500, 275,           6, 4.5)
) as valori;
