"""Casi reali e verosimili: che cosa deve passare e che cosa no."""

import json
from dataclasses import replace

import pytest

from monitor import filtri
from monitor.__main__ import FILE_REGOLE
from monitor.annuncio import Annuncio, normalizza
from monitor.parametri import FONTI, Condizione, Parametri, interpreta
from monitor.ricerche import IPAD, MACBOOK, PS5, REGOLE_GENERICHE, RICERCHE, crea_ricerche, elenco_regole


@pytest.fixture(autouse=True)
def senza_traduzione(monkeypatch):
    monkeypatch.setattr(filtri, "traduci", lambda testo: ("", None))


def motivo(ricerca, titolo, prezzo=450, fonte="Vinted", **campi):
    campi = {"descrizione": "", "recensioni": 20, "stelle": 5.0} | campi
    campi["descrizione"] = normalizza(campi["descrizione"])
    annuncio = Annuncio(id=1, fonte=fonte, titolo=normalizza(titolo), prezzo=prezzo, url="", **campi)
    return ricerca.motivo_titolo(annuncio) or ricerca.motivo_descrizione(annuncio)


@pytest.mark.parametrize("ricerca, titolo, campi", [
    (MACBOOK, "MacBook Pro 16 M3 Pro", {"prezzo": 1500}),
    (MACBOOK, "MacBook Pro M4", {"prezzo": 1500}),
    (MACBOOK, "MacBook Pro 16 M3 Max", {"prezzo": 1700}),
    (MACBOOK, "MacBook Pro 16 M2 Max", {"descrizione": "Ram 64GB"}),
    (MACBOOK, "MacBook Pro 16 pollici", {"descrizione": "M4 Pro, molto meglio del mio vecchio M1"}),
    (MACBOOK, "Portatile M3 Pro", {"modello": "MacBook Pro 2023"}),
    (MACBOOK, "MacBook Pro 16 M3 Pro", {"recensioni": 0, "stelle": 0}),
    (IPAD, "iPad Pro 11 M4", {}),
    (IPAD, "iPad Pro 11", {"descrizione": "chip M4, 256 GB"}),
    (IPAD, "iPad Pro 11", {"modello": "iPad Pro 11 (2024)"}),
    (IPAD, "iPad Pro M4 + custodia", {"modello": "iPad Pro 11 (2024)"}),
    (PS5, "PS5 Pro 2TB", {}),
    (PS5, "PS5Pro come nuova", {}),
    (PS5, "PS5 Pro™ 2TB", {}),
    (PS5, "PS5 Pro + controller Victrix", {}),
    (PS5, "PS5 Pro + lettore disco", {"descrizione": "Vendo la console, foto reali"}),
    (PS5, "PS5 Pro", {"descrizione": "Con base di ricarica"}),
    (PS5, "PS5 Pro", {"prezzo": 150, "fonte": "Subito", "recensioni": 0}),
    (PS5, "PS5 Pro", {"fonte": "Subito", "descrizione": "Pagamento PayPal"}),
])
def test_passa(ricerca, titolo, campi):
    assert motivo(ricerca, titolo, **campi) is None


@pytest.mark.parametrize("ricerca, titolo, campi, atteso", [
    (MACBOOK, "Cerco MacBook Pro 16 M3", {}, "contiene"),
    (MACBOOK, "MacBook Pro 16 M1Max", {}, "contiene"),
    (MACBOOK, "Portatile Apple", {"modello": "MacBook Pro 2021"}, "contiene"),
    (MACBOOK, "MacBook Pro 14 M3 Pro", {}, "contiene"),
    (MACBOOK, "MacBook Pro 16 M2 Pro 16GB", {}, "32 GB"),
    (MACBOOK, "MacBook Pro 16 2023", {}, "chip non indicato"),
    (MACBOOK, "MacBook Pro 16 M3 Pro", {"prezzo": 1700}, "sopra 1600"),
    (MACBOOK, "MacBook Pro M3", {"descrizione": 'schermo da 14"'}, "descrizione cita"),
    (IPAD, "iPad Pro 11", {}, "modello non indicato"),
    (IPAD, "iPad Pro 13 pollici M4", {}, "contiene"),
    (IPAD, "Custodia per iPad Pro M4", {}, "accessorio"),
    (IPAD, "Custodia magnetica", {"modello": "iPad Pro 11 (2024)"}, "accessorio"),
    (IPAD, "iPad Pro 11 M4", {"recensioni": 5}, "venditore"),
    (PS5, "PS5 Pro", {"prezzo": 260}, "prezzo"),
    (PS5, "PS5 slim pro", {}, "contiene"),
    (PS5, "Lettore disco per PS5 Pro", {}, "accessorio"),
    (PS5, "Victrix Pro FS 12 Arcade Fight Leverless -PS5-PC", {"fonte": "Subito"}, "contiene"),
    (PS5, "Hori Pro arcade per PS5", {"fonte": "Subito"}, "accessorio"),
    (PS5, "Foto PS5 Pro", {}, "contiene"),
    (PS5, "PS5 Pro", {"stelle": 4.4}, "venditore"),
    (PS5, "PS5 Pro", {"descrizione": "Pagamento PаyPаl"}, "truffa"),      # "а" cirilliche
    (PS5, "PS5 Pro", {"descrizione": "je vends une photo"}, "truffa"),
    (PS5, "PS5 Pro", {"descrizione": "Scrivimi prima di acquistare"}, "truffa"),
    (PS5, "PS5 Pro", {"descrizione": "#ps5 " * 16}, "hashtag"),
    (PS5, "PS5 Pro", {"fonte": "eBay", "descrizione": "solo bonifico"}, "truffa"),
])
def test_scartato(ricerca, titolo, campi, atteso):
    assert atteso in motivo(ricerca, titolo, **campi)


def test_truffa_riconosciuta_dalla_traduzione(monkeypatch):
    monkeypatch.setattr(filtri, "traduci", lambda testo: ("Vendo solo la foto", "pl"))
    assert "truffa" in motivo(PS5, "PS5 Pro", descrizione="Sprzedam tylko zdjęcie")


def test_lingua_insolita(monkeypatch):
    monkeypatch.setattr(filtri, "traduci", lambda testo: ("", "so"))
    assert "lingua insolita" in motivo(PS5, "PS5 Pro", descrizione="uno due tre quattro cinque")
    assert motivo(PS5, "PS5 Pro", descrizione="troppo corta") is None


SENZA_CAVI = [[["senza"], ["cavi"]]]                                           # senza → cavi
RITIRO_SENZA_CAVI = [[["senza"], ["cavi", "caricatore"]], [["ritiro", "a mano"]]]   # il caso più complesso


@pytest.mark.parametrize("dove, blocchi, titolo, descrizione, scartato", [
    ("titolo", [[["digital"]]], "PS5 Pro Digital", "", True),
    ("titolo", [[["digital"]]], "PS5 Pro digitale", "digital", False),      # solo parole intere
    ("titolo", [[["(nuova!)"]]], "PS5 Pro 2TB (nuova!)", "", True),
    ("descrizione", [[["graffi"]]], "PS5 Pro graffi", "perfetta", False),
    ("descrizione", [[["graffi"]]], "PS5 Pro", "Con graffi", True),
    ("descrizione", [[["dell'usato"]]], "PS5 Pro", "Mercato dell’usato", True),
    ("descrizione", [[["graffi", "segni d'uso"]]], "PS5 Pro", "Ha segni d'uso", True),
    ("ovunque", [[["senza"]], [["cavi"]]], "PS5 Pro senza scatola", "mancano i cavi", True),
    ("ovunque", [[["senza"]], [["cavi"]]], "PS5 Pro senza scatola", "", False),
    ("descrizione", SENZA_CAVI, "PS5 Pro", "Senza i suoi cavi", True),
    ("descrizione", SENZA_CAVI, "PS5 Pro", "I cavi, senza scatola", False),
    ("descrizione", SENZA_CAVI, "PS5 Pro", "Senza graffi, cavi inclusi", False),
    ("descrizione", SENZA_CAVI, "PS5 Pro", "Senza uno due tre quattro cavi", False),
    ("ovunque", SENZA_CAVI, "PS5 Pro senza", "cavi", False),                # testi diversi
    ("descrizione", RITIRO_SENZA_CAVI, "PS5 Pro", "Ritiro a Roma. Senza caricatore", True),
    ("descrizione", RITIRO_SENZA_CAVI, "PS5 Pro", "Consegna a mano, senza i cavi", True),
    ("descrizione", RITIRO_SENZA_CAVI, "PS5 Pro", "Senza cavi", False),
    ("descrizione", RITIRO_SENZA_CAVI, "PS5 Pro", "Ritiro a Roma, cavi inclusi", False),
])
def test_condizioni_dalla_pagina(dove, blocchi, titolo, descrizione, scartato):
    """La stessa condizione scarta un annuncio se è da escludere, lo lascia passare se è obbligatoria."""
    condizione = Condizione(dove, blocchi)
    da_escludere = replace(PS5, parametri=replace(PS5.parametri, esclusioni=(condizione,)))
    obbligatoria = replace(PS5, parametri=replace(PS5.parametri, requisiti=(condizione,)))
    assert bool(motivo(da_escludere, titolo, descrizione=descrizione)) is scartato
    assert bool(motivo(obbligatoria, titolo, descrizione=descrizione)) is not scartato


def test_condizioni_salvate_prima_dei_blocchi():
    riga = {"ricerca": "PS5 Pro", "prezzo_min": 0, "prezzo_max": 1,
            "requisiti": [{"dove": "titolo", "parole": ["a", "b"], "nome": "x"}],
            "esclusioni": [{"id": "x", "dove": "titolo", "parole": ["a", "b"], "in_ordine": False},
                           {"dove": "titolo", "parole": ["a", "b"], "in_ordine": True}]}
    parametri = interpreta([riga])["PS5 Pro"]
    assert parametri.requisiti == (Condizione("titolo", [[["a", "b"]]], "x"),)
    assert [str(esclusione) for esclusione in parametri.esclusioni] == ["a + b", "a → b"]


@pytest.mark.parametrize("ricerca, regola, titolo, campi", [
    (MACBOOK, "misure", "MacBook Pro 14 M3", {"descrizione": 'schermo da 14"'}),
    (IPAD, "chip", "iPad Pro 11", {}),
    (PS5, "accessori", "Controller arcade stick per PS5 Pro", {}),
    (PS5, "truffe", "PS5 Pro", {"descrizione": "solo bonifico"}),
])
def test_regola_spenta(ricerca, regola, titolo, campi):
    assert motivo(ricerca, titolo, **campi)
    for campo in ("regole_spente", "regole_eliminate"):
        spenta = replace(ricerca, parametri=replace(ricerca.parametri, **{campo: (regola,)}))
        assert motivo(spenta, titolo, **campi) is None


@pytest.mark.parametrize("campo, dove, scartato, scartato_senza_servizio", [
    ("esclusioni", "titolo", True, False),
    ("esclusioni", "ovunque", True, False),
    ("requisiti", "titolo", False, False),   # nel dubbio l'annuncio passa
    ("requisiti", "descrizione", False, False),
])
def test_condizioni_nella_traduzione(monkeypatch, campo, dove, scartato, scartato_senza_servizio):
    condizione = Condizione(dove, [[["guasta"]]])
    spenta = replace(PS5, parametri=replace(PS5.parametri, **{"esclusioni": (), campo: (condizione,)}))
    accesa = replace(spenta, parametri=replace(spenta.parametri, traduzione=True, traduzione_requisiti=True))
    annuncio = {"titolo": "PS5 Pro defekt", "descrizione": "defekt"}

    monkeypatch.setattr(filtri, "traduci", lambda testo: (testo.replace("defekt", "guasta"), "de"))
    assert bool(motivo(spenta, **annuncio)) is (campo == "requisiti")
    assert bool(motivo(accesa, **annuncio)) is scartato
    monkeypatch.setattr(filtri, "traduci", lambda testo: ("", None))
    assert bool(motivo(accesa, **annuncio)) is scartato_senza_servizio


def test_traduzione_solo_per_le_esclusioni(monkeypatch):
    monkeypatch.setattr(filtri, "traduci", lambda testo: (testo.replace("defekt", "guasta"), "de"))
    parametri = replace(PS5.parametri, traduzione=True)
    guasta = (Condizione("titolo", [[["guasta"]]]),)
    assert motivo(replace(PS5, parametri=replace(parametri, esclusioni=guasta)), "PS5 Pro defekt")
    assert motivo(replace(PS5, parametri=replace(parametri, requisiti=guasta)), "PS5 Pro defekt")


def test_parola_obbligatoria_assente_anche_dalla_traduzione(monkeypatch):
    monkeypatch.setattr(filtri, "traduci", lambda testo: (testo, "it"))
    parametri = replace(PS5.parametri, requisiti=(Condizione("titolo", [[["2tb"]]]),), traduzione=True,
                        traduzione_requisiti=True)
    assert motivo(replace(PS5, parametri=parametri), "PS5 Pro") == "manca: 2tb"


def test_condizioni_obbligatorie_valgono_tutte():
    requisiti = (Condizione("titolo", [[["2tb"]]]), Condizione("ovunque", [[["garanzia"]]]))
    ricerca = replace(PS5, parametri=replace(PS5.parametri, requisiti=requisiti))
    assert motivo(ricerca, "PS5 Pro 2tb") == "manca: garanzia"
    assert motivo(ricerca, "PS5 Pro 2tb", descrizione="In garanzia") is None


@pytest.mark.parametrize("titolo, descrizione, passa", [
    ("Nintendo Switch OLED", "Come nuova", True),
    ("Cerco Nintendo Switch", "", False),
    ("Nintendo Switch guasta", "", False),
    ("Nintendo Switch", "Pagamento con bonifico", False),
])
def test_filtri_delle_ricerche_create_dalla_pagina(titolo, descrizione, passa):
    ricerca = replace(PS5, parametri=replace(PS5.parametri, prezzo_min=0, prezzo_min_vinted=None),
                      regole=REGOLE_GENERICHE)
    assert (motivo(ricerca, titolo, descrizione=descrizione) is None) is passa


def test_le_righe_sconosciute_senza_testi_si_ignorano():
    assert len(crea_ricerche([{"ricerca": "x", "prezzo_min": 0, "prezzo_max": 1, "testi": None}])) == len(RICERCHE)


class AnnuncioSpiato(Annuncio):
    """Ricorda quali campi di testo sono stati letti."""
    def __getattribute__(self, nome):
        if nome in ("titolo", "modello", "descrizione"):
            campi_letti.add(nome)
        return super().__getattribute__(nome)


campi_letti = set()


@pytest.mark.parametrize("regola", [regola for ricerca in RICERCHE for regola in ricerca.regole] + [*REGOLE_GENERICHE],
                         ids=lambda regola: regola.nome)
def test_la_pagina_dice_quali_campi_legge_la_regola(regola):
    campi_letti.clear()
    for fonte in regola.fonti:
        annuncio = AnnuncioSpiato(1, fonte, "x", 10_000, "", modello="x", descrizione="x")
        for filtro in (*regola.titolo, *regola.descrizione):
            filtro(annuncio)
    nomi = {"titolo": "Titolo", "modello": "Modello (Vinted)", "descrizione": "Descrizione"}
    assert {nomi[campo] for campo in campi_letti} == set(regola.dove)


def test_regola_solo_su_vinted():
    assert motivo(PS5, "Foto PS5 Pro", fonte="Vinted")
    assert motivo(PS5, "Foto PS5 Pro", fonte="Subito") is None


def test_elenco_delle_regole_per_la_pagina():
    for ricerca in RICERCHE:
        assert len({regola.id for regola in ricerca.regole}) == len(ricerca.regole)
    assert json.loads(FILE_REGOLE.read_text(encoding="utf-8")) == elenco_regole(), \
        "elenco non aggiornato: esegui python -m monitor --regole"


@pytest.mark.parametrize("fonte, soglie", [
    ("Vinted", {"recensioni_vinted": 6}), ("Vinted", {"stelle_vinted": 4.6}),
    ("Subito", {"recensioni_subito": 6}), ("Subito", {"stelle_subito": 4.6}),
    ("eBay", {"recensioni_ebay": 6}), ("eBay", {"positivi_ebay": 92}),
])
def test_ogni_portale_ha_le_sue_soglie_sul_venditore(fonte, soglie):
    ricerca = replace(PS5, parametri=Parametri(prezzo_min=0, prezzo_max=None, **soglie), regole=())
    esiti = {altra: motivo(ricerca, "PS5 Pro", fonte=altra, recensioni=5, stelle=4.5) for altra in FONTI}
    assert [altra for altra, esito in esiti.items() if esito] == [fonte]
    assert motivo(ricerca, "PS5 Pro", prezzo=9000, fonte=fonte, recensioni=6, stelle=4.6) is None
