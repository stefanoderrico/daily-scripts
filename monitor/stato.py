"""La memoria tra un'esecuzione e l'altra: annunci già visti, ultimi prezzi, parametri e salute dei siti."""

import json
from datetime import datetime
from pathlib import Path

CARTELLA_DATI = Path(__file__).resolve().parent.parent / "dati"
MAX_ANNUNCI = 10_000


class Stato:
    """Legge e scrive cinque file JSON. È l'unica classe che sa come sono conservati i dati.

    Su GitHub la cartella è una copia del ramo "dati", che il workflow scarica e ripubblica.

    Un annuncio si riconosce dalla chiave che gli dà la ricerca (vedi Ricerca.chiave).

    vinted_seen.json    lista con le chiavi degli annunci visti, dal più vecchio al più recente,
                        e i segnaposto "#init:…" delle ricerche già avviate almeno una volta
    vinted_prezzi.json  chiave (come stringa) -> ultimo prezzo visto
    parametri.json      ultimi parametri ricevuti dalla pagina web, di riserva se Supabase non risponde
    argomenti.json      nome della ricerca -> numero della sua sezione nel gruppo Telegram
    salute.json         ora dell'ultimo controllo e siti che non rispondono; lo legge anche la pagina web
    """

    def __init__(self, cartella: Path = CARTELLA_DATI) -> None:
        self._file_visti = cartella / "vinted_seen.json"
        self._file_prezzi = cartella / "vinted_prezzi.json"
        self._file_parametri = cartella / "parametri.json"
        self._file_argomenti = cartella / "argomenti.json"
        self._file_salute = cartella / "salute.json"
        # Un dizionario senza valori fa da insieme ordinato: ricerca immediata e ordine di arrivo.
        self._visti = dict.fromkeys(self._leggi(self._file_visti, []))
        self._prezzi = self._leggi(self._file_prezzi, {})
        self.parametri = self._leggi(self._file_parametri, [])
        self.argomenti = self._leggi(self._file_argomenti, {})
        self.siti = self._leggi(self._file_salute, {}).get("siti", {})   # vedi salute.py
        self._online = set()   # annunci incontrati in questa esecuzione

    @staticmethod
    def _leggi(file: Path, predefinito):
        # Un file rovinato deve fermare il programma: ripartire da zero farebbe perdere la memoria.
        return json.loads(file.read_text()) if file.exists() else predefinito

    def gia_visto(self, chiave: int | str) -> bool:
        return chiave in self._visti

    def ultimo_prezzo(self, chiave: int | str) -> float | None:
        return self._prezzi.get(str(chiave))

    def registra(self, chiave: int | str, prezzo: float) -> None:
        self._visti[chiave] = None
        self._online.add(chiave)
        if prezzo > 0:
            self._prezzi[str(chiave)] = prezzo

    def avviata(self, segnaposto: str) -> bool:
        return segnaposto in self._visti

    def segna_avviata(self, segnaposto: str) -> None:
        self._visti[segnaposto] = None

    def dimentica(self, tranne_segnaposti: set[str], tranne_ricerche: set[str]) -> None:
        """Elimina gli altri segnaposto e gli annunci delle altre ricerche con una memoria separata."""
        def serve(chiave: int | str) -> bool:
            if str(chiave).startswith("#"):
                return chiave in tranne_segnaposti
            ricerca, separatore, _ = str(chiave).rpartition(":")   # "nome:id", vedi Ricerca.chiave
            return not separatore or ricerca in tranne_ricerche
        self._visti = {chiave: None for chiave in self._visti if serve(chiave)}

    def salva(self, adesso: datetime) -> None:
        segnaposti = [x for x in self._visti if str(x).startswith("#")]
        annunci = [x for x in self._visti if not str(x).startswith("#")]
        if len(annunci) > MAX_ANNUNCI:
            # Si dimenticano i più vecchi, ma mai quelli ancora online: tornerebbero come nuovi.
            annunci.sort(key=lambda x: x in self._online)   # ordinamento stabile: online in fondo
            annunci = annunci[-MAX_ANNUNCI:]
        prezzi = {str(x): self._prezzi[str(x)] for x in annunci if str(x) in self._prezzi}
        self._file_visti.parent.mkdir(exist_ok=True)
        self._file_visti.write_text(json.dumps(segnaposti + annunci))
        self._file_prezzi.write_text(json.dumps(prezzi, separators=(",", ":")))
        self._file_parametri.write_text(json.dumps(self.parametri, ensure_ascii=False, indent=1))
        salute = {"ultimo_controllo": adesso.isoformat(timespec="seconds"), "siti": self.siti}
        self._file_salute.write_text(json.dumps(salute, ensure_ascii=False, indent=1))
        self._file_argomenti.write_text(json.dumps(self.argomenti, ensure_ascii=False, indent=1))
