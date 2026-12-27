// Una condizione cerca delle parole nell'annuncio: è un filtro aggiunto dalla pagina. È fatta di blocchi, tutti da
// trovare. Un blocco è una sequenza di passi vicini fra loro e un passo è un elenco di alternative:
// [[["senza"], ["cavi", "caricatore"]], [["ritiro"]]].

export const LUOGHI = { titolo: 'Titolo', descrizione: 'Descrizione', ovunque: 'Entrambi' }

// Quelle salvate prima che esistessero i blocchi hanno un solo elenco di parole (vedi monitor/parametri.py).
export function blocchiDi({ blocchi, parole, in_ordine }) {
  if (blocchi) return blocchi
  if (in_ordine === undefined) return [[parole]]
  return in_ordine ? [parole.map((parola) => [parola])] : parole.map((parola) => [[parola]])
}

export const descriviBlocco = (passi) =>
  passi.map((parole) => parole.map((parola) => `“${parola}”`).join(' o ')).join(' seguito da ')

export const descrivi = (condizione) => blocchiDi(condizione).map(descriviBlocco).join(' e ')

export const uguali = (una, altra) => una.dove === altra.dove && descrivi(una) === descrivi(altra)
