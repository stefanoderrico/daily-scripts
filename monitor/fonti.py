"""I siti da cui arrivano gli annunci.

Ogni sito è una sottoclasse di Fonte (pattern Strategy): il resto del programma usa solo
cerca() e leggi_dettagli(), senza sapere da dove arrivano i dati. Per aggiungere un sito basta
scrivere una nuova sottoclasse e metterla in fonti_attive().
"""

import base64
import html
import json
import logging
import os
import re
import time
from abc import ABC, abstractmethod
from urllib.parse import quote

from curl_cffi import requests

from .annuncio import Annuncio, leggi_prezzo, normalizza, stelle_da_percentuale
from .ricerche import Ricerca

log = logging.getLogger(__name__)

TIMEOUT = 30


class Fonte(ABC):
    nome: str

    def __init__(self) -> None:
        self.sessione = self._nuova_sessione()

    @staticmethod
    def _nuova_sessione() -> requests.Session:
        # "impersonate" riproduce l'impronta TLS di Chrome: senza, i siti rifiutano le richieste.
        return requests.Session(impersonate="chrome", headers={"Accept-Language": "it-IT,it;q=0.9"})

    @abstractmethod
    def cerca(self, ricerca: Ricerca, testo: str) -> list[Annuncio]:
        """Gli annunci più recenti per un testo di ricerca. Solleva un'eccezione se fallisce."""

    def leggi_dettagli(self, annuncio: Annuncio) -> None:
        """Completa l'annuncio con i dati che non ci sono nella pagina dei risultati."""


class Vinted(Fonte):
    nome = "Vinted"
    SITO = "https://www.vinted.it"
    RICHIESTA_RIFIUTATA = (401, 403, 429)

    # Nella pagina dei risultati ogni annuncio è un link che contiene un attributo title:
    # <a href="/items/123-slug?referrer=catalog" ...> ... title="Titolo, brand: Apple,
    #   modello: MacBook Pro 2023, condizioni: Ottime, 900.00 €, 945.70 €"
    # Vinted alterna più versioni della pagina: prima di href possono esserci altri attributi.
    ANNUNCIO = re.compile(r'<a [^>]*?href="(/items/(\d+)-[^"?]*)[^"]*"(?:(?!</a>).){0,3000}?title="([^"]*)"', re.S)
    PREZZO = re.compile(r"(\d+(?:[.,]\d+)?)\s*€")
    PREZZI_FINALI = re.compile(r"(?:, \d+(?:[.,]\d+)?\s*€)+\s*$")
    CAMPO = r", (?:brand|modello|condizioni|taglia):"
    MODELLO = re.compile(rf", modello: (.*?)(?={CAMPO}|$)", re.I)

    NESSUN_RISULTATO = 'data-testid="search-empty-state"'

    VENDITORE = re.compile(r'\\?"feedback_count\\?":(\d+),\\?"feedback_reputation\\?":([\d.]+)')
    DESCRIZIONE = re.compile(r'"description":("(?:[^"\\]|\\.)*")')
    DESCRIZIONE_META = re.compile(r'<meta[^>]+property="og:description"[^>]+content="([^"]*)"')

    def cerca(self, ricerca: Ricerca, testo: str) -> list[Annuncio]:
        parametri = {"search_text": testo, "order": "newest_first",
                     "price_from": ricerca.minimo_su(self.nome), "price_to": ricerca.massimo}
        if ricerca.categoria_vinted:
            parametri["catalog[]"] = ricerca.categoria_vinted

        for _ in range(2):
            risposta = self.sessione.get(f"{self.SITO}/catalog", params=parametri, timeout=TIMEOUT)
            if risposta.status_code not in self.RICHIESTA_RIFIUTATA:
                break
            log.info("Vinted ha rifiutato la richiesta (%s): apro una nuova sessione", risposta.status_code)
            time.sleep(10)
            self.sessione = self._nuova_sessione()
        risposta.raise_for_status()

        annunci = self._estrai_annunci(risposta.text)
        if not annunci and self.NESSUN_RISULTATO not in risposta.text:
            raise RuntimeError("nessun annuncio ricevuto (blocco o pagina cambiata)")
        return annunci

    @classmethod
    def _estrai_annunci(cls, pagina: str) -> list[Annuncio]:
        annunci = {}
        for percorso, id_annuncio, attributo in cls.ANNUNCIO.findall(pagina):
            attributo = html.unescape(attributo)
            campi = cls.PREZZI_FINALI.sub("", attributo)
            modello = cls.MODELLO.search(campi)
            # gli ultimi due importi sono il prezzo dell'articolo e quello con la protezione acquisti
            prezzi = cls.PREZZO.findall(attributo)[-2:] or ["0"]
            annunci.setdefault(id_annuncio, Annuncio(
                id=int(id_annuncio),
                fonte=cls.nome,
                titolo=normalizza(re.split(cls.CAMPO, campi, flags=re.I)[0]).strip(),
                modello=normalizza(modello.group(1)) if modello else "",
                prezzo=leggi_prezzo(prezzi[0]),
                url=cls.SITO + percorso,
            ))
        return list(annunci.values())

    def leggi_dettagli(self, annuncio: Annuncio) -> None:
        risposta = self.sessione.get(annuncio.url, timeout=TIMEOUT)
        risposta.raise_for_status()
        pagina = risposta.text
        if venditore := self.VENDITORE.search(pagina):
            annuncio.recensioni = int(venditore.group(1))
            annuncio.stelle = round(float(venditore.group(2)) * 5, 2)   # Vinted usa una media da 0 a 1
        annuncio.descrizione = normalizza(self._estrai_descrizione(pagina))

    @classmethod
    def _estrai_descrizione(cls, pagina: str) -> str:
        if trovata := cls.DESCRIZIONE.search(pagina):
            return json.loads(trovata.group(1), strict=False)
        trovata = cls.DESCRIZIONE_META.search(pagina)
        return html.unescape(trovata.group(1)) if trovata else ""


class Subito(Fonte):
    """Subito mette già le descrizioni nei risultati: leggi_dettagli() serve solo per le recensioni."""
    nome = "Subito"
    SITO = "https://www.subito.it/annunci-italia/vendita"
    VENDITORI = "https://hades.subito.it/v1/trust/profiles/profile/sdrn:subito:user:"
    DATI = re.compile(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.S)

    def cerca(self, ricerca: Ricerca, testo: str) -> list[Annuncio]:
        parametri = {"q": testo, "ps": ricerca.minimo_su(self.nome), "pe": ricerca.massimo,
                     "order": "datedesc"}
        risposta = self.sessione.get(f"{self.SITO}/{ricerca.categoria_subito}/", params=parametri,
                                     timeout=TIMEOUT)
        risposta.raise_for_status()
        dati = self.DATI.search(risposta.text)
        if not dati:
            raise RuntimeError("pagina di Subito senza dati (blocco o pagina cambiata)")
        voci = json.loads(dati.group(1))["props"]["pageProps"]["initialState"]["items"]["originalList"]
        annunci = (self._crea_annuncio(voce.get("item", voce)) for voce in voci)
        return [annuncio for annuncio in annunci if annuncio]

    @classmethod
    def _crea_annuncio(cls, voce: dict) -> Annuncio | None:
        url = (voce.get("urls") or {}).get("default", "")
        numero = re.search(r"(\d+)\.htm", url) or re.search(r"(\d+)$", voce.get("urn", ""))
        if not numero:
            return None
        prezzi = ((voce.get("features") or {}).get("/price") or {}).get("values") or [{}]
        zona = voce.get("geo") or {}
        return Annuncio(
            id="s" + numero.group(1),
            fonte=cls.nome,
            titolo=normalizza(voce.get("subject")),
            prezzo=leggi_prezzo(prezzi[0].get("key")),
            url=url,
            luogo=(zona.get("town") or zona.get("city") or {}).get("value", ""),
            descrizione=normalizza(voce.get("body")),
            id_api=(voce.get("advertiser") or {}).get("userId", ""),
        )

    def leggi_dettagli(self, annuncio: Annuncio) -> None:
        risposta = self.sessione.get(self.VENDITORI + annuncio.id_api, timeout=TIMEOUT)
        risposta.raise_for_status()
        giudizi = risposta.json()["reputation"]["feedback"]
        annuncio.recensioni = giudizi["receivedCount"]
        annuncio.stelle = round(giudizi["overallScore"] * 5, 2)   # come Vinted, una media da 0 a 1


class Ebay(Fonte):
    """eBay tramite l'API ufficiale (Browse API): solo "Compralo Subito", usato o ricondizionato."""
    nome = "eBay"
    API = "https://api.ebay.com"
    CONDIZIONI = "2000|2010|2020|2030|2500|3000"   # vari gradi di ricondizionato + usato
    # Solo oggetti che si trovano nell'UE: niente dogana.
    PAESI = {"IT", "AT", "BE", "BG", "CY", "CZ", "DE", "DK", "EE", "ES", "FI", "FR", "GR", "HR",
             "HU", "IE", "LT", "LU", "LV", "MT", "NL", "PL", "PT", "RO", "SE", "SI", "SK"}

    def __init__(self) -> None:
        super().__init__()
        self._token = ""

    @staticmethod
    def configurata() -> bool:
        return bool(os.getenv("EBAY_CLIENT_ID") and os.getenv("EBAY_CLIENT_SECRET"))

    def cerca(self, ricerca: Ricerca, testo: str) -> list[Annuncio]:
        filtro = (f"price:[{ricerca.minimo_su(self.nome)}..{ricerca.massimo}],priceCurrency:EUR,"
                  f"buyingOptions:{{FIXED_PRICE}},conditionIds:{{{self.CONDIZIONI}}},deliveryCountry:IT")
        dati = self._chiedi("item_summary/search",
                            {"q": testo, "sort": "newlyListed", "limit": 100, "filter": filtro})
        return [self._crea_annuncio(voce) for voce in dati.get("itemSummaries", [])
                if (voce.get("itemLocation") or {}).get("country", "").upper() in self.PAESI]

    @classmethod
    def _crea_annuncio(cls, voce: dict) -> Annuncio:
        numero = voce.get("legacyItemId") or voce["itemId"].split("|")[1]
        luogo = voce["itemLocation"]
        venditore = voce.get("seller") or {}
        return Annuncio(
            id=f"e{numero}",
            fonte=cls.nome,
            titolo=normalizza(voce.get("title")),
            prezzo=leggi_prezzo((voce.get("price") or {}).get("value")),
            url=f"https://www.ebay.it/itm/{numero}",
            luogo=luogo.get("city") or luogo["country"],
            recensioni=int(venditore.get("feedbackScore") or 0),
            stelle=stelle_da_percentuale(float(venditore.get("feedbackPercentage") or 0)),
            id_api=voce["itemId"],
        )

    def leggi_dettagli(self, annuncio: Annuncio) -> None:
        dati = self._chiedi("item/" + quote(annuncio.id_api, safe=""))
        testo = f"{dati.get('shortDescription') or ''} {dati.get('description') or ''}"
        annuncio.descrizione = normalizza(_togli_html(testo))

    def _chiedi(self, percorso: str, parametri: dict | None = None) -> dict:
        self._token = self._token or self._richiedi_token()
        risposta = self.sessione.get(f"{self.API}/buy/browse/v1/{percorso}", params=parametri, timeout=TIMEOUT,
                                     headers={"Authorization": f"Bearer {self._token}",
                                              "X-EBAY-C-MARKETPLACE-ID": "EBAY_IT"})
        if risposta.status_code == 401:
            self._token = ""   # scaduto (dura 2 ore): alla prossima richiesta se ne chiede uno nuovo
        risposta.raise_for_status()
        return risposta.json()

    def _richiedi_token(self) -> str:
        """Autenticazione OAuth 2.0 "client credentials"."""
        credenziali = f"{os.getenv('EBAY_CLIENT_ID')}:{os.getenv('EBAY_CLIENT_SECRET')}"
        risposta = self.sessione.post(
            f"{self.API}/identity/v1/oauth2/token", timeout=TIMEOUT,
            headers={"Authorization": "Basic " + base64.b64encode(credenziali.encode()).decode()},
            data={"grant_type": "client_credentials", "scope": "https://api.ebay.com/oauth/api_scope"})
        risposta.raise_for_status()
        return risposta.json()["access_token"]


def _togli_html(testo: str) -> str:
    testo = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", testo, flags=re.S | re.I)
    testo = html.unescape(re.sub(r"<[^>]+>", " ", testo))
    return re.sub(r"\s+", " ", testo).strip()


def fonti_attive() -> list[Fonte]:
    fonti: list[Fonte] = [Vinted(), Subito()]
    if Ebay.configurata():
        fonti.append(Ebay())
    return fonti
