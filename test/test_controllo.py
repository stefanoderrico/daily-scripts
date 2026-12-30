"""Il giro completo, con un sito e un Telegram finti."""

import json
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from monitor import controllo, filtri, notifiche, parametri, ricerche, salute, stato
from monitor.annuncio import Annuncio
from monitor.controllo import Controllo
from monitor.fonti import Fonte
from monitor.ricerche import MACBOOK, crea_ricerche
from monitor.stato import Stato


@pytest.fixture(autouse=True)
def senza_traduzione(monkeypatch):
    monkeypatch.setattr(filtri, "traduci", lambda testo: ("", ""))


class SitoFinto(Fonte):
    def __init__(self, nome="Vinted"):
        self.nome = nome
        self.testi_cercati = []
        self.annunci = []
        self.descrizione_leggibile = True

    def cerca(self, ricerca, testo):
        self.testi_cercati.append(testo)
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
    mandati.silenziosi = []

    def segnala(annuncio, ricerca, argomenti, prezzo_precedente=None, silenzioso=False):
        if mandati.funziona:
            mandati.silenziosi.append(silenzioso)
            mandati.append((annuncio.id, prezzo_precedente))
        return mandati.funziona

    monkeypatch.setattr(notifiche, "segnala", segnala)
    return mandati


@pytest.fixture
def giro(sito, avvisi, tmp_path, monkeypatch):
    """Esegue un controllo completo, rileggendo la memoria da disco come su GitHub."""
    monkeypatch.setattr(ricerche, "RICERCHE", (MACBOOK,))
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


def test_errore_se_vinted_non_risponde(giro, sito, tmp_path, monkeypatch):
    def cerca(*_):
        raise ConnectionError("403")
    monkeypatch.setattr(sito, "cerca", cerca)
    with pytest.raises(RuntimeError, match="Vinted non risponde"):
        giro()
    salvato = json.loads((tmp_path / "salute.json").read_text())
    assert salvato["siti"]["Vinted"]["errore"] == "403"
    assert datetime.now(timezone.utc) - datetime.fromisoformat(salvato["ultimo_controllo"]) < timedelta(minutes=1)


@pytest.fixture
def pagina(monkeypatch):
    """La riga dei MacBook su Supabase. Mettere pagina["guasto"] = True per simulare un errore, e
    in pagina["altre"] le righe delle ricerche create dalla pagina."""
    riga = {"ricerca": MACBOOK.nome, "posizione": 1, "proprietario": "x", "guasto": False, "altre": [],
            "attiva": True, "prezzo_min": 250, "prezzo_max": 1750, "prezzo_min_vinted": None,
            "recensioni_vinted": 0, "stelle_vinted": 0, "esclusioni": [], "regole_spente": [],
            "requisiti": [], "regole_eliminate": [], "fonti": ["Vinted", "Subito", "eBay"], "testi": None}

    def scarica():
        if riga["guasto"]:
            raise ConnectionError("503")
        return [dict(riga), *riga["altre"]]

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
    {"dove": "titolo", "blocchi": [[[""]]]},      # scarterebbero tutto
    {"dove": "titolo", "blocchi": [[["x"]], []]},
    {"dove": "titolo", "blocchi": []},
    {"dove": "prezzo", "blocchi": [[["x"]]]},
])
def test_esclusione_non_valida(giro, avvisi, pagina, esclusione):
    pagina["esclusioni"] = [esclusione]
    giro(macbook(2))
    assert avvisi == [(2, None)]


def test_condizioni_con_e_senza_nome(giro, avvisi, pagina):
    pagina["esclusioni"] = [{"dove": "titolo", "blocchi": [[["rotto"]]], "nome": "Rotti"},
                            {"dove": "titolo", "blocchi": [[["guasto"]]]}]
    pagina["requisiti"] = [{"dove": "titolo", "blocchi": [[["macbook"]]], "nome": "Solo Mac"}]
    giro(macbook(2), replace(macbook(3), titolo="MacBook Pro 16 rotto"),
         replace(macbook(4), titolo="MacBook Pro 16 guasto"))
    assert avvisi == [(2, None)]


def test_ricerca_spenta_e_riaccesa(giro, avvisi, pagina):
    pagina["attiva"] = False
    giro(macbook(2))
    pagina["attiva"] = True
    giro(macbook(2), macbook(3))   # riparte come nuova: gli annunci già online non si segnalano
    assert avvisi == []
    giro(macbook(4))
    assert avvisi == [(4, None)]


def test_portale_spento_e_riacceso(giro, avvisi, sito, pagina):
    pagina["fonti"] = ["Subito"]
    sito.testi_cercati.clear()
    giro(macbook(2))
    assert sito.testi_cercati == []
    pagina["fonti"] = ["Subito", "Vinted"]
    giro(macbook(2))
    assert avvisi == []
    giro(macbook(3))
    assert avvisi == [(3, None)]


@pytest.mark.parametrize("spento", [{"attiva": False}, {"fonti": ["Subito", "eBay"]}])
def test_pausa_e_ripresa(giro, avvisi, sito, pagina, spento):
    generali = {"ricerca": parametri.GENERALI, "attiva": True, "prezzo_min": 0, "prezzo_max": None,
                "fonti": ["Vinted", "Subito", "eBay"]}
    pagina["altre"] = [{**generali, **spento}]
    giro(macbook(2))
    sito.testi_cercati.clear()
    pagina["guasto"] = True   # la pausa resta anche se Supabase non risponde
    giro(macbook(2))
    assert sito.testi_cercati == [] and avvisi == []
    pagina["guasto"] = False
    pagina["altre"] = [generali]
    giro(macbook(1), macbook(2))   # la memoria è rimasta: si segnala solo quello uscito durante la pausa
    assert avvisi == [(2, None)]


def nuova_ricerca(**campi):
    """La riga di una ricerca creata dalla pagina web."""
    return {"ricerca": "Mac qualsiasi", "attiva": True, "prezzo_min": 0, "prezzo_max": 5000,
            "fonti": ["Vinted", "Subito", "eBay"], "testi": ["macbook"], "categoria_subito": "informatica",
            "categoria_vinted": None, **campi}


def test_ricerca_creata_dalla_pagina(giro, avvisi, pagina):
    pagina["altre"] = [nuova_ricerca()]
    giro(macbook(2, 3000), macbook(1), macbook(9, 9000))   # il primo giro segnala quelli già online
    assert avvisi == [(1, None), (2, None)]
    assert avvisi.silenziosi == [False, True]                  # suona solo il primo
    giro(macbook(2, 3000), macbook(3, 3000), macbook(4))
    assert avvisi[2:] == [(4, None), (3, None), (4, None)]   # il 3 costa troppo per la ricerca dei MacBook
    giro(macbook(3, 2900))
    assert avvisi[5:] == [(3, 3000)]
    assert not any(avvisi.silenziosi[2:])


def test_su_subito_il_venditore_si_legge_solo_se_serve(tmp_path, avvisi, pagina, monkeypatch):
    monkeypatch.setattr(controllo, "pausa", lambda *_: None)
    subito, letti = SitoFinto("Subito"), []
    monkeypatch.setattr(subito, "leggi_dettagli", letti.append)
    subito.annunci = [replace(macbook("s1"), fonte="Subito", descrizione="M3 Pro")]
    pagina["altre"] = [nuova_ricerca()]
    Controllo([subito], Stato(tmp_path)).esegui()
    assert (len(avvisi), len(letti)) == (1, 0)
    pagina["altre"] = [nuova_ricerca(ricerca="Altra", recensioni_subito=1)]
    Controllo([subito], Stato(tmp_path)).esegui()
    assert (len(avvisi), len(letti)) == (1, 1)


@pytest.mark.parametrize("fonti, testi, attesi", [
    (["Vinted"], ["a"], 6), (["Vinted", "Subito"], ["a"], 3), (["Vinted", "Subito", "eBay"], ["a", "b", "c"], 2)])
def test_massimo_di_annunci_gia_online(giro, avvisi, pagina, monkeypatch, fonti, testi, attesi):
    monkeypatch.setattr(controllo, "MAX_GIA_ONLINE", 6)
    pagina["altre"] = [nuova_ricerca(prezzo_min=2000, fonti=fonti, testi=testi)]
    annunci = [macbook(n, 3000 - n) for n in range(2, 12)]
    giro(*annunci)
    giro(*annunci)
    assert sorted(avvisi) == [(n, None) for n in range(12 - attesi, 12)]   # i più economici, una volta sola


def test_annunci_gia_online_da_riprovare(giro, avvisi, sito, pagina):
    pagina["altre"] = [nuova_ricerca(prezzo_min=2000)]
    avvisi.funziona = False
    with pytest.raises(RuntimeError, match="1 avvisi non inviati"):
        giro(macbook(2, 3000))
    avvisi.funziona = True
    sito.descrizione_leggibile = False
    giro(macbook(2, 3000))
    assert avvisi == []
    sito.descrizione_leggibile = True
    giro(macbook(2, 3000))
    assert avvisi == [(2, None)]


def test_primo_avvio_rimandato_se_il_giro_e_lungo(giro, avvisi, pagina, monkeypatch):
    pagina["altre"] = [nuova_ricerca(prezzo_min=2000)]
    with monkeypatch.context() as lento:
        lento.setattr(controllo, "TEMPO_PRIMI_AVVII", -1)
        giro(macbook(2, 3000))
    assert avvisi == []
    giro(macbook(2, 3000))
    assert avvisi == [(2, None)]


def test_ricerca_senza_risultati_al_primo_giro(giro, avvisi, pagina):
    pagina["altre"] = [nuova_ricerca()]
    giro()
    giro(macbook(2, 3000))
    assert avvisi == [(2, None)]


@pytest.mark.parametrize("cambio", [
    lambda altre: altre[0].update(testi=["macbook pro"]),
    lambda altre: altre[0].update(categoria_subito="usato"),
])
def test_cambiare_che_cosa_si_cerca_e_come_un_primo_avvio(giro, avvisi, pagina, monkeypatch, cambio):
    monkeypatch.setattr(controllo, "MAX_GIA_ONLINE", 3)
    pagina["altre"] = [nuova_ricerca()]
    giro(macbook(2, 3000))
    cambio(pagina["altre"])
    giro(macbook(2, 3000), macbook(3, 3000), macbook(4, 3500))
    assert avvisi == [(2, None), (3, None)]   # il 2 era già stato segnalato, il 4 supera il massimo


def test_ricerca_eliminata_e_ricreata(giro, avvisi, pagina):
    for altre in ([nuova_ricerca()], [], [nuova_ricerca()]):
        pagina["altre"] = altre
        giro(macbook(2, 3000))
    assert avvisi == [(2, None), (2, None)]   # ricreata, riparte da zero


def test_su_ebay_un_solo_testo_nuovo_per_giro(tmp_path, avvisi, pagina, monkeypatch):
    monkeypatch.setattr(ricerche, "RICERCHE", (MACBOOK,))
    monkeypatch.setattr(controllo, "pausa", lambda *_: None)
    pagina["altre"] = [nuova_ricerca(testi=["a", "b"]), nuova_ricerca(ricerca="Altro", testi=["c"])]
    ebay = SitoFinto("eBay")
    for _ in range(50):
        ebay.testi_cercati.clear()
        Controllo([ebay], Stato(tmp_path)).esegui()
        assert ebay.testi_cercati[0] == "macbook pro 16" and len(ebay.testi_cercati) == 2
    memoria = Stato(tmp_path)
    assert all(memoria.avviata(ricerca.segnaposto("eBay", testo))
               for ricerca in crea_ricerche(pagina["altre"]) for testo in ricerca.testi)


def test_vinted_puo_essere_spento_ovunque(giro, pagina):
    pagina["fonti"] = []
    giro(macbook(2))   # nessun errore


def test_la_memoria_non_dimentica_gli_annunci_online(tmp_path, monkeypatch):
    monkeypatch.setattr(stato, "MAX_ANNUNCI", 3)
    (tmp_path / "vinted_seen.json").write_text(json.dumps(["#init:x", 1, "s2", 3]))
    (tmp_path / "vinted_prezzi.json").write_text(json.dumps({"1": 10.0, "s2": 20.0}))
    memoria = Stato(tmp_path)
    for id_annuncio in (1, 4):   # il più vecchio è ancora online, e ne arriva uno nuovo
        memoria.registra(id_annuncio, 5)
    memoria.salva(datetime.now(timezone.utc))
    assert json.loads((tmp_path / "vinted_seen.json").read_text()) == ["#init:x", 3, 1, 4]
    assert json.loads((tmp_path / "vinted_prezzi.json").read_text()) == {"1": 5, "4": 5}


class TelegramFinto:
    """Ricorda i messaggi ricevuti e, come quello vero, numera le sezioni che crea."""
    def __init__(self):
        self.messaggi = []
        self.sezioni = {}      # numero -> nome
        self.ultima = 0
        self.rifiuta = None    # metodo a cui rispondere con un errore

    def post(self, url, json, timeout):
        metodo = url.rsplit("/", 1)[1]
        sezione = json.get("message_thread_id")
        if metodo == self.rifiuta:
            return self._rispondi(400, description="not enough rights")
        if sezione and sezione not in self.sezioni:
            return self._rispondi(400, description="Bad Request: message thread not found")
        if metodo == "createForumTopic":
            self.ultima += 1
            self.sezioni[self.ultima] = json["name"]
            return self._rispondi(200, result={"message_thread_id": self.ultima})
        self.messaggi.append((json["chat_id"], sezione, json["text"]))
        self.ultimo_silenzioso = json.get("disable_notification", False)
        return self._rispondi(200, result={})

    @staticmethod
    def _rispondi(stato_http, **contenuto):
        return SimpleNamespace(status_code=stato_http, ok=stato_http == 200, text=json.dumps(contenuto),
                               json=lambda: contenuto)


@pytest.fixture
def telegram(monkeypatch):
    finto = TelegramFinto()
    monkeypatch.setattr(notifiche.requests, "post", finto.post)
    monkeypatch.setattr(notifiche.sys, "platform", "linux")
    for variabile in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "TELEGRAM_CHAT_ID_MAC", "TELEGRAM_CHAT_ID_SUBITO",
                      "TELEGRAM_CHAT_ID_ARGOMENTI"):
        monkeypatch.setenv(variabile, variabile)
    return finto


def test_telegram(telegram):
    assert notifiche.segnala(macbook(1), MACBOOK, {})
    assert notifiche.segnala(replace(macbook(1), fonte="Subito", luogo="Roma"), MACBOOK, {}, prezzo_precedente=1200)
    assert [messaggio[:2] for messaggio in telegram.messaggi] == [
        ("TELEGRAM_CHAT_ID_MAC", None), ("TELEGRAM_CHAT_ID_SUBITO", None)]
    assert telegram.messaggi[1][2].startswith(
        "📉 MacBook Pro 16: da 1200 a 1000 € (Subito, Roma)\nMacBook Pro 16\n")
    assert not telegram.ultimo_silenzioso
    notifiche.segnala(macbook(1), MACBOOK, {}, silenzioso=True)
    assert telegram.ultimo_silenzioso
    telegram.rifiuta = "sendMessage"
    assert not notifiche.segnala(macbook(1), MACBOOK, {})


def test_sezioni_di_telegram(telegram):
    [_, _, _, ricerca] = crea_ricerche([nuova_ricerca()])
    argomenti = {}

    def giro(annuncio):
        notifiche.apri_argomenti([MACBOOK, ricerca], argomenti)
        assert notifiche.segnala(annuncio, ricerca, argomenti)
        return telegram.messaggi[-1][:2]

    assert giro(macbook(1)) == ("TELEGRAM_CHAT_ID_ARGOMENTI", 1)
    assert giro(replace(macbook(1), fonte="Subito")) == ("TELEGRAM_CHAT_ID_ARGOMENTI", 1)
    assert telegram.sezioni == {1: "Mac qualsiasi"}

    telegram.sezioni.clear()         # eliminata a mano: l'avviso non si perde e la sezione si ricrea
    assert giro(macbook(1)) == ("TELEGRAM_CHAT_ID_ARGOMENTI", None)
    assert giro(macbook(1)) == ("TELEGRAM_CHAT_ID_ARGOMENTI", 2)


def test_sezione_non_creabile_o_gruppo_mancante(telegram, monkeypatch):
    [_, _, _, ricerca] = crea_ricerche([nuova_ricerca()])
    telegram.rifiuta = "createForumTopic"
    argomenti = {}
    notifiche.apri_argomenti([ricerca], argomenti)
    assert notifiche.segnala(macbook(1), ricerca, argomenti)
    monkeypatch.delenv("TELEGRAM_CHAT_ID_ARGOMENTI")
    assert notifiche.segnala(macbook(1), ricerca, {ricerca.nome: 10})
    assert [messaggio[:2] for messaggio in telegram.messaggi] == [
        ("TELEGRAM_CHAT_ID_ARGOMENTI", None), ("TELEGRAM_CHAT_ID", None)]


def test_avvisa_se_un_sito_resta_fermo(telegram):
    siti = {}
    inizio = datetime(2026, 1, 1, tzinfo=timezone.utc)

    def dopo(minuti, errore):
        """Gli avvisi mandati da un giro in cui Vinted funziona e Subito dà questo errore."""
        telegram.messaggi.clear()
        salute.aggiorna(siti, {"Vinted": None, "Subito": errore}, inizio + timedelta(minutes=minuti))
        return [messaggio[2].splitlines()[0] for messaggio in telegram.messaggi]

    assert dopo(0, "403") == dopo(20, None) == dopo(22, "403") == dopo(50, "403") == []   # si riparte da 22
    telegram.rifiuta = "sendMessage"
    assert dopo(52, "403") == []
    telegram.rifiuta = None
    assert dopo(54, "500") == ["⚠️ Subito non risponde da 32 minuti"]
    assert dopo(56, "500") == []
    assert siti == {"Vinted": None, "Subito": {"dal": "2026-01-01T00:22:00+00:00", "avvisato": True, "errore": "500"}}
    assert dopo(58, None) == ["✅ Subito ha ripreso a rispondere"]
    assert dopo(60, None) == []

    salute.aggiorna(siti, {"Vinted": None}, inizio)   # Subito è stato spento in tutte le ricerche
    assert siti == {"Vinted": None}
