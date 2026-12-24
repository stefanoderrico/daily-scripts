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


def telegram_configurato() -> bool:
    return bool(os.getenv("TELEGRAM_BOT_TOKEN") and os.getenv(CHAT_PRINCIPALE))


def segnala(annuncio: Annuncio, ricerca: Ricerca, prezzo_precedente: float | None = None) -> bool:
    """Avvisa di un annuncio nuovo o, se c'è un prezzo precedente, ribassato. False se l'invio fallisce."""
    provenienza = f"{annuncio.fonte}, {annuncio.luogo}" if annuncio.luogo else annuncio.fonte
    if prezzo_precedente is None:
        intestazione = f"{ricerca.nome} a {annuncio.prezzo:.0f} € ({provenienza})"
    else:
        intestazione = (f"📉 {ricerca.nome}: da {prezzo_precedente:.0f} a {annuncio.prezzo:.0f} € "
                        f"({provenienza})")
    chat = os.getenv(CHAT_PER_FONTE.get(annuncio.fonte, "")) or os.getenv(ricerca.chat)
    return invia(intestazione, annuncio.titolo, annuncio.url, chat)


def invia(intestazione: str, testo: str, url: str, chat: str | None = None) -> bool:
    """Manda un messaggio alla chat indicata o, se manca, a quella principale."""
    if sys.platform == "darwin":
        _notifica_mac(intestazione, testo, url)
    if not telegram_configurato():
        return True
    try:
        risposta = requests.post(
            f"https://api.telegram.org/bot{os.getenv('TELEGRAM_BOT_TOKEN')}/sendMessage", timeout=20,
            json={"chat_id": chat or os.getenv(CHAT_PRINCIPALE), "text": f"{intestazione}\n{testo}\n{url}"})
    except requests.exceptions.RequestException as errore:
        log.error("Telegram non raggiungibile: %s", errore)
        return False
    if not risposta.ok:
        log.error("Telegram ha rifiutato il messaggio (%s): %s", risposta.status_code, risposta.text)
    return risposta.ok


def _notifica_mac(titolo: str, testo: str, url: str) -> None:
    if shutil.which("terminal-notifier"):   # notifica cliccabile, che apre l'annuncio
        comando = ["terminal-notifier", "-title", titolo, "-message", testo, "-open", url, "-sound", "Glass"]
    else:
        # titolo e testo passano come argomenti: nessun problema con virgolette e simili
        comando = ["osascript", "-e", "on run argv", "-e",
                   'display notification (item 2 of argv) with title (item 1 of argv) sound name "Glass"',
                   "-e", "end run", titolo, testo]
    subprocess.run(comando, check=False)
