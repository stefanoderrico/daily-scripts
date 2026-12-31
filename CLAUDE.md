# Istruzioni per Claude

Il funzionamento, i file e i comandi sono nel [README](README.md): leggilo per primo. Qui c'è solo il resto.

## Come lavorare

- Rispondi in italiano, breve e con parole semplici.
- Prima la proposta, poi il codice. Per unire su `main` e per cambiare Supabase serve ogni volta l'ok di Stefano:
  appena si unisce, il monitor e la pagina sono già in uso.
- Il codice deve essere il più semplice e pulito possibile, come lo scriverebbe uno sviluppatore esperto. Pattern
  solo se servono. Nomi, commenti e testi in italiano, righe di 120 caratteri al massimo.
- Commenti a due livelli: tecnici dove servono, più qualcuno in parole semplici.
- Pochi commit, con un messaggio che dice che cosa cambia. Una pull request per argomento.
- MacBook, iPad e PS5 devono dare gli stessi risultati di prima, salvo richiesta esplicita. Se tocchi i filtri,
  confronta la versione vecchia e la nuova su molti annunci inventati e riporta ogni differenza.

## Attenzione

- **Il repository è pubblico.** Token e numeri delle chat stanno solo nei secrets di GitHub: mai nel codice, nei log,
  nella tabella o nella pagina. Non chiedere password né chiavi `sb_secret_`.
- **Non eliminare il ramo `dati`:** contiene la memoria del monitor. Senza, il monitor riparte da zero.
- **Non rinominare `vinted.yml`:** Supabase lo avvia con quel nome, tranne quando il monitor è in pausa.
- **Il token `github_avvio`** sta nel Vault di Supabase: non leggerlo. Quando scade i giri si fermano, tranne quelli di
  riserva di GitHub. cron-job.org faceva lo stesso lavoro ed è spento, di riserva.
- **Ordine per la tabella:** prima si aggiungono le colonne su Supabase, poi si unisce la pull request, infine si
  tolgono quelle vecchie. Aggiorna anche `supabase.sql`, con i permessi `grant` per ogni colonna nuova.
- **I valori in uso sono quelli su Supabase**, non quelli di partenza in `ricerche.py`. Una copia è in
  `parametri.json` nel ramo `dati`.
- Dopo aver cambiato una `Regola` esegui `python -m monitor --regole`, altrimenti un test fallisce.
- Il workflow `test.yml` parte solo se cambiano `monitor/`, `test/` o `requirements.txt`. Per la pagina non ci sono
  test automatici: provala in un browser, anche con lo schermo di un iPhone.
- Dal cloud di solito Vinted, Subito e Supabase non sono raggiungibili. Per provare su annunci veri si usa un workflow
  temporaneo su un ramo di prova, senza i secrets di Telegram e senza stampare dati dei venditori: i log sono pubblici.
  Poche richieste a Vinted, che altrimenti blocca.
- eBay accetta 5000 richieste al giorno e le tre ricerche fisse ne usano circa 3000.

## Com'è fatto, in breve

- La riga "Filtri predefiniti" della tabella vale per tutto il monitor: `attiva` è la pausa, `fonti` i portali accesi.
  I suoi filtri invece il monitor li ignora: ogni ricerca ne ha una copia con lo stesso `id`; quando si modifica
  l'originale, le copie le aggiorna la pagina (`Predefiniti.vue`).
- Una ricerca creata dalla pagina ha `testi` nella tabella e, in Python, `chat=None`. Ha una memoria sua.
- I filtri salvati con il vecchio formato (`parole`, `in_ordine`) si leggono ancora, sia in Python sia nella pagina.

## Decisioni già prese, da non riproporre

- Venditori su Vinted per PS5 e iPad: almeno 6 recensioni e 4,5 stelle. Nessun minimo per i MacBook.
- I MacBook con M3, M4 o M5 "lisci" non si scartano. I controller arcade per PS5 sì.
- "No PayPal" e "no truffe", scritti in negativo, non vanno gestiti a parte.
- I filtri aggiunti dalla pagina valgono su tutti i portali. La traduzione ha un solo interruttore per ricerca.
- Nelle ricerche nuove prezzi e minimi dei venditori partono vuoti, e i minimi sono separati per portale. Le tre
  ricerche fisse tengono il minimo a parte per Vinted.
- Niente app nativa: la pagina si installa sul telefono.
- Nella pagina i nomi sono "Filtri obbligatori", "Filtri di esclusione" e "Filtri predefiniti". Non usare "blocchi".
  L'interfaccia è già piena: evita di aggiungere comandi a ogni filtro.

## Mai provato dal vivo

Queste parti hanno superato solo i test. Al primo uso vero vanno controllate:

- la sezione di Telegram creata dal bot per una ricerca nuova, e gli avvisi in quel gruppo;
- una ricerca nuova su eBay;
- filtri aggiunti dalla pagina e traduzione su annunci veri.

## Idee in sospeso

Nessuna è approvata, non iniziarle senza un ok: "scarta se… tranne se…", condizioni sul prezzo, distinguere oggetto e
accessorio, gruppi di sinonimi con un nome, punteggio degli annunci, anteprima di quelli scartati, avvisi per le
PS5 che da un prezzo più alto scendono sotto il massimo.
