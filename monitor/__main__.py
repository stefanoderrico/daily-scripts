"""Punto di ingresso.

    python -m monitor           un solo controllo (è quello che esegue GitHub Actions)
    python -m monitor --loop    controlli continui, uno ogni 5-6 minuti
    python -m monitor --test    mostra cosa passa i filtri sul titolo, senza avvisi
    python -m monitor --regole  aggiorna l'elenco delle regole mostrato dalla pagina web
"""

import argparse
import json
import logging
import sys
from pathlib import Path

from .controllo import Controllo, pausa, stampa_prova
from .fonti import fonti_attive
from .notifiche import telegram_configurato
from .ricerche import elenco_regole
from .stato import Stato

log = logging.getLogger(__name__)

FILE_REGOLE = Path(__file__).resolve().parent.parent / "pagina" / "src" / "regole.json"


def main() -> int:
    opzioni = argparse.ArgumentParser(prog="monitor", description="Monitor di annunci dell'usato")
    opzioni.add_argument("--loop", action="store_true", help="ripete il controllo ogni 5-6 minuti")
    opzioni.add_argument("--test", action="store_true", help="mostra l'esito dei filtri senza avvisare")
    opzioni.add_argument("--regole", action="store_true", help="aggiorna l'elenco per la pagina web")
    argomenti = opzioni.parse_args()

    if argomenti.regole:
        FILE_REGOLE.write_text(json.dumps(elenco_regole(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return 0

    logging.basicConfig(level=logging.INFO, format="[%(asctime)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S",
                        handlers=[logging.StreamHandler(sys.stdout),
                                  logging.FileHandler("vinted_monitor.log", encoding="utf-8")])

    fonti = fonti_attive()
    if argomenti.test:
        stampa_prova(fonti)
        return 0
    if not telegram_configurato():
        log.warning("TELEGRAM_BOT_TOKEN o TELEGRAM_CHAT_ID non impostati: nessun avviso su Telegram")

    controllo = Controllo(fonti, Stato())
    while True:
        riuscito = True
        try:
            controllo.esegui()
        except Exception as errore:
            log.error("Errore: %s", errore)
            riuscito = False
        if not argomenti.loop:
            return 0 if riuscito else 1
        pausa(5 * 60, 6 * 60)


if __name__ == "__main__":
    sys.exit(main())
