"""Il giro completo, con un sito e un Telegram finti."""

import json
from dataclasses import replace

import pytest

from monitor import controllo, notifiche, parametri, stato
from monitor.annuncio import Annuncio
from monitor.controllo import Controllo
from monitor.fonti import Fonte
from monitor.ricerche import MACBOOK
from monitor.stato import Stato


class SitoFinto(Fonte):
    nome = "Vinted"

    def __init__(self):
        self.annunci = []
        self.descrizione_leggibile = True

    def cerca(self, ricerca, testo):
        return [replace(annuncio) for annuncio in self.annunci]

    def leggi_dettagli(self, annuncio):
        if not self.descrizione_leggibile:
            raise ConnectionError("403")
        annuncio.descrizione = "M3 Pro"


def macbook(id_annuncio, prezzo=1000):
    return Annuncio(id=id_annuncio, fonte="Vinted", titolo="MacBook Pro 16", prezzo=prezzo, url="https://x")


@pytest.fixture
def sito():
    return SitoFinto()


@pytest.fixture
def avvisi(monkeypatch):
    """Gli avvisi mandati. Mettere avvisi.funziona = False per simulare un rifiuto di Telegram."""
    class Avvisi(list):
        funziona = True

    mandati = Avvisi()

    def segnala(annuncio, ricerca, prezzo_precedente=None):
        if mandati.funziona:
            mandati.append((annuncio.id, prezzo_precedente))
        return mandati.funziona

    monkeypatch.setattr(notifiche, "segnala", segnala)
    return mandati


@pytest.fixture
def giro(sito, avvisi, tmp_path, monkeypatch):
    """Esegue un controllo completo, rileggendo la memoria da disco come su GitHub."""
    monkeypatch.setattr(controllo, "RICERCHE", (MACBOOK,))
    monkeypatch.setattr(controllo, "pausa", lambda *_: None)
    monkeypatch.setattr(parametri, "configurati", lambda: False)

    def esegui(*annunci):
        sito.annunci = list(annunci)
        Controllo([sito], Stato(tmp_path)).esegui()

    esegui(macbook(1))   # il primo avvio memorizza senza avvisare
    assert avvisi == []
    return esegui


def test_avvisa_una_volta_sola(giro, avvisi):
    giro(macbook(1), macbook(2))
    giro(macbook(1), macbook(2))
    assert avvisi == [(2, None)]


def test_avvisa_dei_ribassi(giro, avvisi):
    giro(macbook(1, 1200))
    giro(macbook(1, 1199.8))
    assert avvisi == []
    giro(macbook(1, 900))
    assert avvisi == [(1, 1199.8)]


def test_riprova_se_telegram_rifiuta(giro, avvisi):
    avvisi.funziona = False
    with pytest.raises(RuntimeError, match="1 avvisi non inviati"):
        giro(macbook(2))
    avvisi.funziona = True
    giro(macbook(2))
    assert avvisi == [(2, None)]


def test_riprova_se_la_descrizione_non_si_legge(giro, avvisi, sito):
    sito.descrizione_leggibile = False
    giro(macbook(2), macbook(1, 800))
    assert avvisi == []
    sito.descrizione_leggibile = True
    giro(macbook(2), macbook(1, 800))
    assert avvisi == [(2, None), (1, 1000)]


def test_errore_se_vinted_non_risponde(giro, sito, monkeypatch):
    def cerca(*_):
        raise ConnectionError("403")
    monkeypatch.setattr(sito, "cerca", cerca)
    with pytest.raises(RuntimeError, match="Vinted non risponde"):
        giro()


@pytest.fixture
def pagina(monkeypatch):
    """La riga dei MacBook su Supabase. Mettere pagina["guasto"] = True per simulare un errore."""
    riga = {"ricerca": MACBOOK.nome, "posizione": 1, "proprietario": "x", "guasto": False,
            "attiva": True, "prezzo_min": 250, "prezzo_max": 1750, "prezzo_min_vinted": None,
            "recensioni_vinted": 0, "stelle_vinted": 0, "esclusioni": [], "regole_spente": []}

    def scarica():
        if riga["guasto"]:
            raise ConnectionError("503")
        return [dict(riga)]

    monkeypatch.setattr(parametri, "scarica", scarica)
    monkeypatch.setattr(parametri, "configurati", lambda: True)
    return riga


def test_usa_i_parametri_della_pagina(giro, avvisi, pagina):
    pagina["prezzo_max"] = 900
    giro(macbook(2, 1000), macbook(3, 800))
    assert avvisi == [(3, None)]


def test_se_supabase_non_risponde_usa_gli_ultimi_parametri(giro, avvisi, pagina):
    pagina["prezzo_max"] = 900
    giro()
    pagina["guasto"] = True
    giro(macbook(2, 1000), macbook(3, 800))
    assert avvisi == [(3, None)]


def test_parametri_non_validi_non_vengono_memorizzati(giro, avvisi, pagina):
    del pagina["prezzo_max"]
    giro(macbook(2))
    pagina["guasto"] = True
    giro(macbook(3))
    assert avvisi == [(2, None), (3, None)]


@pytest.mark.parametrize("esclusione", [
    {"dove": "titolo", "parole": [""], "in_ordine": False},      # scarterebbe tutto
    {"dove": "prezzo", "parole": ["x"], "in_ordine": False},
])
def test_esclusione_non_valida(giro, avvisi, pagina, esclusione):
    pagina["esclusioni"] = [esclusione]
    giro(macbook(2))
    assert avvisi == [(2, None)]


def test_ricerca_spenta_e_riaccesa(giro, avvisi, pagina):
    pagina["attiva"] = False
    giro(macbook(2))
    pagina["attiva"] = True
    giro(macbook(2), macbook(3))   # riparte come nuova: gli annunci già online non si segnalano
    assert avvisi == []
    giro(macbook(4))
    assert avvisi == [(4, None)]


def test_la_memoria_non_dimentica_gli_annunci_online(tmp_path, monkeypatch):
    monkeypatch.setattr(stato, "MAX_ANNUNCI", 3)
    (tmp_path / "vinted_seen.json").write_text(json.dumps(["#init:x", 1, "s2", 3]))
    (tmp_path / "vinted_prezzi.json").write_text(json.dumps({"1": 10.0, "s2": 20.0}))
    memoria = Stato(tmp_path)
    for id_annuncio in (1, 4):   # il più vecchio è ancora online, e ne arriva uno nuovo
        memoria.registra(macbook(id_annuncio, 5))
    memoria.salva()
    assert json.loads((tmp_path / "vinted_seen.json").read_text()) == ["#init:x", 3, 1, 4]
    assert json.loads((tmp_path / "vinted_prezzi.json").read_text()) == {"1": 5, "4": 5}


@pytest.mark.parametrize("ok", [True, False])
def test_telegram(monkeypatch, ok):
    richieste = []

    class Risposta:
        status_code, text = 400, "chat not found"

    def post(url, json, timeout):
        richieste.append(json)
        risposta = Risposta()
        risposta.ok = ok
        return risposta

    monkeypatch.setattr(notifiche.requests, "post", post)
    monkeypatch.setattr(notifiche.sys, "platform", "linux")
    for variabile in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "TELEGRAM_CHAT_ID_MAC", "TELEGRAM_CHAT_ID_SUBITO"):
        monkeypatch.setenv(variabile, variabile)

    assert notifiche.segnala(macbook(1), MACBOOK) is ok
    notifiche.segnala(replace(macbook(1), fonte="Subito", luogo="Roma"), MACBOOK, prezzo_precedente=1200)
    assert [r["chat_id"] for r in richieste] == ["TELEGRAM_CHAT_ID_MAC", "TELEGRAM_CHAT_ID_SUBITO"]
    assert richieste[1]["text"].startswith("📉 MacBook Pro 16: da 1200 a 1000 € (Subito, Roma)\nMacBook Pro 16\n")
