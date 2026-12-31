# Monitor annunci

Controlla ogni 2 minuti Vinted, Subito ed eBay e avvisa su Telegram quando compare un annuncio
interessante (o quando ne cala il prezzo). Cerca MacBook Pro 16", iPad Pro 11" M4/M5, PS5 Pro e quello che
si aggiunge dalla pagina web.

## Come funziona

```
cerca → già visto? → filtri su titolo e prezzo → scarica la descrizione → altri filtri → avviso
```

1. Supabase avvia il workflow `vinted.yml` su GitHub Actions, che esegue `python -m monitor`.
2. Ogni ricerca viene fatta su ogni sito. I filtri più economici vengono prima: la descrizione si
   scarica solo per i pochi annunci nuovi che hanno titolo e prezzo giusti.
3. Gli annunci esaminati finiscono in `vinted_seen.json` e `vinted_prezzi.json`, che il workflow
   salva nel ramo `dati`. Se una descrizione non si legge o Telegram rifiuta l'avviso, l'annuncio
   non viene memorizzato e si riprova al giro successivo.

## Dove mettere le mani

| File | Contenuto |
|---|---|
| `monitor/ricerche.py` | **che cosa cercare**: testi e filtri di ogni ricerca |
| `monitor/parametri.py` | prezzi, venditori, siti e parole che si cambiano dalla pagina web |
| `monitor/schemi_truffa.py` | parole e frasi che indicano una truffa |
| `monitor/filtri.py` | i tipi di filtro disponibili |
| `monitor/fonti.py` | lettura di Vinted, Subito ed eBay |
| `monitor/controllo.py` | il giro completo |
| `monitor/annuncio.py` | la struttura dati comune e la pulizia dei testi |
| `monitor/stato.py` | la memoria degli annunci visti |
| `monitor/salute.py` | segnala i siti che smettono di rispondere |
| `monitor/notifiche.py`, `monitor/traduzione.py` | Telegram e Google Translate |
| `pagina/` | la pagina web, in Vue |

- **Cambiare un prezzo, scegliere i siti o spegnere una ricerca:** dalla pagina web. I valori in `ricerche.py` sono
  solo quelli di partenza.
- **Mettere in pausa il monitor o spegnere un sito per tutte le ricerche:** dal riquadro in cima alla pagina web.
  In pausa Supabase non avvia i giri; quelli di riserva di GitHub finiscono subito. Alla ripresa arrivano gli avvisi
  degli annunci usciti nel frattempo, se sono ancora fra i primi risultati.
- **Creare o eliminare una ricerca:** dalla pagina web. Usa le `REGOLE_GENERICHE` di `ricerche.py`, adatte a
  qualsiasi prodotto. Al primo giro segnala i più economici fra gli annunci già online, al massimo 20 divisi fra
  i siti, e memorizza gli altri.
- **Vedere, spegnere o eliminare un filtro:** dalla pagina web, che elenca le regole di ogni ricerca. Quelle
  eliminate restano nel codice e si possono ripristinare. Le regole più semplici, create con `scarta_parole`, si
  possono anche modificare: la versione nuova si aggiunge ai filtri di esclusione, l'originale resta ripristinabile.
- **Filtri predefiniti:** hanno una scheda a parte nella pagina web e ogni ricerca nuova parte con una loro copia.
  Se ne modifichi uno cambia anche nelle ricerche che lo usano; se lo elimini, lì resta. Una copia modificata
  dentro una ricerca si stacca e vale solo lì.
- **Aggiungere filtri obbligatori o di esclusione:** dalla pagina web, sul titolo, sulla descrizione o su entrambi.
  Un filtro è fatto di blocchi, tutti da trovare (AND). Ogni blocco è una parola, con eventuali alternative (OR),
  oppure una sequenza di parole vicine: `[senza → cavi / caricatore] e [ritiro / a mano]`. I filtri di esclusione
  sono in OR tra loro, quelli obbligatori in AND. "Modifica" riapre un filtro già aggiunto.
  Un interruttore, uno per ricerca, li applica anche alla traduzione in italiano: tutti o solo quelli di esclusione.
- **Cambiare o aggiungere un filtro:** si modifica una `Regola` in `ricerche.py`, poi `python -m monitor --regole`
  aggiorna l'elenco mostrato dalla pagina.
- **Aggiungere una ricerca con filtri su misura:** si crea un'altra `Ricerca` e la si aggiunge a `RICERCHE`. Al
  primo giro gli annunci già online vengono memorizzati senza avvisi. Per vederla nella pagina si
  aggiunge una riga alla tabella `parametri`, con lo stesso nome.
- **Aggiungere un sito:** si scrive una sottoclasse di `Fonte` e la si aggiunge a `fonti_attive()`.

## I dati

Annunci visti e prezzi stanno nel ramo `dati`, separati dal codice. A ogni giro il workflow sostituisce
l'unico commit del ramo invece di aggiungerne uno, quindi non si accumula cronologia. Il programma li
legge e li scrive solo attraverso la classe `Stato`: per passare a un database basta cambiare quella.

## La pagina web

```
pagina (GitHub Pages) → tabella "parametri" (Supabase) → monitor, a ogni giro
```

La tabella e i permessi sono in `supabase.sql`: tutti possono leggere, solo il proprietario può modificare.
`supabase.json` contiene l'indirizzo del progetto e la chiave pubblica, che non sono segreti; finché è vuoto il
monitor usa i valori di `ricerche.py`. Se Supabase non risponde usa gli ultimi ricevuti, salvati nel ramo `dati`.

Per provarla: `cd pagina && npm install && npm run dev`. A ogni modifica su `main` si pubblica da sola.

## Dove arrivano gli avvisi

Le ricerche scritte in `ricerche.py` hanno ognuna il suo gruppo Telegram; gli annunci di Subito ne hanno uno
in comune. Quelle create dalla pagina usano un solo gruppo con gli argomenti attivi (secret
`TELEGRAM_CHAT_ID_ARGOMENTI`): il bot, che deve essere amministratore con il permesso di gestire gli argomenti,
crea una sezione per ogni ricerca. Se il gruppo non è configurato gli avvisi vanno alla chat principale.

Su eBay, che accetta 5000 richieste al giorno, le ricerche create dalla pagina si alternano: una per giro.

## Chi avvia i giri

Un'attività programmata di Supabase (`avvia-monitor`, in fondo a `supabase.sql`) avvia il workflow ogni 2 minuti, se il
monitor non è in pausa. Usa un token di GitHub limitato a questo repository, con il permesso "Actions: Read and write",
salvato nel Vault di Supabase con il nome `github_avvio`. Quando scade se ne crea un altro e si sostituisce lì.
GitHub ha un avvio di riserva, che però parte solo poche volte al giorno.

## Come sapere se funziona

- In cima alla pagina web ci sono l'ora dell'ultimo controllo e i siti che non rispondono, letti da `salute.json`
  nel ramo `dati`. Se l'ultimo controllo è troppo vecchio la pagina dice che il monitor è fermo.
- Se un sito non risponde per 30 minuti arriva un avviso su Telegram, e un altro quando riprende.
- Con "Run workflow" su GitHub arriva su Telegram il riepilogo del giro.

## Uso in locale

```
pip install -r requirements.txt pytest
git worktree add dati dati  # facoltativo: scarica gli annunci già visti
python -m monitor --test    # mostra che cosa passa i filtri sul titolo, senza avvisi
python -m pytest            # test automatici, non usano la rete
```

Token e numeri delle chat sono variabili d'ambiente (su GitHub, secrets): l'elenco è in
`.github/workflows/vinted.yml`. Non vanno mai scritti nel codice, perché il repository è pubblico.
