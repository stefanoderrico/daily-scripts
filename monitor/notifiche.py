"""Invio degli avvisi su Telegram (e, sul Mac, anche come notifica di sistema)."""

import logging
import os
import shutil
import subprocess
import sys

from curl_cffi import requests

from .annuncio import Annuncio
from .ricerche import Ricerca

log = logging.getLogger(__name__)

CHAT_PRINCIPALE = "TELEGRAM_CHAT_ID"
# Fonti con un gruppo Telegram tutto loro, al posto di quello della ricerca.
CHAT_PER_FONTE = {"Subito": "TELEGRAM_CHAT_ID_SUBITO"}
# Gruppo con gli argomenti attivi: ogni ricerca creata dalla pagina web ha la sua sezione.
CHAT_ARGOMENTI = "TELEGRAM_CHAT_ID_ARGOMENTI"


class ErroreTelegram(Exception):
    """Telegram non risponde oppure rifiuta la richiesta."""


class ArgomentoEliminato(ErroreTelegram):
    """La sezione del gruppo a cui si voleva scrivere non c'è più."""


def telegram_configurato() -> bool:
    return bool(os.getenv("TELEGRAM_BOT_TOKEN") and os.getenv(CHAT_PRINCIPALE))


def apri_argomenti(ricerche: list[Ricerca], argomenti: dict[str, int]) -> None:
    """Crea nel gruppo le sezioni che mancano e ne scrive il numero in argomenti (nome della ricerca -> numero)."""
    if not telegram_configurato() or not os.getenv(CHAT_ARGOMENTI):
        return
    for ricerca in ricerche:
        if ricerca.creata_dalla_pagina and ricerca.nome not in argomenti:
            try:
                sezione = _chiedi("createForumTopic", {"chat_id": os.getenv(CHAT_ARGOMENTI), "name": ricerca.nome})
                argomenti[ricerca.nome] = sezione["message_thread_id"]
            except ErroreTelegram as errore:   # si riprova al prossimo giro; intanto avvisa nella sezione generale
                log.error("Sezione di Telegram '%s' non creata: %s", ricerca.nome, errore)


def segnala(annuncio: Annuncio, ricerca: Ricerca, argomenti: dict[str, int],
            prezzo_precedente: float | None = None, silenzioso: bool = False) -> bool:
    """Avvisa di un annuncio nuovo o, se c'è un prezzo precedente, ribassato. False se l'invio fallisce."""
    provenienza = f"{annuncio.fonte}, {annuncio.luogo}" if annuncio.luogo else annuncio.fonte
    if prezzo_precedente is None:
        intestazione = f"{ricerca.nome} a {annuncio.prezzo:.0f} € ({provenienza})"
    else:
        intestazione = (f"📉 {ricerca.nome}: da {prezzo_precedente:.0f} a {annuncio.prezzo:.0f} € "
                        f"({provenienza})")
    if not ricerca.creata_dalla_pagina:
        chat = os.getenv(CHAT_PER_FONTE.get(annuncio.fonte, "")) or os.getenv(ricerca.chat)
        return invia(intestazione, annuncio.titolo, annuncio.url, chat, silenzioso=silenzioso)

    gruppo = os.getenv(CHAT_ARGOMENTI)   # se manca, l'avviso va alla chat principale
    try:
        return invia(intestazione, annuncio.titolo, annuncio.url, gruppo,
                     argomenti.get(ricerca.nome) if gruppo else None, silenzioso)
    except ArgomentoEliminato:
        del argomenti[ricerca.nome]      # si ricrea al prossimo giro; intanto si usa la sezione generale
        return invia(intestazione, annuncio.titolo, annuncio.url, gruppo, silenzioso=silenzioso)


def invia(intestazione: str, testo: str, url: str = "", chat: str | None = None, argomento: int | None = None,
          silenzioso: bool = False) -> bool:
    """Manda un messaggio alla chat indicata o, se manca, a quella principale."""
    if sys.platform == "darwin":
        _notifica_mac(intestazione, testo, url)
    if not telegram_configurato():
        return True
    dati = {"chat_id": chat or os.getenv(CHAT_PRINCIPALE), "text": f"{intestazione}\n{testo}\n{url}".strip()}
    if argomento:
        dati["message_thread_id"] = argomento
    if silenzioso:
        dati["disable_notification"] = True
    try:
        _chiedi("sendMessage", dati)
    except ArgomentoEliminato:
        raise
    except ErroreTelegram as errore:
        log.error("Avviso non inviato: %s", errore)
        return False
    return True


def _chiedi(metodo: str, dati: dict) -> dict:
    """Chiama un metodo della Bot API e ne restituisce il risultato."""
    try:
        risposta = requests.post(f"https://api.telegram.org/bot{os.getenv('TELEGRAM_BOT_TOKEN')}/{metodo}",
                                 timeout=20, json=dati)
    except requests.exceptions.RequestException as errore:
        raise ErroreTelegram(f"Telegram non raggiungibile: {errore}") from errore
    if "message thread not found" in risposta.text:
        raise ArgomentoEliminato
    if not risposta.ok:
        raise ErroreTelegram(f"Telegram ha rifiutato la richiesta ({risposta.status_code}): {risposta.text}")
    return risposta.json()["result"]


def _notifica_mac(titolo: str, testo: str, url: str) -> None:
    if shutil.which("terminal-notifier"):   # notifica cliccabile, che apre l'annuncio
        comando = ["terminal-notifier", "-title", titolo, "-message", testo, "-sound", "Glass"]
        if url:
            comando += ["-open", url]
    else:
        # titolo e testo passano come argomenti: nessun problema con virgolette e simili
        comando = ["osascript", "-e", "on run argv", "-e",
                   'display notification (item 2 of argv) with title (item 1 of argv) sound name "Glass"',
                   "-e", "end run", titolo, testo]
    subprocess.run(comando, check=False)
