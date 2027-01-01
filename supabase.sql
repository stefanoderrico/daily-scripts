-- Tabella dei parametri. Da eseguire una volta sola nel SQL Editor di Supabase,
-- dopo aver creato il proprio utente in Authentication → Users.
--
-- In parole semplici: chiunque può leggere i parametri (non sono segreti, e così il monitor non ha
-- bisogno di una password), ma solo il primo utente registrato può cambiarli.

create table public.parametri (
    -- lo stesso nome usato in monitor/ricerche.py, oppure quello scelto creando la ricerca dalla pagina
    ricerca           text primary key check (ricerca ~ '^[^:#\s]([^:]{0,58}[^:\s])?$'),
    posizione         smallint not null default 100,   -- ordine nella pagina
    attiva            boolean not null default true,
    prezzo_min        integer not null check (prezzo_min >= 0),
    prezzo_max        integer,                         -- null = nessun limite
    prezzo_min_vinted integer check (prezzo_min_vinted between 0 and prezzo_max),
    recensioni_vinted integer not null default 0 check (recensioni_vinted >= 0),
    stelle_vinted     numeric(2, 1) not null default 0 check (stelle_vinted between 0 and 5),
    recensioni_subito integer not null default 0 check (recensioni_subito >= 0),
    stelle_subito     numeric(2, 1) not null default 0 check (stelle_subito between 0 and 5),
    recensioni_ebay   integer not null default 0 check (recensioni_ebay >= 0),
    positivi_ebay     numeric(4, 1) not null default 0 check (positivi_ebay between 0 and 100),
    fonti             text[] not null default '{Vinted,Subito,eBay}' check (fonti <@ '{Vinted,Subito,eBay}'),
    -- requisiti ed esclusioni: elenco di {"dove": "titolo" | "descrizione" | "ovunque", "blocchi": [[["…"]]],
    -- "nome": "…", "id": "…"}. Il nome è facoltativo, l'id c'è solo se viene dai filtri predefiniti (vedi in fondo);
    -- i blocchi sono spiegati in monitor/parametri.py
    requisiti         jsonb not null default '[]' check (jsonb_typeof(requisiti) = 'array'),
    esclusioni        jsonb not null default '[]' check (jsonb_typeof(esclusioni) = 'array'),
    traduzione        boolean not null default false,  -- cerca le esclusioni anche nel testo tradotto…
    traduzione_requisiti boolean not null default false, -- … e pure i requisiti
    regole_spente     text[] not null default '{}',   -- id delle regole di monitor/ricerche.py
    regole_eliminate  text[] not null default '{}',   -- come sopra, ma la pagina non le mostra più nell'elenco

    -- Solo per le ricerche create dalla pagina: per le altre stanno in monitor/ricerche.py.
    testi             text[] check (cardinality(testi) between 1 and 3),
    categoria_subito  text check (categoria_subito ~ '^[a-z-]+$'),   -- ultima parte dell'indirizzo
    categoria_vinted  integer,                                       -- numero della categoria; null = tutte

    proprietario      uuid not null default auth.uid() references auth.users,
    check (prezzo_min <= prezzo_max),
    check ((testi is null) = (categoria_subito is null))
);

-- Row Level Security: ogni accesso è negato, tranne quelli permessi qui sotto.
alter table public.parametri enable row level security;

grant select on public.parametri to anon, authenticated;
grant update (attiva, prezzo_min, prezzo_max, prezzo_min_vinted, recensioni_vinted, stelle_vinted,
              recensioni_subito, stelle_subito, recensioni_ebay, positivi_ebay, fonti, requisiti, esclusioni,
              traduzione, traduzione_requisiti, regole_spente, regole_eliminate, testi, categoria_subito,
              categoria_vinted)
    on public.parametri to authenticated;
grant insert (ricerca, attiva, prezzo_min, prezzo_max, prezzo_min_vinted, recensioni_vinted, stelle_vinted,
              recensioni_subito, stelle_subito, recensioni_ebay, positivi_ebay, fonti, requisiti, esclusioni,
              traduzione, traduzione_requisiti, regole_spente, regole_eliminate, testi, categoria_subito,
              categoria_vinted)
    on public.parametri to authenticated;
grant delete on public.parametri to authenticated;

create policy "lettura per tutti" on public.parametri
    for select to anon, authenticated using (true);
create policy "modifica solo del proprietario" on public.parametri
    for update to authenticated using (auth.uid() = proprietario);

-- Chi ha già almeno una riga. Con "security definer" la funzione legge la tabella senza passare dalle regole
-- qui sopra: altrimenti la regola di inserimento, che la usa, richiamerebbe sé stessa.
create function public.e_proprietario() returns boolean
    language sql stable security definer set search_path = ''
    return exists (select from public.parametri where proprietario = auth.uid());

-- Si creano e si eliminano solo le ricerche della pagina, riconoscibili dai testi.
create policy "creazione solo del proprietario" on public.parametri
    for insert to authenticated with check (public.e_proprietario() and testi is not null);
create policy "eliminazione solo del proprietario" on public.parametri
    for delete to authenticated using (auth.uid() = proprietario and testi is not null);

-- Valori di partenza: gli stessi di monitor/ricerche.py.
insert into public.parametri
    (ricerca, posizione, prezzo_min, prezzo_max, prezzo_min_vinted, recensioni_vinted, stelle_vinted, proprietario)
select valori.*, (select id from auth.users order by created_at limit 1)
from (values
    ('MacBook Pro 16',    1, 250, 1750, null::integer, 0, 0),
    ('iPad Pro 11 M4/M5', 2, 150,  500, null,          6, 4.5),
    ('PS5 Pro',           3, 100,  500, 275,           6, 4.5)
) as valori;

-- La riga generale. "attiva" e "fonti" valgono per tutto il monitor: in pausa o no, e quali portali controllare.
-- I filtri sono il modello delle ricerche nuove, che il monitor ignora: ogni ricerca ne ha una copia, con lo stesso
-- id, e modificando l'originale la pagina aggiorna anche le copie.
insert into public.parametri (ricerca, posizione, attiva, prezzo_min, esclusioni, proprietario)
select 'Filtri predefiniti', 0, true, 0, '[
    {"id": "cerco", "dove": "titolo", "nome": "Niente annunci di chi cerca", "blocchi": [[["cerco", "compro"]]]},
    {"id": "scatola", "dove": "titolo", "nome": "Niente scatole vuote",
     "blocchi": [[["solo scatola", "scatola vuota", "box vuoto", "box vuota"]]]},
    {"id": "guaste", "dove": "titolo", "nome": "Niente prodotti guasti",
     "blocchi": [[["per pezzi", "per ricambi", "non funzionante", "guasto", "guasta", "rotto", "rotta",
                   "difettoso", "difettosa"]]]}
]', (select id from auth.users order by created_at limit 1);

-- Le ricerche partono con una copia di quelli che usano già; chi ne aveva spento uno resta senza.
update public.parametri p set esclusioni = esclusioni || (
    select coalesce(jsonb_agg(filtro), '[]')
    from public.parametri modello, jsonb_array_elements(modello.esclusioni) filtro
    where modello.ricerca = 'Filtri predefiniti'
        and (filtro ->> 'id' = 'cerco' or p.ricerca = 'PS5 Pro' or p.testi is not null)
        and filtro ->> 'id' <> all (p.regole_spente || p.regole_eliminate))
where p.ricerca <> 'Filtri predefiniti';

-- Chi avvia i giri: ogni 2 minuti Supabase chiede a GitHub di avviare il workflow, tranne quando il monitor è in pausa.
-- Prima va salvato nel Vault, con il nome github_avvio, un token di GitHub (vedi README): non scriverlo mai qui.
create extension pg_cron;
create extension pg_net with schema extensions;

select cron.schedule('avvia-monitor', '*/2 * * * *', $$
    select net.http_post(
        url := 'https://api.github.com/repos/stefanoderrico/monitor-annunci/actions/workflows/vinted.yml/dispatches',
        headers := jsonb_build_object(
            'Content-Type', 'application/json',
            'Accept', 'application/vnd.github+json',
            'Authorization', 'Bearer ' ||
                (select decrypted_secret from vault.decrypted_secrets where name = 'github_avvio')),
        body := '{"ref": "main", "inputs": {"riepilogo": "false"}}',
        timeout_milliseconds := 10000)
    from public.parametri
    where ricerca = 'Filtri predefiniti' and attiva
$$);

-- Ogni notte cancella il registro degli avvii più vecchi di una settimana.
select cron.schedule('pulisci-registro-avvii', '0 3 * * *',
    $$delete from cron.job_run_details where end_time < now() - interval '7 days'$$);
