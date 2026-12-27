"""Che cosa cerchiamo: è il file da modificare per cambiare testi e filtri.

Ogni Ricerca ha i testi da cercare, i parametri regolabili dalla pagina web (qui ci sono i valori
di partenza, vedi parametri.py) e due elenchi di filtri (vedi filtri.py):
filtri_titolo, applicati a tutti i risultati, e filtri_descrizione, applicati solo agli annunci
che hanno superato i primi, perché richiedono di scaricare la pagina dell'annuncio.
"""

from dataclasses import dataclass

from .annuncio import Annuncio
from .filtri import (RAM_OLTRE_32, Filtro, accessorio_per, anti_truffa, chip_ammesso, cita,
                     descrizione_esclude, descrizione_non_gonfiata, esclude, esclude_parole, primo_motivo, richiede,
                     solo_su, sopra_prezzo_cita, venditore_affidabile)
from .parametri import Parametri
from .schemi_truffa import (ANTI_TRUFFA_BASE, ANTI_TRUFFA_COMPLETO, ANTI_TRUFFA_PS5_VINTED, CONCORSI,
                            LINGUE_OK, TITOLO_VENDE_LA_FOTO, VENDE_LA_FOTO)


@dataclass(frozen=True)
class Ricerca:
    nome: str                            # compare negli avvisi e nella memoria: non cambiarlo
    chat: str                            # variabile d'ambiente con il gruppo Telegram
    testi: tuple[str, ...]               # si cercano uno alla volta, con gli stessi filtri
    parametri: Parametri                 # quelli che si cambiano dalla pagina web
    filtri_titolo: tuple[Filtro, ...]
    filtri_descrizione: tuple[Filtro, ...]
    categoria_subito: str                # ultima parte dell'indirizzo della categoria
    categoria_vinted: int | None = None
    testi_vinted: tuple[str, ...] = ()   # se diversi da testi

    def testi_per(self, fonte: str) -> tuple[str, ...]:
        return self.testi_vinted if fonte == "Vinted" and self.testi_vinted else self.testi

    def minimo_su(self, fonte: str) -> int:
        minimo_vinted = self.parametri.prezzo_min_vinted
        return minimo_vinted if fonte == "Vinted" and minimo_vinted is not None else self.parametri.prezzo_min

    def motivo_titolo(self, annuncio: Annuncio) -> str | None:
        """Perché titolo o prezzo non vanno bene, oppure None."""
        if not self.minimo_su(annuncio.fonte) <= annuncio.prezzo <= self.parametri.prezzo_max:
            return "prezzo fuori dai limiti"
        return primo_motivo((*self.filtri_titolo, esclude_parole(self.parametri.parole_escluse)), annuncio)

    def motivo_descrizione(self, annuncio: Annuncio) -> str | None:
        """Perché descrizione o venditore non vanno bene, oppure None."""
        venditore = venditore_affidabile(self.parametri.recensioni_vinted, self.parametri.stelle_vinted)
        # il venditore viene prima perché è un controllo immediato, mentre altri filtri traducono il testo
        return primo_motivo((solo_su("Vinted", venditore), *self.filtri_descrizione), annuncio)


# ── Pezzi usati da più ricerche ──

CERCA_INVECE_DI_VENDERE = [r"\bcerco\b", r"\bcompro\b"]

# I venditori scrivono le misure in molti modi: 14", 14 pollici, 14 pouces, "schermo: 14"…
POLLICI = r"\s*(\"|”|″|′′|''|pollici|pollic|inch|po\b|pouces?|zoll|pulgadas?|polegadas?)"
MISURA = r"(pollici|inch(es)?|pouces?|zoll|pulgadas?|polegadas?|schermo|display)\s*[:=\-]?\s*"


# ── MacBook Pro 16" ──

MACBOOK_ALTRE_MISURE = [
    r"\b1[345]" + POLLICI,
    MISURA + r"1[345]\b",
    r"mac\s*book\s*pro\s*(m\s*[1-5]\s*(pro|max)?\s*)?1[345]\b",
    r"\ba(1706|1708|1989|2159|2251|2289|2338|2442|2779|2918|2992)\b",   # codici modello 13" e 14"
]

MACBOOK = Ricerca(
    nome="MacBook Pro 16",
    chat="TELEGRAM_CHAT_ID_MAC",
    testi=("macbook pro 16",),
    testi_vinted=('macbook pro 16"',),
    categoria_subito="informatica",
    parametri=Parametri(prezzo_min=250, prezzo_max=1750),
    filtri_titolo=(
        richiede(r"mac\s*bo+c?k"),               # anche "mac book" e "macboock"
        esclude(
            *CERCA_INVECE_DI_VENDERE,
            r"\b201[5-9]\b", r"\b202[01]\b",     # fino al 2021 solo Intel e M1
            r"\bm\s*1(?!\d)",
            r"\bintel\b", r"\bi[579]\b", r"touch\s*bar",
            r"\bair\b", r"\bneo\b", r"\ba1[5-9]\b",
            *MACBOOK_ALTRE_MISURE,
        ),
    ),
    filtri_descrizione=(
        sopra_prezzo_cita(1600, [r"\bm\s*[1-5]\s*-?\s*max\b", *RAM_OLTRE_32]),
        descrizione_esclude(MACBOOK_ALTRE_MISURE, salvo=[r"\b16" + POLLICI, MISURA + r"16\b"]),
        descrizione_esclude(
            [r"\bintel\b", r"\bcore\s*i[3579]\b", r"\bi[3579]\b", r"touch\s*bar", r"\bradeon\b",
             r"\b201[5-9]\b", r"\b2020\b", r"macbook\s*neo", r"\ba1[5-9]\s*(pro|bionic)\b"],
            salvo=[r"\bm\s*[1-5]\b", r"apple\s*silicon"]),
        chip_ammesso,
    ),
)


# ── iPad Pro 11" con chip M4 o M5 ──

IPAD_ALTRE_MISURE = [r"\b1[23](?:[.,]9)?" + POLLICI, r"12[.,]9", MISURA + r"13\b"]

IPAD = Ricerca(
    nome="iPad Pro 11 M4/M5",
    chat="TELEGRAM_CHAT_ID_ALTRO",
    testi=("ipad pro",),
    categoria_subito="informatica",
    parametri=Parametri(prezzo_min=150, prezzo_max=500, recensioni_vinted=6, stelle_vinted=4.5),
    filtri_titolo=(
        richiede(r"i\s*pad", r"\bpro\b"),
        esclude(*CERCA_INVECE_DI_VENDERE, r"\bair\b", r"\bmini\b", *IPAD_ALTRE_MISURE),
        accessorio_per(r"\bi\s*pad", [
            "custodia", "cover", "case", "pellicola", "vetro", "protezione", r"magic\s*keyboard", "keyboard",
            "tastiera", "pencil", "penna", "stylus", r"smart\s*folio", "folio", "caricatore", "cavo", "supporto",
        ]),
    ),
    filtri_descrizione=(
        # l'anno vale solo nel titolo: nelle descrizioni spesso è quello di acquisto
        cita(nel_titolo=[r"\bm\s*[45]\b", r"\b202[45]\b"], nella_descrizione=[r"\bm\s*[45]\b"]),
        descrizione_esclude(IPAD_ALTRE_MISURE, salvo=[r"\b11" + POLLICI, MISURA + r"11\b"]),
    ),
)


# ── PlayStation 5 Pro ──

PS5_NOME = r"(\bps\s*5|play\s*station\s*5)"

# Accessori in italiano, inglese, francese, spagnolo, tedesco e portoghese.
PS5_ACCESSORI = [
    # controller, compresi quelli arcade per i picchiaduro
    r"controller[s]?|joysticks?|gamepads?|pads?|dualsense|dual\s*sense|manett[ae]s?|mand(o|os)|comand(o|os)|steuerung",
    r"arcade|victrix",
    # lettore disco
    r"lettor[ei]|disc\s*drives?|lecteurs?|lector(es)?|laufwerke?|leitor(es)?",
    # cover e custodie
    r"covers?|copertur[ae]|scocc(a|he)|pannell[oi]|faceplates?|plates?|custodi[ae]|cases?|housses?|[ée]tuis?|coques?",
    r"fundas?|h[üu]llen?|capas?|skins?|stickers?|adesivi",
    # supporti e ventole
    r"support[oi]?|supports|stands?|basi?|bases|soportes?|suportes?|halterung(en)?|st[äa]nder",
    r"ventol[ae]|fans?|ventilateurs?|ventilador(es)?|l[üu]fter",
    # cuffie
    r"cuffi[ae]|headsets?|headphones?|casques?|auriculares|cascos|kopfh[öo]rer|fones",
    # caricatori
    r"caricator[ei]|chargers?|chargeurs?|cargador(es)?|carregador(es)?|ladestation(en)?|ladeger[äa]te?",
    # SSD e giochi
    r"ssd|gioc(o|hi)|games?|jeux?|juegos?|spiele?|jogos?",
]


def _anti_truffa_ps5(schemi: list[str]) -> Filtro:
    return anti_truffa(schemi, schemi_descrizione=VENDE_LA_FOTO, lingue_ammesse=LINGUE_OK)


PS5 = Ricerca(
    nome="PS5 Pro",
    chat="TELEGRAM_CHAT_ID_PS5",
    testi=("ps5 pro", "playstation 5 pro"),   # l'uno non trova i titoli scritti come l'altro
    categoria_subito="videogiochi",
    categoria_vinted=3025,                    # "Console": esclude accessori e foto della console
    parametri=Parametri(
        prezzo_min=100,
        prezzo_min_vinted=275,                # sotto, su Vinted, sono quasi tutte truffe
        prezzo_max=500,
        recensioni_vinted=6,
        stelle_vinted=4.5,
    ),
    filtri_titolo=(
        richiede(PS5_NOME, r"(\bpro\b|ps\s*5\s*pro\b)"),   # anche "PS5Pro"
        esclude(
            *CERCA_INVECE_DI_VENDERE,
            r"\bps\s*4\b", r"play\s*station\s*4", r"\bslim\b", r"\bportal\b", r"\bvr\s*2?\b",
            r"\b(solo\s+scatola|scatola\s+vuota|box\s+vuot[oa])\b",
            r"\b(per\s+(pezzi|ricambi)|non\s+funzionante|guast[oa]|rott[oa]|difettos[oa])\b",
            r"\bleverless\b", r"\b(arcade|fight(ing)?)\s*sticks?\b",   # controller arcade
        ),
        accessorio_per(PS5_NOME, PS5_ACCESSORI),
        solo_su("Vinted", esclude(*TITOLO_VENDE_LA_FOTO)),
    ),
    filtri_descrizione=(
        solo_su("Vinted", descrizione_non_gonfiata(max_hashtag=15, max_caratteri=2000)),
        solo_su("Vinted", _anti_truffa_ps5(ANTI_TRUFFA_COMPLETO + CONCORSI + ANTI_TRUFFA_PS5_VINTED)),
        solo_su("eBay", _anti_truffa_ps5(ANTI_TRUFFA_COMPLETO)),
        solo_su("Subito", _anti_truffa_ps5(ANTI_TRUFFA_BASE)),   # qui accordarsi in privato è normale
    ),
)

RICERCHE = (MACBOOK, IPAD, PS5)
