"""Lettura delle pagine dei siti, su esempi ridotti all'essenziale."""

import json
from types import SimpleNamespace

import pytest

from monitor.annuncio import Annuncio
from monitor.fonti import Ebay, Subito, Vinted
from monitor.ricerche import PS5


def rispondi(fonte, contenuto):
    """Sostituisce la rete: ogni richiesta della fonte riceve questo contenuto."""
    risposta = SimpleNamespace(status_code=200, raise_for_status=lambda: None,
                               text=contenuto, json=lambda: contenuto)
    fonte.sessione = SimpleNamespace(get=lambda *_, **__: risposta, post=lambda *_, **__: risposta)
    return fonte


@pytest.mark.parametrize("attributo, titolo, modello, prezzo", [
    ("PS5 Pro, 2TB, brand: PlayStation, condizioni: Ottime, 460.00 €, 483.70 €", "PS5 Pro, 2TB", "", 460),
    ("Mac M3, brand: Apple, modello: MacBook Pro 2023, condizioni: Buone, 1,5 €, 2,5 €",
     "Mac M3", "MacBook Pro 2023", 1.5),
    ("Mac M3, Brand: Apple, Condizioni: Buone, 900.00 €", "Mac M3", "", 900),
    ("Vendo a 400 €, trattabili, 450.00 €, 470.00 €", "Vendo a 400 €, trattabili", "", 450),
])
def test_vinted_risultati(attributo, titolo, modello, prezzo):
    pagina = f'<a href="/items/12-x?referrer=catalog" class="c"><span></span><div title="{attributo}"></div></a>'
    [annuncio] = rispondi(Vinted(), pagina * 2).cerca(PS5, "ps5 pro")   # doppione: conta una volta
    assert (annuncio.titolo, annuncio.modello, annuncio.prezzo) == (titolo, modello, prezzo)
    assert (annuncio.id, annuncio.url) == (12, "https://www.vinted.it/items/12-x")


def test_vinted_link_con_altri_attributi_prima_dell_indirizzo():
    pagina = ('<a class="c" data-testid="x" href="/items/12-x?referrer=catalog"><span>PS5</span>'
              '<div title="PS5 Pro, brand: PlayStation, 460.00 €, 483.70 €"></div></a>')
    [annuncio] = rispondi(Vinted(), pagina).cerca(PS5, "ps5 pro")
    assert (annuncio.id, annuncio.titolo, annuncio.prezzo) == (12, "PS5 Pro", 460)


def test_vinted_pagina_sconosciuta():
    with pytest.raises(RuntimeError):
        rispondi(Vinted(), "<html></html>").cerca(PS5, "ps5 pro")


def test_vinted_nessun_articolo_trovato():
    pagina = '<div data-testid="search-empty-state">Nessun articolo trovato</div>'
    assert rispondi(Vinted(), pagina).cerca(PS5, "ps5 pro") == []


def test_vinted_dettagli():
    pagina = r'{\"feedback_count\":32,\"feedback_reputation\":0.98} "description":"Perfetta \"come\nnuova\""'
    annuncio = Annuncio(id=1, fonte="Vinted", titolo="", prezzo=1, url="")
    rispondi(Vinted(), pagina).leggi_dettagli(annuncio)
    assert (annuncio.recensioni, annuncio.stelle) == (32, 4.9)
    assert annuncio.descrizione == 'Perfetta "come\nnuova"'


def test_subito():
    voce = {"subject": "PS5 Pro", "body": "Come nuova", "urls": {"default": "https://www.subito.it/x-99.htm"},
            "features": {"/price": {"values": [{"key": "450"}]}}, "geo": {"town": {"value": "Roma"}},
            "advertiser": {"userId": "7"}}
    dati = {"props": {"pageProps": {"initialState": {"items": {"originalList": [{"item": voce}, {"item": {}}]}}}}}
    pagina = f'<script id="__NEXT_DATA__" type="application/json">{json.dumps(dati)}</script>'
    sito = Subito()
    [annuncio] = rispondi(sito, pagina).cerca(PS5, "ps5 pro")
    assert (annuncio.id, annuncio.prezzo, annuncio.luogo) == ("s99", 450, "Roma")
    assert annuncio.descrizione == "Come nuova"

    rispondi(sito, {"reputation": {"feedback": {"receivedCount": 16, "overallScore": 0.73}}}).leggi_dettagli(annuncio)
    assert (annuncio.recensioni, annuncio.stelle) == (16, 3.65)


def test_ebay_solo_paesi_ue():
    voci = [{"itemId": f"v1|{n}|0", "title": "PS5 Pro", "price": {"value": "400.00"},
             "itemLocation": {"country": paese},
             "seller": {"feedbackScore": 32, "feedbackPercentage": "98.0"}} for n, paese in enumerate(["IT", "US"])]
    [annuncio] = rispondi(Ebay(), {"access_token": "x", "itemSummaries": voci}).cerca(PS5, "ps5 pro")
    assert (annuncio.id, annuncio.id_api, annuncio.luogo) == ("e0", "v1|0|0", "IT")
    assert (annuncio.recensioni, annuncio.stelle) == (32, 4.9)
