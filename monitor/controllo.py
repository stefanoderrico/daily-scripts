"""Un giro completo di controllo: cerca, filtra, avvisa, memorizza."""

import logging
import os
import random
import time
from collections import defaultdict
from datetime import datetime, timezone

from . import notifiche, parametri, salute
from .annuncio import Annuncio
from .fonti import Ebay, Fonte, Vinted
from .ricerche import Ricerca, crea_ricerche
from .stato import Stato
from .traduzione import traduci

log = logging.getLogger(__name__)

RIBASSO_MINIMO = 0.5   # euro: sotto questa cifra è solo un arrotondamento

# Primo avvio di una ricerca creata dalla pagina: quanti annunci già online segnalare.
MAX_GIA_ONLINE = 20
MAX_DA_LEGGERE = 25          # descrizioni per ogni sito: ognuna costa qualche secondo
TEMPO_PRIMI_AVVII = 120      # secondi dall'inizio del giro: dopo, i primi avvii si rimandano al prossimo


class Controllo:
    """Esegue tutte le ricerche su tutte le fonti.

    Regola di fondo: un annuncio si memorizza solo quando il suo esame è concluso. Se non si
    riesce a leggerlo o a mandare l'avviso, resta "mai visto" e si riprova al giro successivo.
    """

    def __init__(self, fonti: list[Fonte], stato: Stato) -> None:
        self.fonti = fonti
        self.stato = stato
        self.avvisi_falliti = 0
        self.inizio = 0.0
        self.gia_suonato: set[str] = set()   # ricerche nuove per cui in questo giro il telefono ha già suonato
        self.turno_ebay: tuple[str, str] | None = None

    def esegui(self) -> None:
        riepilogo = []
        errori = defaultdict(list)   # sito -> esito di ogni ricerca: l'errore, oppure None
        self.avvisi_falliti = 0
        self.inizio = time.monotonic()
        self.gia_suonato.clear()
        ricerche = ricerche_attive(self.stato)
        fonti = fonti_accese(self.fonti, self.stato.parametri)
        if not fonti:
            ricerche = []
            riepilogo.append("Monitor in pausa: nessun sito da controllare")
        self.turno_ebay = scegli_turno_ebay(ricerche)
        notifiche.apri_argomenti(ricerche, self.stato.argomenti)
        for ricerca in ricerche:
            for fonte in fonti:
                testi = self._testi(ricerca, fonte)
                if not testi:
                    continue
                try:
                    letti, segnalati = self._controlla(ricerca, fonte, testi)
                    esito = f"{letti} letti, {segnalati} segnalati"
                    errori[fonte.nome].append(None)
                except Exception as errore:   # un sito che non risponde non deve fermare gli altri
                    log.error("Errore %s (%s): %s", fonte.nome, ricerca.nome, errore)
                    errori[fonte.nome].append(str(errore) or type(errore).__name__)
                    esito = f"errore ({errore})"
                riepilogo.append(f"{ricerca.nome} – {fonte.nome}: {esito}")
            pausa(2, 5)

        # Un sito è fermo se non ha risposto a nessuna ricerca.
        fermi = {nome: None if None in esiti else esiti[-1] for nome, esiti in errori.items()}
        adesso = datetime.now(timezone.utc)
        salute.aggiorna(self.stato.siti, fermi, adesso)
        self.stato.salva(adesso)
        log.info("Controllo completato:\n%s", "\n".join(riepilogo))
        if avviato_a_mano():
            invia_riepilogo(riepilogo)

        # Un'eccezione qui fa risultare fallita l'esecuzione su GitHub, che manda una mail.
        if fermi.get(Vinted.nome):
            raise RuntimeError("Vinted non risponde per nessuna ricerca")
        if self.avvisi_falliti:
            raise RuntimeError(f"{self.avvisi_falliti} avvisi non inviati: riprovo al prossimo giro")

    def _controlla(self, ricerca: Ricerca, fonte: Fonte, testi: tuple[str, ...]) -> tuple[int, int]:
        """Esegue una ricerca su una fonte. Restituisce quanti annunci ha letto e quanti segnalati."""
        letti, segnalati = set(), 0
        gia_online, avviati = {}, []   # per il primo avvio delle ricerche create dalla pagina
        for indice, testo in enumerate(testi):
            if indice:
                pausa(1, 3)
            annunci = fonte.cerca(ricerca, testo)
            letti.update(annuncio.id for annuncio in annunci)

            # La prima volta che si usa un testo gli annunci già online non si segnalano tutti:
            # arriverebbero decine di avvisi insieme.
            segnaposto = ricerca.segnaposto(fonte.nome, testo)
            if self.stato.avviata(segnaposto):
                segnalati += sum(self._esamina(annuncio, ricerca, fonte) for annuncio in annunci)
            elif ricerca.creata_dalla_pagina:
                gia_online.update((annuncio.id, annuncio) for annuncio in annunci)
                avviati.append(segnaposto)
            else:
                log.info("Primo avvio di '%s' (%s) su %s: memorizzo %d annunci senza avvisare",
                         ricerca.nome, testo, fonte.nome, len(annunci))
                for annuncio in annunci:
                    self.stato.registra(ricerca.chiave(annuncio), annuncio.prezzo)
                self.stato.segna_avviata(segnaposto)

        if avviati and time.monotonic() - self.inizio < TEMPO_PRIMI_AVVII:
            # Il massimo si divide fra i siti e, su eBay, anche fra i testi, che lì arrivano uno per giro.
            divisore = len(ricerca.parametri.fonti) * len(ricerca.testi_per(fonte.nome)) // len(testi)
            segnalati += self._segnala_gia_online(list(gia_online.values()), ricerca, fonte,
                                                  massimo=MAX_GIA_ONLINE // divisore)
            for segnaposto in avviati:
                self.stato.segna_avviata(segnaposto)
        return len(letti), segnalati

    def _testi(self, ricerca: Ricerca, fonte: Fonte) -> tuple[str, ...]:
        """I testi da cercare in questo giro; nessuno se il sito è spento per questa ricerca."""
        if fonte.nome not in ricerca.parametri.fonti:
            return ()
        testi = ricerca.testi_per(fonte.nome)
        if fonte.nome == Ebay.nome and ricerca.creata_dalla_pagina:
            return tuple(testo for testo in testi if (ricerca.nome, testo) == self.turno_ebay)
        return testi

    def _esamina(self, annuncio: Annuncio, ricerca: Ricerca, fonte: Fonte, silenzioso: bool = False) -> bool:
        """Se l'annuncio è nuovo o ribassato e passa i filtri manda l'avviso. True se lo ha mandato."""
        chiave = ricerca.chiave(annuncio)
        prezzo_precedente = None
        if self.stato.gia_visto(chiave):
            prezzo_precedente = self.stato.ultimo_prezzo(chiave)
            if not ribassato(annuncio.prezzo, prezzo_precedente):
                self.stato.registra(chiave, annuncio.prezzo)   # aggiorna il prezzo
                return False

        motivo = ricerca.motivo_titolo(annuncio)
        if motivo is None:
            # La descrizione si scarica solo ora, per i pochi annunci con titolo e prezzo giusti.
            if not self._leggi_dettagli(annuncio, ricerca, fonte):
                return False
            motivo = ricerca.motivo_descrizione(annuncio)
            riga = (f"{ricerca.nome} ({fonte.nome}): {annuncio.prezzo:.0f} € – "
                    f"{annuncio.titolo} – {annuncio.url}")
            if motivo:
                log.info("Scartato %s – %s", riga, motivo)
            elif notifiche.segnala(annuncio, ricerca, self.stato.argomenti, prezzo_precedente, silenzioso):
                log.info("%s %s", "NUOVO" if prezzo_precedente is None else "RIBASSO", riga)
            else:
                self.avvisi_falliti += 1
                return False

        self.stato.registra(chiave, annuncio.prezzo)
        return motivo is None

    def _segnala_gia_online(self, annunci: list[Annuncio], ricerca: Ricerca, fonte: Fonte,
                            massimo: int) -> int:
        """Primo avvio di una ricerca creata dalla pagina: segnala i più economici fra gli annunci adatti e
        memorizza gli altri. Restituisce quanti ne ha segnalati."""
        candidati = sorted((annuncio for annuncio in annunci if ricerca.motivo_titolo(annuncio) is None),
                           key=lambda annuncio: annuncio.prezzo)
        esaminati, segnalati = set(), 0
        for annuncio in candidati[:MAX_DA_LEGGERE]:
            if segnalati == massimo:
                break
            esaminati.add(annuncio.id)
            # suona solo il primo: gli altri arrivano in silenzio
            if self._esamina(annuncio, ricerca, fonte, silenzioso=ricerca.nome in self.gia_suonato):
                self.gia_suonato.add(ricerca.nome)
                segnalati += 1
                pausa(3, 4)   # Telegram accetta 20 messaggi al minuto per gruppo
        for annuncio in annunci:
            if annuncio.id not in esaminati:
                self.stato.registra(ricerca.chiave(annuncio), annuncio.prezzo)
        return segnalati

    @staticmethod
    def _leggi_dettagli(annuncio: Annuncio, ricerca: Ricerca, fonte: Fonte) -> bool:
        # Subito dà subito la descrizione: lì manca solo il venditore, da leggere se la ricerca lo controlla
        if annuncio.descrizione is not None and not any(ricerca.venditore_minimo(fonte.nome)):
            return True
        try:
            fonte.leggi_dettagli(annuncio)
        except Exception as errore:
            log.warning("Dettagli non letti, riprovo al prossimo giro: %s – %s", annuncio.url, errore)
            return False
        pausa(1, 3)
        return True


def ricerche_attive(stato: Stato) -> list[Ricerca]:
    """Le ricerche da fare, con i parametri scelti dalla pagina web.

    Se Supabase non risponde si usano gli ultimi parametri ricevuti; se non ce ne sono, quelli
    scritti in ricerche.py.
    """
    if parametri.configurati():
        try:
            righe = parametri.scarica()
            crea_ricerche(righe)   # se non sono validi non vanno memorizzati
            stato.parametri = righe
        except Exception as errore:
            log.warning("Parametri non letti da Supabase, uso gli ultimi salvati: %s", errore)
    attive = [ricerca for ricerca in crea_ricerche(stato.parametri) if ricerca.parametri.attiva]
    # Una ricerca o un sito che ora è spento, quando si riaccende riparte come nuovo: senza un avviso per
    # ogni annuncio già online.
    stato.dimentica(
        tranne_segnaposti={ricerca.segnaposto(fonte, testo) for ricerca in attive
                           for fonte in ricerca.parametri.fonti for testo in ricerca.testi_per(fonte)},
        tranne_ricerche={ricerca.nome for ricerca in attive})
    return attive


def fonti_accese(fonti: list[Fonte], righe: list[dict]) -> list[Fonte]:
    """I siti da controllare in questo giro; nessuno se il monitor è in pausa.

    Qui, al contrario di ricerche_attive(), la memoria resta: alla ripresa si segnalano gli annunci usciti
    nel frattempo.
    """
    generali = parametri.interpreta(righe).get(parametri.GENERALI)
    if generali is None:   # nessun parametro dalla pagina web
        return fonti
    return [fonte for fonte in fonti if generali.attiva and fonte.nome in generali.fonti]


def scegli_turno_ebay(ricerche: list[Ricerca]) -> tuple[str, str] | None:
    """Ricerca e testo da cercare su eBay in questo giro, fra quelli delle ricerche create dalla pagina.

    eBay accetta 5000 richieste al giorno e le ricerche fisse, con un giro ogni 2 minuti, ne usano già circa
    3000. Le altre quindi si alternano, una per giro: così il consumo non dipende da quante sono.
    """
    in_coda = [(ricerca.nome, testo) for ricerca in ricerche
               if ricerca.creata_dalla_pagina and Ebay.nome in ricerca.parametri.fonti
               for testo in ricerca.testi_per(Ebay.nome)]
    return random.choice(in_coda) if in_coda else None


def ribassato(prezzo: float, precedente: float | None) -> bool:
    return precedente is not None and 0 < prezzo < precedente - RIBASSO_MINIMO


def pausa(minimo: float, massimo: float) -> None:
    """Attesa di durata casuale, per non tempestare i siti di richieste."""
    time.sleep(random.uniform(minimo, massimo))


def avviato_a_mano() -> bool:
    """Vero con "Run workflow" su GitHub. cron-job.org usa lo stesso avvio, ma con riepilogo=false."""
    return os.getenv("GITHUB_EVENT_NAME") == "workflow_dispatch" and os.getenv("RIEPILOGO") != "false"


def invia_riepilogo(righe: list[str]) -> None:
    traduzione, _ = traduci("Bonjour, je vends ma console")
    righe = ["Controllo manuale completato.", *righe,
             f"Traduzione automatica: {'ok' if traduzione else 'non disponibile'}"]
    notifiche.invia("✅ Monitor attivo", "\n".join(righe),
                    f"https://github.com/{os.getenv('GITHUB_REPOSITORY')}/actions")


def stampa_prova(fonti: list[Fonte]) -> None:
    """Mostra l'esito dei filtri sul titolo per ogni annuncio online, senza avvisi né memoria."""
    for ricerca in ricerche_attive(Stato()):
        for fonte in fonti:
            if fonte.nome not in ricerca.parametri.fonti:
                continue
            for testo in ricerca.testi_per(fonte.nome):
                for annuncio in fonte.cerca(ricerca, testo):
                    motivo = ricerca.motivo_titolo(annuncio)
                    esito = f"NO ({motivo})" if motivo else "OK"
                    print(f"[{ricerca.nome:17}|{fonte.nome:6}] {annuncio.prezzo:5.0f} €  {esito:35}  "
                          f"{annuncio.titolo}  {annuncio.url}")
