"""I parametri di ogni ricerca che si possono cambiare dalla pagina web (cartella pagina/).

In parole semplici: qui c'è la "manopola" con i suoi valori; che cosa cercare e le regole restano
in ricerche.py, e da qui si possono solo spegnere. La pagina scrive i valori in una tabella su
Supabase e il monitor li rilegge a ogni giro.
"""

import json
from dataclasses import dataclass, fields
from pathlib import Path

from curl_cffi import requests

FONTI = ("Vinted", "Subito", "eBay")

# Indirizzo e chiave pubblica: non sono segreti. A decidere chi può scrivere è supabase.sql.
SUPABASE = json.loads((Path(__file__).resolve().parent.parent / "supabase.json").read_text())


@dataclass(frozen=True)
class Condizione:
    """Un filtro aggiunto dalla pagina web. Vale se nell'annuncio si trovano tutti i suoi blocchi.

    Un blocco è fatto di uno o più passi, da trovare uno poco dopo l'altro; un passo è un elenco di parole o
    frasi alternative. In parole semplici, "senza → cavi / caricatore, e in un punto qualsiasi ritiro" si scrive
        [[["senza"], ["cavi", "caricatore"]], [["ritiro"]]]
    """
    dove: str                              # "titolo", "descrizione" oppure "ovunque"
    blocchi: list[list[list[str]]]         # testo normale, non espressioni regolari
    nome: str = ""                         # facoltativo, serve solo a riconoscerlo nella pagina

    def __post_init__(self) -> None:
        if self.dove not in ("titolo", "descrizione", "ovunque"):
            raise ValueError(f"condizione su un campo sconosciuto: {self.dove}")
        passi = [passo for blocco in self.blocchi for passo in blocco]
        completa = self.blocchi and all(self.blocchi) and all(passi)
        if not completa or not all(parola.strip() for passo in passi for parola in passo):
            raise ValueError("condizione senza parole")   # una parola vuota si trova in ogni annuncio

    def __str__(self) -> str:
        return " + ".join(" → ".join(" / ".join(passo) for passo in blocco) for blocco in self.blocchi)


# La riga della tabella che vale per tutto il monitor: "attiva" lo mette in pausa e "fonti" elenca i siti accesi.
# Contiene anche i filtri predefiniti, che però servono solo alla pagina.
GENERALI = "Filtri predefiniti"


@dataclass(frozen=True)
class Parametri:
    """I nomi dei campi sono anche quelli delle colonne della tabella."""
    prezzo_min: int
    prezzo_max: int | None                 # None = nessun limite
    prezzo_min_vinted: int | None = None   # se diverso da prezzo_min
    recensioni_vinted: int = 0             # minimi per i venditori; 0 = nessun limite
    stelle_vinted: float = 0
    recensioni_subito: int = 0
    stelle_subito: float = 0
    recensioni_ebay: int = 0
    positivi_ebay: float = 0               # eBay non ha le stelle ma la percentuale di giudizi positivi
    fonti: tuple[str, ...] = FONTI
    requisiti: tuple[Condizione, ...] = ()    # aggiunti a mano; devono valere tutti
    esclusioni: tuple[Condizione, ...] = ()   # aggiunte a mano; basta che ne valga una
    traduzione: bool = False               # cerca le esclusioni anche nel testo tradotto in italiano…
    traduzione_requisiti: bool = False     # … e pure i requisiti; conta solo se traduzione è attiva
    regole_spente: tuple[str, ...] = ()    # id delle regole di ricerche.py da non applicare
    regole_eliminate: tuple[str, ...] = () # come sopra, ma la pagina non le mostra più nell'elenco
    attiva: bool = True


def configurati() -> bool:
    return bool(SUPABASE["url"])


def scarica() -> list[dict]:
    """Le righe della tabella, una per ricerca. Solleva un'eccezione se non riesce."""
    risposta = requests.get(f"{SUPABASE['url']}/rest/v1/parametri", params={"select": "*"}, timeout=10,
                            headers={"apikey": SUPABASE["chiave_pubblica"]})
    risposta.raise_for_status()
    righe = risposta.json()
    if not righe:   # la tabella non è mai vuota: se lo sembra, mancano i permessi di lettura
        raise RuntimeError("nessun parametro ricevuto")
    return righe


def interpreta(righe: list[dict]) -> dict[str, Parametri]:
    """Trasforma le righe della tabella in un dizionario nome della ricerca -> parametri.

    Una colonna facoltativa può mancare: succede con gli ultimi parametri salvati, se è stata aggiunta dopo.
    """
    parametri = {}
    for riga in righe:
        valori = {campo.name: riga[campo.name] for campo in fields(Parametri) if campo.name in riga}
        for elenco in ("requisiti", "esclusioni"):
            valori[elenco] = tuple(_condizione(**condizione) for condizione in valori.get(elenco, ()))
        parametri[riga["ricerca"]] = Parametri(**valori)
    return parametri


def _condizione(dove: str, blocchi: list | None = None, nome: str = "", id: str = "", parole: list[str] = (),
                in_ordine: bool | None = None) -> Condizione:
    """Accetta anche i filtri salvati prima che esistessero i blocchi, con un solo elenco di parole.

    L'id serve solo alla pagina, per riconoscere da quale filtro predefinito viene la condizione.
    """
    if blocchi is None:
        if in_ordine is None:   # parole obbligatorie: ne basta una
            blocchi = [[parole]]
        elif in_ordine:         # parole da escludere, una dopo l'altra
            blocchi = [[[parola] for parola in parole]]
        else:                   # parole da escludere, in un punto qualsiasi
            blocchi = [[[parola]] for parola in parole]
    return Condizione(dove, blocchi, nome)
