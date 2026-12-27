"""Tiene d'occhio i siti: segnala quando uno smette di rispondere e quando riprende.

Un rifiuto ogni tanto è normale, quindi si avvisa solo se dura. Se a fermarsi è il monitor stesso, da qui
non può accorgersene: per quello la pagina web mostra l'ora dell'ultimo controllo.
"""

from datetime import datetime, timedelta

from . import notifiche

ATTESA = timedelta(minutes=30)


def aggiorna(siti: dict[str, dict | None], errori: dict[str, str | None], adesso: datetime) -> None:
    """Aggiorna i siti con l'esito di un giro e manda gli avvisi.

    siti: per ogni sito None se funziona, altrimenti da quando non risponde, l'errore e se si è già avvisato.
    errori: per ogni sito interrogato in questo giro, None se ha risposto, altrimenti l'errore.
    """
    for nome in siti.keys() - errori.keys():   # nessuna ricerca lo usa più
        del siti[nome]
    for nome, errore in errori.items():
        guasto = siti.get(nome)
        if errore is None:
            avvisato = guasto is not None and guasto["avvisato"]
            if not avvisato or notifiche.invia(f"✅ {nome} ha ripreso a rispondere", "I controlli sono ripartiti."):
                siti[nome] = None
            continue

        guasto = guasto or {"dal": adesso.isoformat(timespec="seconds"), "avvisato": False}
        guasto["errore"] = errore
        durata = adesso - datetime.fromisoformat(guasto["dal"])
        if durata >= ATTESA and not guasto["avvisato"]:
            guasto["avvisato"] = notifiche.invia(
                f"⚠️ {nome} non risponde da {durata.total_seconds() // 60:.0f} minuti",
                f"Errore: {errore}\nRiprovo a ogni controllo e ti avviso quando riprende.")
        siti[nome] = guasto
