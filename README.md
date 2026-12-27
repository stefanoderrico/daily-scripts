# Monitor annunci

Controlla ogni 2 minuti Vinted, Subito ed eBay e avvisa su Telegram quando compare un annuncio
interessante (o quando ne cala il prezzo). Cerca MacBook Pro 16", iPad Pro 11" M4/M5 e PS5 Pro.

## Come funziona

```
cerca → già visto? → filtri su titolo e prezzo → scarica la descrizione → altri filtri → avviso
```

1. cron-job.org avvia il workflow `vinted.yml` su GitHub Actions, che esegue `python -m monitor`.
2. Ogni ricerca viene fatta su ogni sito. I filtri più economici vengono prima: la descrizione si
   scarica solo per i pochi annunci nuovi che hanno titolo e prezzo giusti.
3. Gli annunci esaminati finiscono in `vinted_seen.json` e `vinted_prezzi.json`, che il workflow
   salva nel ramo `dati`. Se una descrizione non si legge o Telegram rifiuta l'avviso, l'annuncio
   non viene memorizzato e si riprova al giro successivo.

## Dove mettere le mani

| File | Contenuto |
|---|---|
| `monitor/ricerche.py` | **che cosa cercare**: testi e filtri di ogni ricerca |
| `monitor/parametri.py` | prezzi, venditori e parole che si cambiano dalla pagina web |
| `monitor/schemi_truffa.py` | parole e frasi che indicano una truffa |
| `monitor/filtri.py` | i tipi di filtro disponibili |
| `monitor/fonti.py` | lettura di Vinted, Subito ed eBay |
| `monitor/controllo.py` | il giro completo |
| `monitor/annuncio.py` | la struttura dati comune e la pulizia dei testi |
| `monitor/stato.py` | la memoria degli annunci visti |
| `monitor/notifiche.py`, `monitor/traduzione.py` | Telegram e Google Translate |
| `pagina/` | la pagina web, in Vue |

- **Cambiare un prezzo, una parola o spegnere una ricerca:** dalla pagina web. I valori in `ricerche.py` sono
  solo quelli di partenza.
- **Vedere o spegnere un filtro:** dalla pagina web, che elenca le regole di ogni ricerca.
- **Escludere parole:** dalla pagina web, nel titolo, nella descrizione o in entrambi. Più parole si combinano
  con "insieme" (tutte presenti) o "una dopo l'altra" (in ordine e vicine); le esclusioni sono in OR tra loro.
- **Cambiare o aggiungere un filtro:** si modifica una `Regola` in `ricerche.py`, poi `python -m monitor --regole`
  aggiorna l'elenco mostrato dalla pagina.
- **Aggiungere una ricerca:** si crea un'altra `Ricerca` e la si aggiunge a `RICERCHE`. Al primo giro
  gli annunci già online vengono memorizzati senza avvisi. Per vederla nella pagina si aggiunge una riga alla
  tabella `parametri`, con lo stesso nome.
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

## Uso in locale

```
pip install -r requirements.txt pytest
git worktree add dati dati  # facoltativo: scarica gli annunci già visti
python -m monitor --test    # mostra che cosa passa i filtri sul titolo, senza avvisi
python -m pytest            # test automatici, non usano la rete
```

Token e numeri delle chat sono variabili d'ambiente (su GitHub, secrets): l'elenco è in
`.github/workflows/vinted.yml`. Non vanno mai scritti nel codice, perché il repository è pubblico.
