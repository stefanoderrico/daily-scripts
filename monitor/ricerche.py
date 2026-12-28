"""Che cosa cerchiamo: è il file da modificare per cambiare testi e filtri.

Ogni Ricerca ha i testi da cercare, i parametri regolabili dalla pagina web (qui ci sono i valori
di partenza, vedi parametri.py) e un elenco di regole. Una regola è un gruppo di filtri (vedi
filtri.py) con un nome e una spiegazione: la pagina web le mostra e permette di spegnerle una per una.

Le ricerche create dalla pagina non stanno qui ma nella tabella dei parametri, e usano REGOLE_GENERICHE.

Dopo aver aggiunto o cambiato una regola: python -m monitor --regole, che aggiorna l'elenco della pagina.
"""

from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass, replace
from itertools import chain

from .annuncio import Annuncio, stelle_da_percentuale
from .filtri import (RAM_OLTRE_32, Filtro, accessorio_per, anti_truffa, chip_ammesso, cita,
                     descrizione_esclude, descrizione_non_gonfiata, esclude, primo_motivo, richiede,
                     scarta_se, scarta_se_non, solo_su, sopra_prezzo_cita, venditore_affidabile)
from .parametri import FONTI, Condizione, Parametri, interpreta
from .schemi_truffa import (ANTI_TRUFFA_BASE, ANTI_TRUFFA_COMPLETO, ANTI_TRUFFA_PS5_VINTED, CONCORSI,
                            LINGUE_OK, TITOLO_VENDE_LA_FOTO, VENDE_LA_FOTO)

PREZZO_ILLIMITATO = 1_000_000   # i siti vogliono comunque un numero


@dataclass(frozen=True)
class Regola:
    """I filtri sul titolo si applicano a tutti i risultati; quelli sulla descrizione solo agli annunci
    che hanno superato i primi, perché richiedono di scaricare la pagina dell'annuncio."""
    id: str                              # memorizzato nel database: non cambiarlo
    nome: str                            # nome e spiegazione compaiono nella pagina web
    spiegazione: str
    dove: tuple[str, ...]                # i campi controllati, mostrati nella pagina
    titolo: tuple[Filtro, ...] = ()
    descrizione: tuple[Filtro, ...] = ()
    fonti: tuple[str, ...] = FONTI       # i siti su cui agisce
    condizione: Condizione | None = None  # se c'è, la pagina permette di modificarla (vedi scarta_parole)


@dataclass(frozen=True)
class Ricerca:
    nome: str                            # compare negli avvisi e nella memoria: non cambiarlo
    chat: str | None                     # variabile d'ambiente con il gruppo Telegram; None se creata dalla pagina
    testi: tuple[str, ...]               # si cercano uno alla volta, con gli stessi filtri
    parametri: Parametri                 # quelli che si cambiano dalla pagina web
    regole: tuple[Regola, ...]           # si applicano in ordine
    categoria_subito: str                # ultima parte dell'indirizzo della categoria
    categoria_vinted: int | None = None
    testi_vinted: tuple[str, ...] = ()   # se diversi da testi

    @property
    def creata_dalla_pagina(self) -> bool:
        return self.chat is None

    def testi_per(self, fonte: str) -> tuple[str, ...]:
        return self.testi_vinted if fonte == "Vinted" and self.testi_vinted else self.testi

    def minimo_su(self, fonte: str) -> int:
        minimo_vinted = self.parametri.prezzo_min_vinted
        return minimo_vinted if fonte == "Vinted" and minimo_vinted is not None else self.parametri.prezzo_min

    @property
    def massimo(self) -> int:
        return PREZZO_ILLIMITATO if self.parametri.prezzo_max is None else self.parametri.prezzo_max

    def venditore_minimo(self, fonte: str) -> tuple[int, float]:
        """Recensioni e stelle che deve avere il venditore; (0, 0) se non va controllato."""
        parametri = self.parametri
        return {"Vinted": (parametri.recensioni_vinted, parametri.stelle_vinted),
                "Subito": (parametri.recensioni_subito, parametri.stelle_subito),
                "eBay": (parametri.recensioni_ebay, stelle_da_percentuale(parametri.positivi_ebay))}[fonte]

    def regole_attive(self, fonte: str) -> list[Regola]:
        ignorate = {*self.parametri.regole_spente, *self.parametri.regole_eliminate}
        return [regola for regola in self.regole if fonte in regola.fonti and regola.id not in ignorate]

    @property
    def _requisiti_tradotti(self) -> bool:
        return self.parametri.traduzione and self.parametri.traduzione_requisiti

    def _aggiunti_titolo(self) -> list[Filtro]:
        """I filtri aggiunti dalla pagina web che leggono solo il titolo."""
        # se vale anche la traduzione, che si chiede più avanti, una parola che manca qui potrebbe trovarsi lì
        requisiti = () if self._requisiti_tradotti else self.parametri.requisiti
        return [*(scarta_se_non(requisito) for requisito in requisiti if requisito.dove == "titolo"),
                *(scarta_se(esclusione) for esclusione in self.parametri.esclusioni if esclusione.dove == "titolo")]

    def _aggiunti_descrizione(self) -> list[Filtro]:
        """Gli altri filtri aggiunti dalla pagina web, più quelli sul titolo da cercare nella traduzione."""
        def filtri(scarta: Callable, condizioni: Iterable[Condizione], tradotto: bool) -> list[Filtro]:
            return [scarta(condizione, tradotto) for condizione in condizioni
                    if tradotto or condizione.dove != "titolo"]

        return [*filtri(scarta_se_non, self.parametri.requisiti, self._requisiti_tradotti),
                *filtri(scarta_se, self.parametri.esclusioni, self.parametri.traduzione)]

    def motivo_titolo(self, annuncio: Annuncio) -> str | None:
        """Perché titolo o prezzo non vanno bene, oppure None."""
        if not self.minimo_su(annuncio.fonte) <= annuncio.prezzo <= self.massimo:
            return "prezzo fuori dai limiti"
        filtri = chain.from_iterable(regola.titolo for regola in self.regole_attive(annuncio.fonte))
        return primo_motivo((*filtri, *self._aggiunti_titolo()), annuncio)

    def motivo_descrizione(self, annuncio: Annuncio) -> str | None:
        """Perché descrizione o venditore non vanno bene, oppure None."""
        venditore = venditore_affidabile(*self.venditore_minimo(annuncio.fonte))
        # il venditore viene prima perché è un controllo immediato, mentre altri filtri traducono il testo
        filtri = chain.from_iterable(regola.descrizione for regola in self.regole_attive(annuncio.fonte))
        return primo_motivo((venditore, *self._aggiunti_descrizione(), *filtri), annuncio)

    def chiave(self, annuncio: Annuncio) -> int | str:
        """Come si ricorda un annuncio già visto.

        Una ricerca creata dalla pagina ha una memoria tutta sua: se ne incontra uno già esaminato (e magari
        scartato) da un'altra ricerca, deve valutarlo con i propri filtri.
        """
        return f"{self.nome}:{annuncio.id}" if self.creata_dalla_pagina else annuncio.id

    def segnaposto(self, fonte: str, testo: str) -> str:
        """Come si ricorda che questo testo è già stato cercato almeno una volta su questa fonte."""
        inizio = f"#init:{self.nome}:{fonte}"
        if self.creata_dalla_pagina:   # testo e categoria si possono cambiare: in quel caso si riparte da capo
            return f"{inizio}:{testo}:{self.categoria_subito}:{self.categoria_vinted}"
        return inizio if testo == self.testi_per(fonte)[0] else f"{inizio}:{testo}"


# ── Pezzi usati da più ricerche ──

# I filtri sul titolo leggono anche il modello che il venditore sceglie su Vinted.
TITOLO = ("Titolo", "Modello (Vinted)")
OVUNQUE = (*TITOLO, "Descrizione")


def scarta_parole(id: str, nome: str, spiegazione: str, parole: list[str]) -> Regola:
    """Una regola che scarta i titoli con una di queste parole o frasi.

    È scritta come i filtri aggiunti dalla pagina web, che quindi può modificarla: aggiunge la versione
    modificata a quelli dell'utente e segna questa come eliminata. Così l'originale si può sempre ripristinare.
    """
    condizione = Condizione("titolo", [[parole]], nome)
    return Regola(id, nome, spiegazione, dove=TITOLO, titolo=(scarta_se(condizione),), condizione=condizione)


CERCA_INVECE_DI_VENDERE = scarta_parole(
    id="cerco",
    nome="Niente annunci di chi cerca",
    spiegazione="Scarta chi scrive “cerco” o “compro”.",
    parole=["cerco", "compro"],
)

SCATOLE_VUOTE = scarta_parole(
    id="scatola",
    nome="Niente scatole vuote",
    spiegazione="Scarta “solo scatola”, “scatola vuota” e simili.",
    parole=["solo scatola", "scatola vuota", "box vuoto", "box vuota"],
)

GUASTI = scarta_parole(
    id="guaste",
    nome="Niente prodotti guasti",
    spiegazione="Scarta “per pezzi”, “non funzionante”, “guasto”, “rotto” e “difettoso”.",
    parole=["per pezzi", "per ricambi", "non funzionante", "guasto", "guasta", "rotto", "rotta", "difettoso",
            "difettosa"],
)

DESCRIZIONI_GONFIATE = Regola(
    id="descrizione_gonfiata",
    nome="Niente descrizioni sospette",
    spiegazione="Scarta le descrizioni con più di 15 hashtag o più di 2000 caratteri.",
    dove=("Descrizione",),
    descrizione=(descrizione_non_gonfiata(max_hashtag=15, max_caratteri=2000),),
    fonti=("Vinted",),
)


def niente_truffe(solo_vinted: Iterable[str] = ()) -> Regola:
    """La regola contro le truffe; solo_vinted contiene altri schemi per un prodotto, validi solo lì."""
    def filtro(fonte: str, schemi: list[str]) -> Filtro:
        return solo_su(fonte, anti_truffa(schemi, schemi_descrizione=VENDE_LA_FOTO, lingue_ammesse=LINGUE_OK))

    return Regola(
        id="truffe",
        nome="Niente truffe",
        spiegazione="Scarta chi vende solo la foto, chiede bonifici o contatti privati, propone concorsi o "
                    "scrive in lingue insolite. Legge anche la traduzione. È più severo su Vinted, un po’ meno su "
                    "eBay e meno ancora su Subito, dove accordarsi in privato è normale. Meglio lasciarlo acceso.",
        dove=("Titolo", "Descrizione"),
        descrizione=(
            filtro("Vinted", [*ANTI_TRUFFA_COMPLETO, *CONCORSI, *solo_vinted]),
            filtro("eBay", ANTI_TRUFFA_COMPLETO),
            filtro("Subito", ANTI_TRUFFA_BASE),   # qui accordarsi in privato è normale
        ),
    )


# Vanno bene per qualsiasi prodotto: sono quelle delle ricerche create dalla pagina.
REGOLE_GENERICHE = (CERCA_INVECE_DI_VENDERE, SCATOLE_VUOTE, GUASTI, DESCRIZIONI_GONFIATE, niente_truffe())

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

CHIP_APPLE = [r"\bm\s*[1-5]\b", r"apple\s*silicon"]

MACBOOK = Ricerca(
    nome="MacBook Pro 16",
    chat="TELEGRAM_CHAT_ID_MAC",
    testi=("macbook pro 16",),
    testi_vinted=('macbook pro 16"',),
    categoria_subito="informatica",
    parametri=Parametri(prezzo_min=250, prezzo_max=1750),
    regole=(
        Regola(
            id="modello",
            nome="Solo MacBook",
            spiegazione="Il titolo o il modello deve contenere “MacBook”.",
            dove=TITOLO,
            titolo=(richiede(r"mac\s*bo+c?k"),),   # anche "mac book" e "macboock"
        ),
        CERCA_INVECE_DI_VENDERE,
        Regola(
            id="misure",
            nome="Niente 13, 14 e 15 pollici",
            spiegazione="Scarta gli schermi diversi dal 16 pollici, riconosciuti dalla misura o da codici come A2442.",
            dove=OVUNQUE,
            titolo=(esclude(*MACBOOK_ALTRE_MISURE),),
            descrizione=(descrizione_esclude(MACBOOK_ALTRE_MISURE, salvo=[r"\b16" + POLLICI, MISURA + r"16\b"]),),
        ),
        Regola(
            id="intel",
            nome="Niente Intel",
            spiegazione="Scarta i modelli dal 2015 al 2020, i processori Intel e la Touch Bar.",
            dove=OVUNQUE,
            titolo=(esclude(r"\b201[5-9]\b", r"\b2020\b", r"\bintel\b", r"\bi[579]\b", r"touch\s*bar"),),
            descrizione=(descrizione_esclude(
                [r"\bintel\b", r"\bcore\s*i[3579]\b", r"\bi[3579]\b", r"touch\s*bar", r"\bradeon\b",
                 r"\b201[5-9]\b", r"\b2020\b"], salvo=CHIP_APPLE),),
        ),
        Regola(
            id="air_neo",
            nome="Niente MacBook Air e Neo",
            spiegazione="Scarta Air, Neo e i portatili con chip della serie A.",
            dove=OVUNQUE,
            titolo=(esclude(r"\bair\b", r"\bneo\b", r"\ba1[5-9]\b"),),
            descrizione=(descrizione_esclude([r"macbook\s*neo", r"\ba1[5-9]\s*(pro|bionic)\b"], salvo=CHIP_APPLE),),
        ),
        Regola(
            id="prezzo_alto",
            nome="Sopra 1600 € solo i più potenti",
            spiegazione="Oltre 1600 € servono un chip Max o più di 32 GB di RAM.",
            dove=OVUNQUE,
            descrizione=(sopra_prezzo_cita(1600, [r"\bm\s*[1-5]\s*-?\s*max\b", *RAM_OLTRE_32]),),
        ),
        Regola(
            id="chip",
            nome="Solo chip recenti",
            spiegazione="Accetta M3, M4 e M5, e M2 con più di 32 GB di RAM. Scarta M1 e chip non indicato.",
            dove=OVUNQUE,
            titolo=(esclude(r"\bm\s*1(?!\d)", r"\b2021\b"),),   # nel 2021 c'era solo l'M1
            descrizione=(chip_ammesso,),
        ),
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
    regole=(
        Regola(
            id="modello",
            nome="Solo iPad Pro",
            spiegazione="Il titolo o il modello deve contenere “iPad” e “Pro”.",
            dove=TITOLO,
            titolo=(richiede(r"i\s*pad", r"\bpro\b"),),
        ),
        CERCA_INVECE_DI_VENDERE,
        scarta_parole(
            id="air_mini",
            nome="Niente iPad Air e mini",
            spiegazione="Scarta gli annunci con “Air” o “mini”.",
            parole=["air", "mini"],
        ),
        Regola(
            id="misure",
            nome="Niente 12,9 e 13 pollici",
            spiegazione="Scarta gli schermi più grandi dell’11 pollici.",
            dove=OVUNQUE,
            titolo=(esclude(*IPAD_ALTRE_MISURE),),
            descrizione=(descrizione_esclude(IPAD_ALTRE_MISURE, salvo=[r"\b11" + POLLICI, MISURA + r"11\b"]),),
        ),
        Regola(
            id="accessori",
            nome="Niente accessori da soli",
            spiegazione="Scarta custodie, tastiere, penne e simili. “iPad con custodia” passa.",
            dove=TITOLO,
            titolo=(accessorio_per(r"\bi\s*pad", [
                "custodia", "cover", "case", "pellicola", "vetro", "protezione", r"magic\s*keyboard", "keyboard",
                "tastiera", "pencil", "penna", "stylus", r"smart\s*folio", "folio", "caricatore", "cavo", "supporto",
            ]),),
        ),
        Regola(
            id="chip",
            nome="Solo M4 e M5",
            spiegazione="Deve comparire M4 o M5. Nel titolo o nel modello basta l’anno, 2024 o 2025.",
            dove=OVUNQUE,
            # l'anno vale solo nel titolo: nelle descrizioni spesso è quello di acquisto
            descrizione=(cita(nel_titolo=[r"\bm\s*[45]\b", r"\b202[45]\b"], nella_descrizione=[r"\bm\s*[45]\b"]),),
        ),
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
    regole=(
        Regola(
            id="modello",
            nome="Solo PS5 Pro",
            spiegazione="Il titolo o il modello deve contenere “PS5” o “PlayStation 5” e “Pro”.",
            dove=TITOLO,
            titolo=(richiede(PS5_NOME, r"(\bpro\b|ps\s*5\s*pro\b)"),),   # anche "PS5Pro"
        ),
        CERCA_INVECE_DI_VENDERE,
        scarta_parole(
            id="altri_modelli",
            nome="Niente PS4, Slim, Portal e VR",
            spiegazione="Scarta gli annunci che nominano altri prodotti PlayStation.",
            parole=["ps4", "ps 4", "playstation 4", "playstation4", "play station 4", "slim", "portal", "vr", "vr2"],
        ),
        SCATOLE_VUOTE,
        GUASTI,
        Regola(
            id="accessori",
            nome="Niente accessori da soli",
            spiegazione="Scarta controller (anche arcade), lettori disco, cover, cuffie, giochi e simili. "
                        "“PS5 Pro con controller” passa.",
            dove=TITOLO,
            titolo=(
                esclude(r"\bleverless\b", r"\b(arcade|fight(ing)?)\s*sticks?\b"),
                accessorio_per(PS5_NOME, PS5_ACCESSORI),
            ),
        ),
        Regola(
            id="foto",
            nome="Niente foto e stampe",
            spiegazione="Scarta chi inizia il titolo con “foto” o parla di poster e stampe.",
            dove=TITOLO,
            titolo=(esclude(*TITOLO_VENDE_LA_FOTO),),
            fonti=("Vinted",),
        ),
        DESCRIZIONI_GONFIATE,
        niente_truffe(solo_vinted=ANTI_TRUFFA_PS5_VINTED),
    ),
)

RICERCHE = (MACBOOK, IPAD, PS5)


def crea_ricerche(righe: list[dict]) -> list[Ricerca]:
    """Le ricerche qui sopra con i parametri della tabella, più quelle create dalla pagina web."""
    parametri = interpreta(righe)
    fisse = [replace(ricerca, parametri=parametri.get(ricerca.nome, ricerca.parametri)) for ricerca in RICERCHE]
    nuove = [Ricerca(nome=riga["ricerca"], chat=None, testi=tuple(riga["testi"]), parametri=parametri[riga["ricerca"]],
                     regole=REGOLE_GENERICHE, categoria_subito=riga["categoria_subito"],
                     categoria_vinted=riga["categoria_vinted"])
             for riga in righe if riga.get("testi")]
    return fisse + nuove


def elenco_regole() -> dict[str, list[dict]]:
    """Le regole di ogni ricerca, come le mostra la pagina web; sotto "*" quelle delle ricerche create lì."""
    regole = {ricerca.nome: ricerca.regole for ricerca in RICERCHE} | {"*": REGOLE_GENERICHE}
    return {nome: [{"id": regola.id, "nome": regola.nome, "spiegazione": regola.spiegazione,
                    "dove": list(regola.dove), "fonti": list(regola.fonti),
                    "condizione": regola.condizione and asdict(regola.condizione)}
                   for regola in elenco] for nome, elenco in regole.items()}
