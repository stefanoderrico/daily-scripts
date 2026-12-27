"""I filtri che decidono quali annunci segnalare.

Un filtro è una funzione che riceve un Annuncio e restituisce il motivo dello scarto, oppure
None se l'annuncio va bene. Le funzioni qui sotto con dei parametri *costruiscono* un filtro:
esclude("slim") restituisce il filtro che scarta i titoli con "slim". Così ogni ricerca, in
ricerche.py, è un semplice elenco di filtri.

In parole semplici: è come passare un annuncio attraverso una serie di setacci; il primo che lo
ferma dice anche il perché.
"""

import re
from collections.abc import Callable, Iterable

from .annuncio import Annuncio
from .parametri import Condizione
from .traduzione import traduci

Filtro = Callable[[Annuncio], str | None]


def primo_motivo(filtri: Iterable[Filtro], annuncio: Annuncio) -> str | None:
    """Applica i filtri in ordine e si ferma al primo che scarta l'annuncio."""
    return next((motivo for filtro in filtri if (motivo := filtro(annuncio))), None)


def _cerca(schemi: Iterable[str], testo: str) -> str | None:
    """La prima parte di testo che corrisponde a uno degli schemi (espressioni regolari)."""
    trovati = (re.search(schema, testo, re.I) for schema in schemi)
    return next((trovato.group().strip() for trovato in trovati if trovato), None)


# ── Filtri sul titolo e sul prezzo: usano solo i dati della pagina dei risultati ──

def richiede(*schemi: str) -> Filtro:
    """Il titolo deve contenere tutti gli schemi."""
    def filtro(annuncio: Annuncio) -> str | None:
        for schema in schemi:
            if not _cerca([schema], annuncio.titolo_e_modello):
                return f"manca '{schema}'"
        return None
    return filtro


def esclude(*schemi: str) -> Filtro:
    """Il titolo non deve contenere nessuno degli schemi."""
    def filtro(annuncio: Annuncio) -> str | None:
        trovato = _cerca(schemi, annuncio.titolo_e_modello)
        return f"contiene '{trovato}'" if trovato else None
    return filtro


def accessorio_per(prodotto: str, accessori: list[str]) -> Filtro:
    """Scarta gli accessori venduti da soli, cioè nominati prima del prodotto.

    "Custodia per iPad Pro" viene scartato, "iPad Pro con custodia" no. Il modello indicato su
    Vinted conta solo se il titolo non nomina il prodotto ("Custodia magnetica", modello iPad Pro).
    """
    schema = rf"\b({'|'.join(accessori)})\b.*{prodotto}"

    def filtro(annuncio: Annuncio) -> str | None:
        testo = annuncio.titolo if _cerca([prodotto], annuncio.titolo) else annuncio.titolo_e_modello
        trovato = _cerca([schema], testo)
        return f"accessorio: '{trovato}'" if trovato else None
    return filtro


def solo_su(fonte: str, filtro: Filtro) -> Filtro:
    """Applica il filtro solo agli annunci di quella fonte."""
    return lambda annuncio: filtro(annuncio) if annuncio.fonte == fonte else None


# ── Filtri che hanno bisogno della descrizione o dei dati del venditore ──

def cita(nel_titolo: list[str], nella_descrizione: list[str]) -> Filtro:
    """Almeno uno schema deve comparire nel titolo o nella descrizione."""
    def filtro(annuncio: Annuncio) -> str | None:
        if _cerca(nel_titolo, annuncio.titolo_e_modello) or _cerca(nella_descrizione, annuncio.descrizione):
            return None
        return "modello non indicato"
    return filtro


def sopra_prezzo_cita(prezzo: float, schemi: list[str]) -> Filtro:
    """Oltre un certo prezzo, titolo o descrizione devono contenere uno degli schemi."""
    richiesto = cita(schemi, schemi)

    def filtro(annuncio: Annuncio) -> str | None:
        if annuncio.prezzo > prezzo and richiesto(annuncio):
            return f"sopra {prezzo:.0f} € senza le caratteristiche richieste"
        return None
    return filtro


# Fino a 3 parole in mezzo, senza uscire dalla frase: "solo foto" si trova in "vendo solo la foto",
# ma "vendo foto" non si trova in "vendo la console, foto reali".
SPAZIO = r"[^\w.,;:!?\n]+"
POCO_DOPO = rf"{SPAZIO}(?:\w+{SPAZIO}){{0,3}}"


def scarta_se(condizione: Condizione, tradotto: bool = False) -> Filtro:
    """Il filtro per una condizione da escludere: quelle della pagina web e le regole più semplici."""
    vale = _verifica(condizione, tradotto)
    return lambda annuncio: f"contiene: {condizione}" if vale(annuncio) else None


def scarta_se_non(condizione: Condizione, tradotto: bool = False) -> Filtro:
    """Il filtro per le parole obbligatorie aggiunte dalla pagina web. Nel dubbio non scarta."""
    vale = _verifica(condizione, tradotto)
    return lambda annuncio: f"manca: {condizione}" if vale(annuncio) is False else None


def _verifica(condizione: Condizione, tradotto: bool) -> Callable[[Annuncio], bool | None]:
    """Costruisce la funzione che dice se in un annuncio si trovano tutti i blocchi della condizione.

    Con tradotto li cerca anche nella traduzione, e risponde None se servirebbe ma il servizio non funziona.
    """
    schemi = [POCO_DOPO.join(_una_di(passo) for passo in blocco) for blocco in condizione.blocchi]

    def si_trovano(testi: list[str]) -> bool:
        return all(re.search(schema, "\n".join(testi), re.I) for schema in schemi)

    def vale(annuncio: Annuncio) -> bool | None:
        testi = _testi_di(annuncio, condizione.dove)
        if si_trovano(testi):
            return True
        if not tradotto:
            return False
        traduzioni = [traduci(testo) for testo in testi]
        if si_trovano([*testi, *(traduzione for traduzione, _ in traduzioni)]):
            return True
        return None if any(lingua is None for _, lingua in traduzioni) else False
    return vale


def _testi_di(annuncio: Annuncio, dove: str) -> list[str]:
    if dove == "titolo":
        return [annuncio.titolo_e_modello]
    descrizione = annuncio.descrizione or ""
    return [descrizione] if dove == "descrizione" else [annuncio.titolo_e_modello, descrizione]


def _una_di(parole: Iterable[str]) -> str:
    return f"(?:{'|'.join(_parola_intera(parola) for parola in parole)})"


def _parola_intera(parola: str) -> str:
    """Cerca la parola solo se è intera: "pro" non si trova in "protezione"."""
    schema = r"\s+".join(re.escape(pezzo) for pezzo in parola.replace("’", "'").split())
    return rf"(?<!\w){schema}(?!\w)".replace("'", "['’]")   # la tastiera dell'iPhone scrive ’


def descrizione_esclude(schemi: list[str], salvo: list[str]) -> Filtro:
    """La descrizione non deve contenere gli schemi, a meno che contenga anche uno di quelli in salvo."""
    def filtro(annuncio: Annuncio) -> str | None:
        trovato = _cerca(schemi, annuncio.descrizione)
        if trovato and not _cerca(salvo, annuncio.descrizione):
            return f"descrizione cita '{trovato}'"
        return None
    return filtro


def venditore_affidabile(recensioni: int, stelle: float) -> Filtro:
    def filtro(annuncio: Annuncio) -> str | None:
        if annuncio.recensioni >= recensioni and annuncio.stelle >= stelle:
            return None
        return f"venditore con {annuncio.recensioni} recensioni e {annuncio.stelle:.1f} stelle"
    return filtro


def descrizione_non_gonfiata(max_hashtag: int, max_caratteri: int) -> Filtro:
    """Scarta le descrizioni piene di hashtag o lunghissime, tipiche degli annunci truffa."""
    def filtro(annuncio: Annuncio) -> str | None:
        hashtag = len(re.findall(r"#\w+", annuncio.descrizione))
        if hashtag > max_hashtag:
            return f"possibile truffa: {hashtag} hashtag nella descrizione"
        if len(annuncio.descrizione) > max_caratteri:
            return f"possibile truffa: descrizione di {len(annuncio.descrizione)} caratteri"
        return None
    return filtro


def anti_truffa(schemi: list[str], schemi_descrizione: list[str], lingue_ammesse: set[str]) -> Filtro:
    """Cerca segnali di truffa nel testo originale e nella sua traduzione in italiano.

    schemi vale per titolo e descrizione, schemi_descrizione solo per la descrizione. Una
    descrizione in una lingua insolita per l'Europa è già di per sé un segnale di truffa.
    """
    def filtro(annuncio: Annuncio) -> str | None:
        traduzione, lingua = traduci(annuncio.descrizione)
        # con poche parole il riconoscimento della lingua non è affidabile
        if lingua and lingua not in lingue_ammesse and len(annuncio.descrizione.split()) >= 5:
            return f"possibile truffa: descrizione in lingua insolita ({lingua})"
        descrizione = f"{annuncio.descrizione}\n{traduzione}"
        trovato = _cerca(schemi, f"{annuncio.titolo}\n{descrizione}") or _cerca(schemi_descrizione, descrizione)
        return f"possibile truffa: '{trovato}'" if trovato else None
    return filtro


# ── Filtro specifico per i MacBook ──

CHIP = r"\bm\s*([1-5])(?!\d)"    # M1…M5, anche "M2Pro" o "m 3 max"
RAM_OLTRE_32 = [r"\b(36|48|64|96|128)\s*gb\b", r"\bram\s*:?\s*(36|48|64|96|128)\b"]


def chip_ammesso(annuncio: Annuncio) -> str | None:
    """M3, M4 e M5 vanno bene; M2 solo con più di 32 GB di RAM; M1 o chip non indicato no."""
    chip = re.findall(CHIP, annuncio.titolo_e_modello, re.I) or re.findall(CHIP, annuncio.descrizione, re.I)
    if not chip:
        return "chip non indicato"
    piu_recente = int(max(chip))   # "molto meglio del mio vecchio M1" non deve far scartare un M4
    if piu_recente == 1:
        return "chip M1"
    if piu_recente == 2 and not _cerca(RAM_OLTRE_32, f"{annuncio.titolo}\n{annuncio.descrizione}"):
        return "M2 senza più di 32 GB di RAM"
    return None
