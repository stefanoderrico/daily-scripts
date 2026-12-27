"""I parametri di ogni ricerca che si possono cambiare dalla pagina web (cartella pagina/).

In parole semplici: qui c'è la "manopola" con i suoi valori; che cosa cercare e le regole restano
in ricerche.py, e da qui si possono solo spegnere. La pagina scrive i valori in una tabella su
Supabase e il monitor li rilegge a ogni giro.
"""

import json
from dataclasses import dataclass, field, fields
from pathlib import Path

from curl_cffi import requests

FONTI = ("Vinted", "Subito", "eBay")

# Indirizzo e chiave pubblica: non sono segreti. A decidere chi può scrivere è supabase.sql.
SUPABASE = json.loads((Path(__file__).resolve().parent.parent / "supabase.json").read_text())


@dataclass(frozen=True)
class Condizione:
    """Parole o frasi da cercare in un annuncio: testo normale, non espressioni regolari."""
    dove: str                              # "titolo", "descrizione" oppure "ovunque"
    parole: tuple[str, ...]
    nome: str = field(default="", kw_only=True)   # facoltativo, serve solo a riconoscerla nella pagina

    def __post_init__(self) -> None:
        if self.dove not in ("titolo", "descrizione", "ovunque"):
            raise ValueError(f"condizione su un campo sconosciuto: {self.dove}")
        if not self.parole or not all(parola.strip() for parola in self.parole):
            raise ValueError("condizione senza parole")   # una parola vuota si trova in ogni annuncio


@dataclass(frozen=True)
class Requisito(Condizione):
    """L'annuncio deve contenere almeno una delle parole."""


@dataclass(frozen=True)
class Esclusione(Condizione):
    """L'annuncio si scarta se contiene tutte le parole."""
    in_ordine: bool = False                # vicine e in quest'ordine, invece che in un punto qualsiasi


@dataclass(frozen=True)
class Parametri:
    """I nomi dei campi sono anche quelli delle colonne della tabella."""
    prezzo_min: int
    prezzo_max: int
    prezzo_min_vinted: int | None = None   # se diverso da prezzo_min
    recensioni_vinted: int = 0             # minimo per i venditori di Vinted; 0 = nessun limite
    stelle_vinted: float = 0
    fonti: tuple[str, ...] = FONTI
    requisiti: tuple[Requisito, ...] = ()     # aggiunti a mano; devono valere tutti
    esclusioni: tuple[Esclusione, ...] = ()   # aggiunte a mano; basta che ne valga una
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
        valori["requisiti"] = tuple(Requisito(**requisito) for requisito in valori.get("requisiti", ()))
        valori["esclusioni"] = tuple(Esclusione(**esclusione) for esclusione in valori.get("esclusioni", ()))
        parametri[riga["ricerca"]] = Parametri(**valori)
    return parametri
