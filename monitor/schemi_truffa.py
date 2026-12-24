r"""Espressioni regolari che riconoscono truffe e annunci fasulli, in più lingue.

Vinted mostra annunci da tutta Europa, quindi ogni concetto compare in italiano, inglese, francese,
tedesco, spagnolo e portoghese. Le forme italiane valgono anche per le descrizioni straniere,
perché i filtri controllano pure la loro traduzione.

In parole semplici: \b è il confine di una parola, \s uno spazio, "?" vuol dire "facoltativo".
Quindi r"\bcerco\b" trova "cerco" ma non "ricerco".
"""

# Segnali quasi sempre di truffa, su qualunque sito.
ANTI_TRUFFA_BASE = [
    # vende solo la foto
    r"\bs[oó]l[oa]\s+(la\s+|le\s+|una\s+|un'|delle\s+)?fot[oa]\b", r"\b(foto|immagine|stampa)\s+stampat[ao]",
    r"\bprinted\s+(photo|picture|image)", r"\b(photo|image)\s+imprim[ée]e",
    r"\bgedruckte[sn]?\s+(foto|bild)", r"\b(foto|imagen)\s+impres[ao]", r"\b(foto|imagem)\s+impress[ao]",
    r"\b(only|just)\s+(a\s+|the\s+)?(photo|picture|image)s?\b",
    r"\b(photo|picture)\s+only\b", r"\bnur\s+(das\s+|ein\s+|die\s+)?(foto|bild)(s|er)?\b",
    r"\b(seulement|uniquement)\s+(la\s+|les\s+|une\s+|des\s+)?photos?\b",
    r"\bvends?\s+(que|seulement|uniquement)\s+(la\s+|les\s+|une\s+|des\s+)?photos?\b",
    r"\bs[oó]lo\s+(la\s+|una\s+)?imagen\b", r"\bapenas\s+(a\s+|uma\s+)?fotos?\b",
    r"\bnon\s+(verr[àa]|viene|sar[àa])\s+spedit[ao]",
    # dichiara che non vende la console ("NON È LA PS5 PRO"), ma non "non è la PS5 slim/normale"
    r"\bnon\s+[èe]\s+(la\s+|una\s+)?(ps\s*5|playstation(\s*5)?|console)(?!\s*(slim|normale|base|standard|fat|liscia|digital))",
    r"\b(is\s+)?not\s+(a|the)\s+(ps\s*5|playstation(\s*5)?|console)(?!\s*(slim|standard|base|fat|digital))",
    r"\bce\s+n'?\s*est\s+pas\s+(la|une)\s+(ps\s*5|playstation|console)",
    r"\b(nicht|keine)\s+(die\s+)?(ps\s*5|playstation|konsole)\b",
    r"\bno\s+es\s+(la|una)\s+(ps\s*5|playstation|consola)",
    # bonifico
    r"\bbonific", r"\bvirement", r"[üu]berweisung", r"\btransferencia", r"\b(bank|wire)\s*transfer", r"\biban\b",
    # chi cerca invece di vendere
    r"\bcerc(o|hiamo)\b", r"\bcompro\b", r"\b(re)?cherche\b", r"\bach[eè]te\b", r"\bbusco\b", r"\bsuche\b",
    r"\blooking\s+for\b", r"\bwtb\b", r"\bprocuro\b",
    # truffa
    r"\btruff[ae]\b", r"\bscams?\b", r"\barnaques?\b", r"\bbetrug\b", r"\bestafas?\b", r"\bfraudes?\b",
    # whatsapp
    r"whats\s*app", r"\bwa\.me\b",
    # scrivere / contattare prima (o in privato)
    r"\b(scriv|contatt)\w*\s+(\w+\s+){0,3}(prima|in\s+privato)\b", r"\bprima\s+di\s+(acquist|compr)",
    r"\b(contact|write|message|text|dm)\s+me\s+(first|before|privately)\b",
    r"\b(écri|ecri|contact)\w*[\s-]+moi\s+(avant|en\s+priv)",
    r"\b(schreib|kontaktier)\w*\s+mir\s+(vorher|zuerst|privat)",
    r"\b(escr[ií]b|contact|habl)\w*me\s+(antes|por\s+privado)",
]

# In più, dove si paga e si parla dentro il sito (Vinted ed eBay): inviti a pagare o scriversi altrove.
ANTI_TRUFFA_COMPLETO = ANTI_TRUFFA_BASE + [
    r"\bpay\s*pal\b", r"\beneba\b", r"\brevolut\b", r"\bpostepay\b", r"\bsatispay\b",
    r"\bamici\s+e\s+parenti\b", r"\bfriends\s*(and|&)\s*family\b", r"\btelegram\b",
    r"\bno\s+payment\s+(through|via|on)\b",
    r"\b(non|no)\s+(uso|utilizzo|accetto|passo\s+(da|per))\s+(il\s+)?(sistema|pagamento)",
    r"\bfuori\s+(da\s+)?(vinted|ebay|piattaforma)", r"\bsenza\s+(passare\s+(da|per)\s+)?(vinted|ebay)",
    r"\b(not|no)\s+(through|via)\s+(vinted|ebay|the\s+(system|platform))", r"\bhors\s+(de\s+)?vinted",
    r"\bohne\s+vinted", r"\bfuera\s+de\s+vinted",
    r"\b(vendita|ordine|acquisto)\s+((verr|sar)[àa]\s+)?annullat",
    # deposito / acconto pagato a parte
    r"\bdeposit[oi]?\b", r"\bacconto\b", r"\bcaparra\b", r"\banticipo\s+di\b", r"\bpagamento\s+anticipat",
    r"\bdown\s*payment\b", r"\bacompte\b", r"\banzahlung\b", r"\bdep[óo]sito\b", r"\bse[ñn]al\b",
]

# Concorsi e giveaway: "PS5 Pro in palio, segui il profilo e metti mi piace".
CONCORSI = [
    r"\bconcors[oi]\b", r"\bin\s+palio\b", r"\bestrazion[ei]\b", r"\bsorteggi[oa]\b", r"\blotteri[ae]\b",
    r"\bvinc(i|ere|ita)\b", r"\bsegui(te)?\s+(il\s+|la\s+)?(mio\s+)?(profilo|pagina|account)",
    r"\bmett(i|ete)\s+(un\s+)?mi\s*piace", r"\blascia(te)?\s+(un\s+)?(mi\s*piace|like|cuore)",
    r"\bgive\s*aways?\b", r"\bcontests?\b", r"\braffles?\b", r"\bsweepstakes?\b", r"\b(to\s+)?win\b",
    r"\bfollow\s+(me|my|the|our)\b", r"\blike\s+(this|the)\s+(post|ad|item|listing)\b",
    r"\bconcours\b", r"\b[àa]\s+gagner\b", r"\btirage\s+au\s+sort\b", r"\babonne[zr]?[\s-]+(vous|toi)\b",
    r"\bgewinnspiel", r"\bverlosung", r"\bzu\s+gewinnen\b", r"\bfolg(t|e)\s+(mir|uns)\b",
    r"\bsorteo\b", r"\bconcurso\b", r"\bsorteio\b", r"\bpassatempo\b", r"\bs[ií]gue(me|nos)\b",
]

# Altri trucchi visti negli annunci di PS5 su Vinted.
ANTI_TRUFFA_PS5_VINTED = [
    # "vendo una fotografia/photographie di PS5"
    r"\b(vend|verkauf|sell)\w*\s+(\w+\s+){0,2}(fotografi[ae]|photographies?|photographs?)\b",
    # "è una foto", "c'est une photo", "it's a picture" (ma non "è una foto reale/della console")
    r"(\b[èe]|\bc'?est|\bit'?s|\bthis\s+is)\s+(solo\s+|seulement\s+|only\s+|just\s+)?(una?\s+|une\s+|a\s+)?"
    r"(foto|photo|immagine|image|picture|fotografia|photographie)s?\b"
    r"(?!\s*(real|reale|reali|r[ée]elle|vera|vere|originale|del\s+prodotto|della\s+console|of\s+the|du\s+produit|de\s+la\s+console))",
    # da stampare
    r"\bda\s+stampare\b", r"\bstampabil[ei]\b", r"\b[àa]\s+imprimer\b", r"\bto\s+print\b", r"\bprintable\b",
    r"\bzum\s+(aus)?drucken\b", r"\bpara\s+imprimir\b",
    # "l'unica cosa venduta è la foto", "seul la chose vendu est la photo", "et non la console"
    r"\bunica\s+cosa\s+vendut[ao]\b", r"\bseul(e)?\s+(la\s+)?chose\s+vendu", r"\bonly\s+thing\s+(being\s+)?sold\b",
    r"\b(e|et|and)\s+non?t?\s+(pas\s+)?(la|the)\s+console\b",
    # pagamento in banca
    r"\btrasferimento\s+bancario\b", r"\b(per|par|via|by|[üu]ber|tramite)\s+(bank|banca|banque|banco)\b",
    # concorsi
    r"\bgagn[ée]\b", r"\bfait\s+gagner\b",
    r"\blik(er|ez|e)\s+(mes|my|les|tous)\s+(\w+\s+)?(posts?|publications?|annonces?|articles?)\b",
    r"\bpartecip(a|ate|are)\b",
]

# Nella descrizione: "vendo la foto", con al massimo una parola in mezzo. "Vendo la console, foto
# reali" non corrisponde, perché la virgola spezza la frase.
VENDE_LA_FOTO = [
    r"\b(vend|verkauf|sell)\w*\s+(\w+\s+)?(photos?|fotos?|pictures?|images?|imagens?|imagen(es)?|bild(er)?|immagin[ei])\b",
]

# Nel titolo: inizia con "foto", oppure parla di fogli, poster e stampe.
TITOLO_VENDE_LA_FOTO = [
    r"^\W*(foto|photo|image|picture|bild|imagen|imagem|fotografia|photographie)s?\b",
    r"\b(foglio|carta|poster|stampa|papier|paper|print|printed|affiche)\b",
]

# Lingue plausibili per un annuncio europeo (codici di Google Translate). Una descrizione in somalo
# o in afar serve a nascondere la frase "vendo solo la foto".
LINGUE_OK = {"it", "en", "fr", "de", "es", "pt", "nl", "pl", "cs", "sk", "lt", "lv", "et", "fi", "sv",
             "da", "no", "hu", "ro", "el", "hr", "sl", "bg", "ga", "lb", "mt", "ca", "gl", "eu", "uk", "ru"}
