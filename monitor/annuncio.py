"""Il tipo Annuncio, comune a tutte le fonti, e la pulizia dei testi."""

import re
import unicodedata
from dataclasses import dataclass

# Lettere cirilliche e greche identiche a quelle latine.
# In parole semplici: "PаyPаl" scritto con la "а" russa sembra normale a noi, ma per il computer
# è un'altra parola. I truffatori lo usano per aggirare i filtri.
OMOGRAFI = str.maketrans({
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "у": "y", "х": "x", "і": "i", "ј": "j", "ѕ": "s",
    "ԁ": "d", "һ": "h", "ӏ": "l", "ԛ": "q", "ԝ": "w", "ɡ": "g",
    "А": "A", "В": "B", "Е": "E", "К": "K", "М": "M", "Н": "H", "О": "O", "Р": "P", "С": "C", "Т": "T",
    "Х": "X", "У": "Y", "І": "I", "Ј": "J", "Ѕ": "S",
    "α": "a", "ο": "o", "ν": "v", "ρ": "p", "τ": "t", "ι": "i", "κ": "k", "υ": "u",
    "Α": "A", "Β": "B", "Ε": "E", "Ζ": "Z", "Η": "H", "Ι": "I", "Κ": "K", "Μ": "M", "Ν": "N", "Ο": "O",
    "Ρ": "P", "Τ": "T", "Υ": "Y", "Χ": "X",
})
# Soft hyphen, zero-width space/joiner, segni di direzione, word joiner e BOM; più ™ e ®,
# che NFKC trasformerebbe in lettere ("Pro™" -> "ProTM").
CARATTERI_DA_TOGLIERE = re.compile("[\u00ad\u200b-\u200f\u2060\ufeff™®]")


@dataclass
class Annuncio:
    """Un annuncio, qualunque sia il sito da cui arriva.

    I campi con valore predefinito possono mancare nella pagina dei risultati: in quel caso
    li riempie Fonte.leggi_dettagli(). I testi sono già passati da normalizza().
    """
    id: int | str               # Vinted: 123, Subito: "s123", eBay: "e123" (formato dei file salvati)
    fonte: str
    titolo: str
    prezzo: float
    url: str
    luogo: str = ""
    modello: str = ""           # solo Vinted: il campo "modello" scelto dal venditore
    descrizione: str | None = None
    recensioni: int = 0         # del venditore
    stelle: float = 0.0         # del venditore, da 0 a 5; 0 anche se nessuno lo ha votato
    id_api: str = ""            # identificativo per chiedere i dettagli: su eBay dell'annuncio, su Subito del venditore

    @property
    def titolo_e_modello(self) -> str:
        """Il testo su cui lavorano i filtri sul titolo."""
        return f"{self.titolo}, {self.modello}" if self.modello else self.titolo


def normalizza(testo: str | None) -> str:
    """Riporta alla forma normale caratteri stilizzati (𝐏𝐚𝐲𝐏𝐚𝐥), invisibili e omografi.

    Gli omografi si sostituiscono solo nelle parole che contengono anche lettere latine:
    un testo scritto davvero in russo o in greco resta com'è.
    """
    testo = unicodedata.normalize("NFKC", CARATTERI_DA_TOGLIERE.sub("", testo or ""))
    return re.sub(r"\w+", _sostituisci_omografi, testo)


def _sostituisci_omografi(parola: re.Match) -> str:
    testo = parola.group()
    return testo.translate(OMOGRAFI) if re.search(r"[A-Za-z]", testo) else testo


def stelle_da_percentuale(positivi: float) -> float:
    """Porta la percentuale di giudizi positivi di eBay sulla scala delle stelle: 90% vale 4,5."""
    return positivi / 20


def leggi_prezzo(valore) -> float:
    """Converte "450", "450.00" o "450,00" in numero; 0 se il prezzo manca o non è valido."""
    try:
        return float(str(valore).replace(",", "."))
    except ValueError:
        return 0.0
