"""Traduzione in italiano con Google Translate (servizio gratuito, non ufficiale)."""

import logging
import re

from curl_cffi import requests

log = logging.getLogger(__name__)

URL = "https://translate.googleapis.com/translate_a/single"
MAX_CARATTERI = 4500
CARATTERI_PER_RICHIESTA = 1500


def traduci(testo: str) -> tuple[str, str | None]:
    """Restituisce (traduzione, codice della lingua originale), oppure ("", None) se non riesce.

    Un errore non blocca il controllo: i filtri lavorano comunque sul testo originale.
    """
    testo = re.sub(r"#\w+", " ", testo)             # gli hashtag sono solo riempitivo
    testo = " ".join(testo.split())[:MAX_CARATTERI]
    traduzioni, lingua = [], None
    try:
        for inizio in range(0, len(testo), CARATTERI_PER_RICHIESTA):
            risposta = requests.get(URL, timeout=15, params={
                "client": "gtx", "sl": "auto", "tl": "it", "dt": "t",
                "q": testo[inizio:inizio + CARATTERI_PER_RICHIESTA]})
            risposta.raise_for_status()
            # formato: [[["frase tradotta", "frase originale", …], …], …, "lingua", …]
            dati = risposta.json()
            traduzioni.append("".join(frase[0] for frase in dati[0] or [] if frase[0]))
            lingua = lingua or dati[2].lower()
    except Exception as errore:   # servizio non ufficiale: può fallire o cambiare formato
        log.warning("Traduzione non riuscita: %s", errore)
        return "", None
    return " ".join(traduzioni), lingua
