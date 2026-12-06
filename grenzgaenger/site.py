"""Erzeugt die statische Website (für GitHub Pages) aus docs/.

Alle Links sind relativ – die Seite funktioniert darum unter der eigenen Domain (https://ki-grenzgänger.ch/)
genauso wie lokal oder unter https://<name>.github.io/<repo>/.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import os
import re
import shutil
import subprocess
from datetime import date
from pathlib import Path

import markdown
from jinja2 import Environment, FileSystemLoader, StrictUndefined, pass_context, select_autoescape
from markupsafe import Markup, escape

from .data import (AMPEL, ANALYSE_GLOB, DATENHALTUNG, DOCS_DIR, FUNKTION_INFO, FUNKTIONEN, GRUPPE_RANG,
                   GRUPPEN, LEISTUNG, ORT_GRUPPEN, Verzeichnis, empfehlen, filtern, get_verzeichnis)
from .karten import AMPEL_KARTE, BERATER_LABEL, DATEN_ICON, KATEGORIE_ICON, Inhalte, get_inhalte, verstaendlichkeit
from .ui import icon, kann_auch

HIER = Path(__file__).resolve().parent
MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November",
          "Dezember"]


class BuildFehler(Exception):
    pass


# ---------------------------------------------------------------------------
# Berater: drei Fragen. Jede Kombination wird als eigene Seite erzeugt:
#   /                                      Frage 1
#   /berater/personendaten/                Frage 2
#   /berater/personendaten/europa/         Frage 3
#   /berater/personendaten/europa/chat/    Ergebnis
# ---------------------------------------------------------------------------

FRAGEN = [
    {"key": "sens", "titel": "Mit welchen Daten möchten Sie die KI nutzen?", "hilfe": "Davon hängt am meisten ab.", "breit": False,
     "optionen": [
         ("", "doc", "Allgemeine Infos", "Texte, Ideen, Recherche, keine Kunden- oder Personendaten"),
         ("pd", "users", "Kunden- & Personendaten", "Namen, Adressen, Kundenakten, Mitarbeiterdaten"),
         ("bg", "lock", "Berufs- oder Bankgeheimnis", "Anwältin, Arzt, Therapie, Revision, Bank, Vermögensverwaltung, Behörde"),
     ]},
    {"key": "ort", "titel": "Wo sollen Ihre Daten bleiben?", "hilfe": "Für die meisten Betriebe reicht Europa inkl. Schweiz.", "breit": False,
     "optionen": [
         ("ch", "ch", "Nur in der Schweiz", "Höchste Kontrolle, etwas kleinere Auswahl"),
         ("eu", "eu", "In Europa inkl. Schweiz", "Grösste Auswahl mit europäischem Datenschutz"),
         ("", "globe", "Ist mir egal", "Alle Angebote berücksichtigen"),
     ]},
    {"key": "bed", "titel": "Wofür möchten Sie KI einsetzen?", "hilfe": "Wählen Sie, was am besten passt.", "breit": True,
     "optionen": [
         ("chat", "chat", "Chatten & Texte schreiben", "Ein KI-Assistent für das ganze Team"),
         ("wissen", "doc", "Mit eigenen Dokumenten arbeiten", "Fragen an Ablage, Verträge, Handbücher stellen"),
         ("spezial", "tool", "Übersetzen, Meetings, Dokumente, Bilder", "Spezialisierte Werkzeuge"),
         ("api", "code", "In eigene Software einbauen", "Für Entwickler und IT (API)"),
         ("onprem", "server", "Auf eigenen Servern betreiben", "Maximale Kontrolle im eigenen Haus"),
         ("alle", "spark", "Ich schaue mich erst um", "Alle Arten von Tools zeigen"),
     ]},
]
# Antwort -> lesbarer Teil der Adresse, z.B. /berater/personendaten/europa/chat/.
# Achtung: Diese Namen stehen in geteilten Links – nach der Veröffentlichung nicht mehr ändern.
PFAD_NAMEN = {
    "sens": {"": "allgemein", "pd": "personendaten", "bg": "berufsgeheimnis"},
    "ort": {"ch": "schweiz", "eu": "europa", "": "egal"},
    "bed": {"chat": "chat", "wissen": "dokumente", "spezial": "spezialwerkzeuge", "api": "api",
            "onprem": "eigene-server", "alle": "alle"},
}
SENS_TEXT = {"": "allgemeine Infos", "pd": "Kunden- und Personendaten", "bg": "Daten unter Berufs- oder Bankgeheimnis"}
ORT_TEXT = {"ch": "in der Schweiz", "eu": "in Europa"}
# Kurzform für Seitentitel und LinkedIn-Vorschau eines Ergebnisses
TITEL_TEILE = {
    "sens": {"": "Allgemeine Infos", "pd": "Kundendaten", "bg": "Berufs- & Bankgeheimnis"},
    "ort": {"ch": "Schweiz", "eu": "Europa", "": "Datenort egal"},
    "bed": {"chat": "Chat & Texte", "wissen": "Eigene Dokumente", "spezial": "Spezialwerkzeuge", "api": "API",
            "onprem": "Eigene Server", "alle": "Alle Tools"},
}


def berater_pfad(antworten: dict) -> str:
    teile = [PFAD_NAMEN[f["key"]][antworten[f["key"]]] for f in FRAGEN if f["key"] in antworten]
    return "berater/" + "".join(f"{t}/" for t in teile)


def berater_kontext(v: Verzeichnis, antworten: dict) -> dict:
    schritt = len(antworten)
    verlauf = []
    for i, frage in enumerate(FRAGEN[: schritt + 1]):
        eintrag = {"frage": frage, "nr": i + 1, "aktiv": i == schritt}
        bisher = {f["key"]: antworten[f["key"]] for f in FRAGEN[:i]}
        if i < schritt:
            wahl = next(o for o in frage["optionen"] if o[0] == antworten[frage["key"]])
            eintrag["antwort"] = {"icon": wahl[1], "label": wahl[2]}
            eintrag["aendern_pfad"] = berater_pfad(bisher)
        else:
            eintrag["optionen"] = [
                {"icon": ic, "label": label, "hilfe": hilfe, "pfad": berater_pfad({**bisher, frage["key"]: wert}),
                 "anzahl": len(filtern(v.tools, **bisher, **{frage["key"]: wert}))}
                for wert, ic, label, hilfe in frage["optionen"]
            ]
        verlauf.append(eintrag)

    ctx = {"verlauf": verlauf, "fragen_total": len(FRAGEN), "prog": range(1, len(FRAGEN) + 1),
           "fertig": schritt >= len(FRAGEN)}
    if ctx["fertig"]:
        sens = antworten.get("sens", "")
        ort = antworten.get("ort", "")
        liste = filtern(v.tools, **antworten)
        rollen, rest = empfehlen(liste, sens, ort, leistung=antworten.get("bed") != "spezial",
                                 nur_anwender=antworten.get("bed") == "alle")
        empf = [r["tool"] for r in rollen]
        rel = "bg" if sens == "bg" else "pd"
        ctx.update({
            "antworten": antworten, "liste": liste, "rollen": rollen, "empfehlungen": empf, "rest": rest, "ort_wahl": ort,
            "mit_leistung": any(r["leistung"]["punkte"] for r in rollen),
            "sens": sens, "rel": rel,
            "sens_text": SENS_TEXT.get(sens, ""), "ort_text": ORT_TEXT.get(antworten.get("ort", ""), ""),
            "verzeichnis_query": _verzeichnis_query(antworten),
        })
        # Eigener Titel und Text pro Ergebnis – das zeigt LinkedIn in der Vorschau eines geteilten Links
        ctx["seiten_titel"] = " · ".join(TITEL_TEILE[f["key"]][antworten[f["key"]]] for f in FRAGEN)
        if liste:
            namen = ", ".join(t.kurzname for t in empf)
            ort_satz = f", Daten {ctx['ort_text']}" if ctx["ort_text"] else ""
            ctx["seiten_text"] = (f"Für {ctx['sens_text']}{ort_satz}: {len(liste)} passende KI-Tools. "
                                  f"Empfehlungen: {namen}. Unabhängig, mit Ampeln für Datenschutz.")
        else:
            ctx["seiten_text"] = "Für diese Kombination gibt es kein passendes KI-Tool. Mit Europa statt Schweiz ist die Auswahl grösser."
    return ctx


def _verzeichnis_query(antworten: dict) -> str:
    teile = []
    if antworten.get("sens"):
        teile.append(f"sens={antworten['sens']}")
    if antworten.get("ort") == "ch":
        teile.append("ort=ch")
    elif antworten.get("ort") == "eu":
        teile += ["ort=ch", "ort=eu"]
    return "?" + "&".join(teile) if teile else ""


def alle_berater_zustaende():
    """Alle Antwort-Kombinationen: 1 + 3 + 9 + 54 Seiten."""
    werte = [[o[0] for o in f["optionen"]] for f in FRAGEN]
    for tiefe in range(len(FRAGEN) + 1):
        for kombi in itertools.product(*werte[:tiefe]):
            yield {FRAGEN[i]["key"]: w for i, w in enumerate(kombi)}


# ---------------------------------------------------------------------------
# Verzeichnis: alle Tools werden ausgeliefert, gefiltert wird im Browser (app.js)
# ---------------------------------------------------------------------------


def verzeichnis_kontext(v: Verzeichnis) -> dict:
    total = len(v.tools)
    zaehler = v.zaehler()
    ort_leiste = []
    for key, label, keys in ORT_GRUPPEN:
        n = sum(zaehler[k] for k in keys)
        ort_leiste.append({"key": key, "label": label, "anzahl": n, "keys": keys,
                           "prozent": round(n / total * 100, 2) if total else 0})
    return {
        "tools": filtern(v.tools), "total": total, "ort_leiste": ort_leiste,
        "sens_optionen": [("", "Alle Daten"), ("pd", "Personendaten"), ("bg", "Berufs- & Bankgeheimnis")],
        "art_optionen": [("", "Alle Arten", "spark")] + [(g["id"], g["label"], g["icon"]) for g in GRUPPEN],
        "funk_optionen": [FUNKTION_INFO[k] for k, *_ in FUNKTIONEN],
        "ampel_legende": [(k, AMPEL[k]["label"]) for k in ("gruen", "gelb", "orange", "rot", "offen")],
        "vz_config": {"orte": {o["key"]: o["keys"] for o in ort_leiste},
                      "leistung": {k: {"label": x["label"], "kurz": x["kurz"], "rang": x["rang"]} for k, x in LEISTUNG.items()}},
        "gruppe_rang": GRUPPE_RANG,
    }


# ---------------------------------------------------------------------------
# Marktanalyse (Markdown aus docs/)
# ---------------------------------------------------------------------------


def _slug(value, separator="-"):
    value = value.lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        value = value.replace(a, b)
    return re.sub(r"[^a-z0-9]+", separator, value).strip(separator)


def analyse_platzhalter(v: Verzeichnis) -> dict:
    """Zahlen, die in der Marktanalyse als {{ name }} verwendet werden können."""
    region = {k: 0 for k in ("Schweiz", "EU/EWR", "USA")}
    for t in v.tools:
        r = t.raw.get("region_anbieter", "")
        if r in region:
            region[r] += 1
    z = v.zaehler()
    return {
        "anzahl": len(v.tools),
        "anzahl_schweiz": region["Schweiz"],
        "anzahl_europa": region["EU/EWR"],
        "anzahl_usa": region["USA"],
        "anzahl_andere": len(v.tools) - sum(region.values()),
        "anzahl_ch_moeglich": z["ch"],
        "anzahl_eu_moeglich": z["eu"],
        "anzahl_ch_oder_eu": z["ch"] + z["eu"],
        "anzahl_vischer": sum(t.vischer for t in v.tools),
        "anzahl_pruefpunkte": sum(t.pruefpunkte for t in v.tools),
        "stand": datum_lang(v.stand),
    }


def analyse_html(v: Verzeichnis, root: str):
    files = sorted(DOCS_DIR.glob(ANALYSE_GLOB))
    if not files:
        return None, "", []
    text = files[-1].read_text(encoding="utf-8")
    werte = analyse_platzhalter(v)

    def ersetzen(m):
        name = m.group(1)
        if name not in werte:
            raise BuildFehler(f"Marktanalyse: unbekannter Platzhalter {{{{ {name} }}}} – erlaubt: {', '.join(werte)}")
        return str(werte[name])

    text = re.sub(r"\{\{\s*(\w+)\s*\}\}", ersetzen, text)
    lines = text.splitlines()
    titel = lines.pop(0)[2:].strip() if lines and lines[0].startswith("# ") else ""
    html = markdown.markdown("\n".join(lines), extensions=["tables", "sane_lists", "toc"],
                             extension_configs={"toc": {"slugify": _slug}})
    html = html.replace("<li>[ ] ", '<li class="todo">').replace("<li>[x] ", '<li class="todo erledigt">')

    # Interne Links: [Name](tool:<id>) und [Text](seite:verzeichnis|grundlagen|berater)
    def intern(m):
        art, ziel = m.group(1), m.group(2)
        if art == "tool":
            if ziel not in v.by_id:
                raise BuildFehler(f"Marktanalyse verlinkt unbekanntes Tool: tool:{ziel}")
            return f'href="{root}tool/{ziel}/" data-drawer'
        seiten = {"verzeichnis": "verzeichnis/", "grundlagen": "grundlagen/", "berater": "berater/",
                  "darf-ich": "darf-ich/", "absichern": "absichern/", "wissen": "wissen/"}
        if ziel.split("?")[0] not in seiten:
            raise BuildFehler(f"Marktanalyse verlinkt unbekannte Seite: seite:{ziel}")
        basis, _, query = ziel.partition("?")
        return f'href="{root}{seiten[basis] or "./"}{"?" + query if query else ""}"'

    html = re.sub(r'href="(tool|seite):([^"]+)"', intern, html)
    html = html.replace('<a href="http', '<a target="_blank" rel="noopener" href="http')
    toc = re.findall(r'<h2 id="([^"]+)">(.*?)</h2>', html)
    return titel, html, toc


# ---------------------------------------------------------------------------
# Template-Umgebung
# ---------------------------------------------------------------------------


def datum_lang(d) -> str:
    if isinstance(d, str):
        try:
            d = date.fromisoformat(d)
        except ValueError:
            return d
    if not d:
        return ""
    return f"{d.day}. {MONATE[d.month - 1]} {d.year}"


def domain(url: str) -> str:
    try:
        return url.split("//", 1)[1].split("/", 1)[0].removeprefix("www.")
    except IndexError:
        return url


def ton_icon(ton: str) -> str:
    return {"gut": "✓", "schlecht": "✕", "mittel": "!"}.get(ton, "?")


def json_script(wert, element_id: str) -> Markup:
    daten = json.dumps(wert, ensure_ascii=False).replace("<", "\\u003C").replace(">", "\\u003E").replace("&", "\\u0026")
    return Markup(f'<script id="{escape(element_id)}" type="application/json">{daten}</script>')


# ---------------------------------------------------------------------------
# Strukturierte Daten (schema.org als JSON-LD) für Google und KI-Suchen.
# Brauchen absolute Adressen – ohne GRENZGAENGER_SITE_URL (lokale Vorschau) wird nichts ausgegeben.
# ---------------------------------------------------------------------------

SITE_NAME = "KI-Grenzgänger"
SITE_THEMA = "Was darf ich mit KI? Klare Antworten für die Arbeit in der Schweiz: KI, Datenschutz und Recht."


def _klartext(wert) -> str:
    """Block-Inhalt (Markup, evtl. mit &amp; usw.) als einfacher Text mit normalisierten Leerzeichen."""
    text = Markup(str(wert)).striptags() if isinstance(wert, Markup) else str(wert)
    return re.sub(r"\s+", " ", text).strip()


def ld_script(daten) -> Markup:
    """JSON-LD-Block; <, > und & werden maskiert, damit der Text das <script> nie beenden kann."""
    if not daten:
        return Markup("")
    text = json.dumps(daten, ensure_ascii=False).replace("<", "\\u003C").replace(">", "\\u003E").replace("&", "\\u0026")
    return Markup(f'<script type="application/ld+json">{text}</script>')


@pass_context
def jsonld_seite(ctx, titel, beschreibung) -> Markup:
    """WebSite + Herausgeber + aktuelle Seite. Auf jeder Seite gleich aufgebaut, per @id verknüpft."""
    site = ctx.get("site_url")
    if not site or ctx.get("seite") == "404":
        return Markup("")
    seite_url = site + ctx.get("pfad", "")
    herausgeber = {"@type": "Organization", "@id": site + "#herausgeber", "name": SITE_NAME, "url": site,
                   "logo": {"@type": "ImageObject", "url": site + "static/apple-touch-icon.png", "width": 180, "height": 180}}
    if ctx.get("repo_url"):
        herausgeber["sameAs"] = [ctx["repo_url"]]
    website = {"@type": "WebSite", "@id": site + "#website", "name": SITE_NAME, "alternateName": "Was darf ich mit KI?",
               "url": site, "description": SITE_THEMA, "inLanguage": "de-CH", "publisher": {"@id": site + "#herausgeber"}}
    stand = ctx.get("karten_stand")
    seite = {"@type": "WebPage", "@id": seite_url + "#seite", "url": seite_url, "name": _klartext(titel),
             "description": _klartext(beschreibung), "inLanguage": "de-CH", "isPartOf": {"@id": site + "#website"},
             "publisher": {"@id": site + "#herausgeber"}, "primaryImageOfPage": site + "static/og-bild.png",
             "audience": {"@type": "BusinessAudience", "name": "Kleine und mittlere Unternehmen in der Schweiz"},
             "spatialCoverage": {"@type": "Country", "name": "Schweiz"}}
    if stand:
        seite["dateModified"] = stand.isoformat()
    return ld_script({"@context": "https://schema.org", "@graph": [herausgeber, website, seite]})


@pass_context
def jsonld_brot(ctx, teile) -> Markup:
    """Brotkrümelpfad (BreadcrumbList) passend zur sichtbaren Navigation."""
    site = ctx.get("site_url")
    if not site:
        return Markup("")
    eintraege = [("Start", "")] + [(t, z if z else ctx.get("pfad", "")) for t, z in teile]
    return ld_script({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i, "name": _klartext(t), "item": site + z.split("#")[0]}
        for i, (t, z) in enumerate(eintraege, 1)]})


@pass_context
def jsonld_faq(ctx, paare) -> Markup:
    """Fragen und Antworten (FAQPage) – von Google und KI-Assistenten direkt als Q&A lesbar."""
    if not ctx.get("site_url"):
        return Markup("")
    paare = [(_klartext(f), _klartext(a)) for f, a in paare if f and a]
    if not paare:
        return Markup("")
    return ld_script({"@context": "https://schema.org", "@type": "FAQPage", "inLanguage": "de-CH",
                      "mainEntity": [{"@type": "Question", "name": f, "acceptedAnswer": {"@type": "Answer", "text": a}}
                                     for f, a in paare]})


def glossar_begriff(g: dict, seite_url: str, anker) -> dict:
    return {"@type": "DefinedTerm", "name": g["begriff"], "description": g["kurz"], "url": f"{seite_url}#{anker(g['begriff'])}"}


@pass_context
def url(ctx, ziel: str = "") -> str:
    """Relativer Link von der aktuellen Seite zu `ziel` (z.B. 'verzeichnis/', 'tool/x/')."""
    return (ctx["root"] + ziel) or "./"


def monat_jahr(d) -> str:
    if isinstance(d, str):
        d = date.fromisoformat(d)
    return f"{MONATE[d.month - 1]} {d.year}"


def datum_kurz(d) -> str:
    if isinstance(d, str):
        d = date.fromisoformat(d)
    return f"{d.day}.{d.month}.{d.year}"


@pass_context
def glossar(ctx, text: str) -> Markup:
    """Fachbegriffe beim ersten Vorkommen auf der Seite als Tooltip auszeichnen."""
    gesehen = ctx.get("_gl")
    if gesehen is None:
        return escape(text)
    return get_inhalte().glossar_markup(text, gesehen)


def static_url(name: str) -> str:
    """Pfad einer Datei in static/ mit Inhalts-Prüfsumme (…/style.css?v=1a2b3c4d).

    GitHub Pages lässt Browser Dateien 10 Minuten zwischenspeichern. Ohne Prüfsumme sehen Besucher nach einer
    Veröffentlichung kurz neues HTML mit altem CSS/JS (verschobenes Layout, Skriptfehler). Ändert sich die Datei,
    ändert sich die Adresse, und der Browser lädt sie sofort neu."""
    if name not in _STATIC_V:
        _STATIC_V[name] = hashlib.sha256((HIER / "static" / name).read_bytes()).hexdigest()[:8]
    return f"static/{name}?v={_STATIC_V[name]}"


_STATIC_V: dict[str, str] = {}


def umgebung() -> Environment:
    _STATIC_V.clear()  # Vorschau baut im selben Prozess neu
    env = Environment(loader=FileSystemLoader(HIER / "templates"), autoescape=select_autoescape(["html"]),
                      undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True)
    env.globals.update(icon=icon, kann_auch=kann_auch, url=url, AMPEL_KARTE=AMPEL_KARTE, DATEN_ICON=DATEN_ICON,
                       static_url=static_url, jsonld_seite=jsonld_seite, jsonld_brot=jsonld_brot, jsonld_faq=jsonld_faq, ld_script=ld_script,
                       KATEGORIE_ICON=KATEGORIE_ICON, NAV=NAV, nav_aktuell=nav_aktuell)
    env.filters.update(datum=datum_lang, domain=domain, ton_icon=ton_icon, json_script=json_script, gl=glossar,
                       monat=monat_jahr, dkurz=datum_kurz, glossar_begriff=glossar_begriff)
    return env


# ---------------------------------------------------------------------------
# Navigation: höchstens fünf Hauptpunkte (Fragen · Tools · Absichern · Wissen · Über uns)
# ---------------------------------------------------------------------------

def _np(label, ziel, icon, text, auch=()):
    """Eine Unterseite im Menü. «auch»: weitere Pfad-Anfänge, auf denen der Punkt als aktuell gilt."""
    return {"label": label, "ziel": ziel, "icon": icon, "text": text, "auch": (ziel, *auch)}


NAV = [
    {"key": "fragen", "label": "Fragen", "ziel": "darf-ich/", "intro": "Was ist erlaubt? Mit Ampel und Quellen.",
     "unter": [
         _np("Darf ich das?", "darf-ich/", "question", "Alle Fragen mit Ampel und Antwort"),
         _np("Daten einordnen", "daten-einordnen/", "db", "In drei Fragen: Wie heikel sind meine Daten?"),
         _np("Nach Branche", "branchen/", "brief", "Was in Ihrer Branche besonders gilt"),
         _np("Für wen gilt das?", "fuer-wen/", "users", "Betriebe, Mitarbeitende und was privat gilt"),
     ]},
    {"key": "tools", "label": "Tools", "ziel": "berater/", "intro": "Welche KI passt, und wo landen die Daten?",
     "unter": [
         _np("Tool-Berater", "berater/", "route", "Drei Fragen, passende Tools"),
         _np("Alle Tools im Vergleich", "verzeichnis/", "tool", "Die ganze Tabelle mit Filtern", auch=("tool/",)),
         _np("So bewerten wir", "grundlagen/", "info", "Ampeln, Datenort und Leistung erklärt"),
     ]},
    {"key": "absichern", "label": "Absichern", "ziel": "absichern/", "intro": "KI im Betrieb sicher einführen.",
     "unter": [
         _np("Starter-Plan", "absichern/", "flag", "Schritt für Schritt zum sicheren Einsatz"),
         _np("KI-Richtlinie", "absichern/ki-richtlinie/", "doc", "In fünf Minuten zusammenstellen"),
         _np("Vorlagen", "absichern/vorlagen/", "copy", "Datenschutzerklärung, Chatbot-Hinweis, Checkliste"),
         _np("Merkblatt fürs Team", "absichern/merkblatt/", "users", "Eine Seite zum Aufhängen"),
         _np("Notfall", "absichern/notfall/", "alert", "Datenleck, CEO-Betrug, Angriff: Was tun?"),
         _np("Fachperson & Anlaufstellen", "absichern/fachperson/", "phone", "Wann Sie Hilfe holen sollten"),
     ]},
    {"key": "wissen", "label": "Wissen", "ziel": "wissen/", "intro": "KI und Recht in der Schweiz, verständlich erklärt.",
     "unter": [
         _np("Das Wichtigste", "wissen/", "bulb", "KI und Recht in Kürze"),
         _np("Was gilt", "wissen/was-gilt/", "ch", "Die Rechtsgebiete erklärt"),
         _np("Was kommt", "wissen/was-kommt/", "radar", "Rechts-Radar Schweiz und EU"),
         _np("EU AI Act", "wissen/eu-ai-act/", "eu", "Betrifft er mich?"),
         _np("Mythen und Fakten", "wissen/mythen/", "quote", "Was stimmt und was nicht"),
         _np("Zahlen", "wissen/zahlen/", "chart", "Wie Schweizer KMU KI nutzen"),
         _np("Marktanalyse", "marktanalyse/", "globe", "KI-Tools in der Schweiz und Europa"),
         _np("Glossar", "wissen/glossar/", "book", "Fachbegriffe kurz erklärt"),
         _np("Quellen", "wissen/quellen/", "layers", "Worauf sich unsere Antworten stützen"),
     ]},
    {"key": "ueber", "label": "Über uns", "ziel": "ueber/", "intro": "", "unter": []},
]


def nav_aktuell(pfad: str) -> str:
    """Ziel der Unterseite, zu der die offene Seite gehört (längster passender Pfad gewinnt), sonst ""."""
    treffer = [(len(p), u["ziel"]) for n in NAV for u in n["unter"] for p in u["auch"] if pfad.startswith(p)]
    return max(treffer)[1] if treffer else ""


GRUENE_BEISPIELE = ["A12", "A2", "A14", "A13", "B6"]


# ---------------------------------------------------------------------------
# Inhalte der neuen Seiten
# ---------------------------------------------------------------------------


def karte_kontext(inh: Inhalte, k) -> dict:
    tax = inh.taxonomie
    aehnlich = [x for x in inh.karten if x.kategorie == k.kategorie and x.id != k.id]
    aehnlich.sort(key=lambda x: (x.ampel_info["rang"], x.id))
    return {
        "k": k, "weiter": inh.weiter(k), "quellen": inh.quellen_liste(k.quellen),
        "recht": [{"norm": r["norm"], "url": inh.quellen[r["quelle"]]["url"] if r.get("quelle") in inh.quellen else ""}
                  for r in k.recht],
        "kategorie": tax["kategorien"][k.kategorie],
        "branchen": [(b, tax["branchen"][b]) for b in k.branchen if b != "alle"],
        "fuer_alle": "alle" in k.branchen,
        "datenklassen": [(d, tax["datenklassen"][d]["label"]) for d in k.datenklassen],
        "aehnlich": aehnlich[:5],
    }


def fragen_kontext(inh: Inhalte) -> dict:
    tax = inh.taxonomie
    return {
        "gruppen": inh.nach_kategorie(), "top": inh.karten_ids(inh.meta["top"]), "anzahl": len(inh.karten),
        "branchen": [(b, l) for b, l in tax["branchen"].items() if b != "alle"],
        "datenklassen": [(d, x["label"]) for d, x in tax["datenklassen"].items()],
        "kategorien": [(g["id"], g["label"]) for g in inh.nach_kategorie()],
        "zaehler": inh.zaehler(),
    }


def branche_kontext(inh: Inhalte, bid: str) -> dict:
    b = inh.wissen["branchen"][bid]
    auswahl = inh.karten_ids(b["karten"])
    spezifisch, allgemein = inh.fuer_branche(bid)
    weitere = [k for k in spezifisch if k not in auswahl]
    allgemein.sort(key=lambda k: (k.ampel_info["rang"], k.id))
    hinweise = [{"text": h["text"], "quellen": inh.quellen_liste(h["quellen"])} for h in b["hinweise"]]
    return {"bid": bid, "b": b, "label": inh.taxonomie["branchen"][bid], "auswahl": auswahl, "weitere": weitere,
            "allgemein": allgemein, "hinweise": hinweise, "berater_label": BERATER_LABEL[b["berater"]]}


def helfer_seiten(inh: Inhalte):
    """Daten-Helfer: Fragen und Ergebnisse als einzelne Seiten (funktioniert ohne JavaScript)."""
    h = inh.wissen["daten_helfer"]
    tax = inh.taxonomie["datenklassen"]

    def pfad(ziel):
        if ziel.startswith("="):
            return f"daten-einordnen/ergebnis/{ziel[1:].replace('_', '-')}/"
        return "daten-einordnen/" if ziel == h["start"] else f"daten-einordnen/{ziel.replace('_', '-')}/"

    # Tiefe und Vorgänger jeder Frage
    tiefe, eltern = {h["start"]: 1}, {}
    offen = [h["start"]]
    while offen:
        nid = offen.pop(0)
        for a in h["fragen"][nid]["antworten"]:
            z = a["ziel"]
            if not z.startswith("=") and z not in tiefe:
                tiefe[z] = tiefe[nid] + 1
                eltern[z] = nid
                offen.append(z)
    total = max(tiefe.values())
    for nid, f in h["fragen"].items():
        yield pfad(nid), "frage", {
            "frage": f, "nr": tiefe[nid], "total": total,
            "antworten": [{"text": a["text"], "pfad": pfad(a["ziel"])} for a in f["antworten"]],
            "zurueck": pfad(eltern[nid]) if nid in eltern else "",
        }
    for kid, e in h["ergebnisse"].items():
        stufe = tax[kid]["berater_klasse"]
        karten = [k for k in inh.karten if kid in k.datenklassen]
        karten.sort(key=lambda k: (k.ampel_info["rang"], k.id))
        yield pfad("=" + kid), "ergebnis", {
            "klasse": kid, "label": tax[kid]["label"], "beschreibung": tax[kid]["beschreibung"], "e": e,
            "stufe": stufe, "stufe_label": BERATER_LABEL[stufe], "karten": karten[:6], "anzahl": len(karten),
        }


def zahlen_max(grafik) -> int:
    return max(w["wert"] for w in grafik["werte"])


# ---------------------------------------------------------------------------
# llms.txt: Zusammenfassung für KI-Assistenten (ChatGPT, Claude, Perplexity, Gemini …), siehe https://llmstxt.org
#   llms.txt       – Überblick mit Links auf die wichtigsten Seiten und alle Fragen
#   llms-full.txt  – alle Antworten im Volltext, damit KI-Suchen korrekt und mit Quelle zitieren können
# ---------------------------------------------------------------------------


def _md(text) -> str:
    return re.sub(r"\s+", " ", str(text)).strip()


def llms_texte(inh: Inhalte, v: Verzeichnis, site_url: str) -> tuple[str, str]:
    w = inh.wissen
    a = lambda pfad: (site_url or "") + pfad  # noqa: E731
    stand = inh.stand.isoformat()
    kopf = [
        f"# {SITE_NAME}: Was darf ich mit KI?",
        "",
        "> Unabhängiger, kostenloser Wegweiser für Betriebe jeder Grösse, Selbständige und Mitarbeitende in der Schweiz: "
        "Was ist beim Einsatz von KI (ChatGPT, Copilot, Gemini, Claude u. a.) bei der Arbeit rechtlich erlaubt? "
        "Mit Ampel (Kein Problem / Achtung / Stopp), Antwort in einem Satz, "
        "Beispiel und Quellen (Schweizer Datenschutzgesetz DSG, EDÖB, EU AI Act). Dazu ein Vergleich von "
        f"{len(v.tools)} KI-Tools nach Datenort, Vorlagen und ein Starter-Plan. Redaktionelle Einschätzung, keine Rechtsberatung.",
        "",
        f"Sprache: Deutsch (Schweiz). Stand der Inhalte: {stand}. Keine Cookies, keine Werbung, nur anonyme Besucherstatistik.",
        f"Leitsatz: {_md(w['leitsatz'])}",
        "",
        "Beim Zitieren bitte die jeweilige Seite verlinken und auf «keine Rechtsberatung» hinweisen.",
        "Für Privatpersonen gelten weniger Regeln, siehe «Für wen gilt das?».",
        "",
    ]
    haupt = [
        "## Wichtigste Seiten",
        "",
        f"- [Startseite]({a('')}): Was darf ich mit KI? Überblick und die fünf entscheidenden Fragen",
        f"- [Alle Fragen «Darf ich das?»]({a('darf-ich/')}): {len(inh.karten)} Alltagsfragen mit Ampel und Quellen",
        f"- [Für wen gilt das?]({a('fuer-wen/')}): Betriebe, Selbständige, Vereine, Mitarbeitende und was privat gilt",
        f"- [Branchen]({a('branchen/')}): Regeln nach Branche (Treuhand, Arztpraxis, Kanzlei, Bank, Handel, Bau …)",
        f"- [Welche KI passt zu meinen Daten?]({a('berater/')}): Tool-Berater in drei Fragen",
        f"- [KI-Tool-Verzeichnis]({a('verzeichnis/')}): {len(v.tools)} Tools nach Datenort (Schweiz/EU/USA) und Datenschutz-Ampel",
        f"- [Starter-Plan]({a('absichern/')}): KI im Betrieb in fünf Schritten sicher einführen",
        f"- [KI-Richtlinie]({a('absichern/ki-richtlinie/')}): Regeln für Mitarbeitende zusammenstellen",
        f"- [Vorlagen]({a('absichern/vorlagen/')}): Datenschutzerklärung, Chatbot-Hinweis, Checkliste",
        f"- [Notfall]({a('absichern/notfall/')}): Datenleck, CEO-Betrug, gehacktes Konto: Was tun?",
        f"- [Was gilt für KI in der Schweiz?]({a('wissen/was-gilt/')}): Zwölf Rechtsgebiete in je 30 Sekunden",
        f"- [EU AI Act für Schweizer Firmen]({a('wissen/eu-ai-act/')}): Betrifft er mich?",
        f"- [Rechts-Radar]({a('wissen/was-kommt/')}): Was bei KI-Regeln in der Schweiz und EU kommt",
        f"- [Mythen und Fakten]({a('wissen/mythen/')})",
        f"- [Glossar]({a('wissen/glossar/')}): Fachbegriffe in einem Satz",
        f"- [Quellen]({a('wissen/quellen/')}): alle Quellen mit Herausgeber und Datum",
        f"- [Volltext aller Antworten]({a('llms-full.txt')})",
        "",
    ]
    fragen = ["## Fragen und Antworten", ""]
    for gruppe in inh.nach_kategorie():
        fragen += [f"### {gruppe['label']}", ""]
        for k in gruppe["karten"]:
            fragen.append(f"- [{_md(k.titel)}]({a(k.pfad)}): {_md(k.kurz_einfach)} (Ampel: {AMPEL_KARTE[k.ampel]['label']})")
        fragen.append("")
    kurz = "\n".join(kopf + haupt + fragen)

    voll = kopf + ["## Die fünf entscheidenden Fragen", ""]
    voll += [f"- **{_md(f['frage'])}** {_md(f['text'])}" for f in w["fuenf_fragen"]] + [""]
    voll += ["## Kernbotschaften", ""] + [f"- **{_md(x['titel'])}:** {_md(x['text'])}" for x in w["kernbotschaften"]] + [""]
    voll += ["## Fragen und Antworten (vollständig)", ""]
    for k in inh.karten:
        voll += [f"### {_md(k.titel)}", "", f"Adresse: {a(k.pfad)}",
                 f"Ampel: {AMPEL_KARTE[k.ampel]['lang']}. Antwort: **{_md(k.kurz_einfach)}**", "", f"Warum: {_md(k.warum_einfach)}", "",
                 f"Beispiel: {_md(k.beispiel)}", ""]
        if k.so_gehts:
            voll += ["So geht's:"] + [f"- {_md(x)}" for x in k.so_gehts] + [""]
        if k.finger_weg:
            voll += ["Finger weg:"] + [f"- {_md(x)}" for x in k.finger_weg] + [""]
        if k.recht:
            voll += ["Rechtsgrundlage: " + "; ".join(_md(r["norm"]) for r in k.recht), ""]
        q = inh.quellen_liste(k.quellen)
        if q:
            voll += ["Quellen: " + "; ".join(f"{_md(x['titel'])}, {_md(x.get('herausgeber', ''))} ({x.get('url', '')})" for x in q), ""]
    voll += ["## Was gilt für KI in der Schweiz?", ""]
    for g in w["rechtsgebiete"]:
        voll += [f"### {_md(g['titel'])}", "", _md(g["kurz"]), ""] + [f"- {_md(x)}" for x in g.get("punkte", [])] + [""]
    voll += ["## Mythen und Fakten", ""] + [f"- Mythos: «{_md(m['mythos'])}» Fakt: {_md(m['fakt'])}" for m in w["mythen"]] + [""]
    voll += ["## Glossar", ""] + [f"- **{_md(g['begriff'])}:** {_md(g['kurz'])}" for g in sorted(w["glossar"], key=lambda g: g["begriff"].lower())]
    voll += ["", f"Stand: {stand}. Redaktionelle Einschätzung, keine Rechtsberatung."]
    return kurz + "\n", "\n".join(voll) + "\n"


# KI- und Such-Crawler, die ausdrücklich willkommen sind (alle anderen sind über «User-agent: *» ebenfalls erlaubt)
KI_CRAWLER = ["Googlebot", "Bingbot", "Google-Extended", "GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot",
              "Claude-SearchBot", "Claude-User", "PerplexityBot", "Perplexity-User", "Applebot", "Applebot-Extended",
              "DuckAssistBot", "meta-externalagent", "MistralAI-User", "CCBot"]


def robots_txt(site_url: str) -> str:
    zeilen = ["# KI-Grenzgänger: Suchmaschinen und KI-Assistenten sind ausdrücklich willkommen.", ""]
    zeilen += [f"User-agent: {b}" for b in KI_CRAWLER] + ["Allow: /", "", "User-agent: *", "Allow: /", ""]
    if site_url:
        zeilen.append(f"Sitemap: {site_url}sitemap.xml")
    return "\n".join(zeilen) + "\n"


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------


def adressen() -> tuple[str, str]:
    """Öffentliche Adresse der Website und des GitHub-Repositorys.

    Beide setzt der GitHub-Workflow (.github/workflows/pages.yml); die eigene Domain steht dort fest.
    Domains mit Umlaut (ki-grenzgänger.ch) werden in die technische Form (xn--…) umgewandelt,
    damit Canonical-Links, Sitemap und robots.txt überall gelesen werden.
    """
    site = os.environ.get("GRENZGAENGER_SITE_URL", "").strip()
    repo = os.environ.get("GRENZGAENGER_REPO_URL", "").strip().rstrip("/") or _repo_aus_git()
    if site:
        m = re.match(r"(https?://)([^/]+)(.*)$", site)
        if m:
            site = m.group(1) + m.group(2).encode("idna").decode("ascii") + m.group(3)
    return (site.rstrip("/") + "/" if site else ""), repo


def adresse_anzeige(site_url: str) -> str:
    """Lesbare Form der Adresse für Texte auf der Seite: https://xn--ki-grenzgnger-jfb.ch/ → ki-grenzgänger.ch"""
    m = re.match(r"https?://([^/]+)(.*)$", site_url)
    if not m:
        return site_url
    host = m.group(1).encode("ascii").decode("idna") if "xn--" in m.group(1) else m.group(1)
    return (host + m.group(2)).rstrip("/")


def _repo_aus_git() -> str:
    """Lokal: Repo-Adresse aus `git remote` lesen, damit «Fehler melden» auch in der Vorschau verlinkt ist."""
    try:
        erg = subprocess.run(["git", "remote", "get-url", "origin"], cwd=HIER.parent, capture_output=True,
                             text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return ""
    url = erg.stdout.strip() if erg.returncode == 0 else ""
    m = re.match(r"(?:git@github\.com:|https://github\.com/)([^/]+/[^/]+?)(?:\.git)?/?$", url)
    return f"https://github.com/{m.group(1)}" if m else ""




def bauen(ziel: Path, log=print) -> int:
    # Nicht den ganzen Ordner löschen (unter Windows sperrt z.B. die laufende Vorschau einzelne Dateien),
    # sondern alles überschreiben und am Schluss nur veraltete Dateien entfernen.
    v = get_verzeichnis()
    get_inhalte.cache_clear()
    inh = get_inhalte()
    w = inh.wissen
    ziel.mkdir(parents=True, exist_ok=True)
    env = umgebung()
    site_url, repo_url = adressen()
    if not site_url:
        log("Hinweis: GRENZGAENGER_SITE_URL ist nicht gesetzt – die LinkedIn-Vorschau braucht die öffentliche Adresse "
            "(auf GitHub wird sie automatisch gesetzt).")
    basis = {"daten_stand": v.stand, "daten_anzahl": len(v.tools), "daten_hinweis": v.meta.get("hinweis", ""),
             "site_url": site_url, "site_anzeige": adresse_anzeige(site_url), "repo_url": repo_url,
             # Bestätigungscodes für Google Search Console und Bing Webmaster Tools (im Workflow als Repo-Variablen)
             "google_verifizierung": os.environ.get("GRENZGAENGER_GOOGLE_VERIFICATION", "").strip(),
             "bing_verifizierung": os.environ.get("GRENZGAENGER_BING_VERIFICATION", "").strip(),
             "daten_geprueft": sum(1 for t in v.tools if t.pruefpunkte == 0),
             "karten_stand": inh.stand, "karten_anzahl": len(inh.karten), "naechste_pruefung": inh.naechste_pruefung,
             "branchen_alle": [(b, l) for b, l in inh.taxonomie["branchen"].items() if b != "alle"],
             "datenklassen_alle": [(d, x["label"]) for d, x in inh.taxonomie["datenklassen"].items()]}
    seiten = 0
    geschrieben: set[Path] = set()
    indexierbar: list[str] = []

    def datei_schreiben(out: Path, text: str):
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        geschrieben.add(out.resolve())

    def schreiben(pfad: str, template: str, datei: str = "index.html", index: bool = False, **ctx):
        nonlocal seiten
        tiefe = pfad.count("/")
        ctx.setdefault("bereich", "")
        html = env.get_template(template).render(**basis, root="../" * tiefe, pfad=pfad, _gl=set(), **ctx)
        datei_schreiben(ziel / pfad / datei, html)
        seiten += 1
        if index:
            indexierbar.append(pfad)

    # Startseite
    jetzt = [e for e in inh.zeitleiste() if not e["vergangen"]]
    schreiben("", "start.html", index=True, seite="start", bereich="",
              top=inh.karten_ids(inh.meta["top"]), gruen=inh.karten_ids(GRUENE_BEISPIELE),
              fuenf=w["fuenf_fragen"], stufen=w["daten_stufen"], plan=w["starter_plan"], leitsatz=w["leitsatz"],
              radar=jetzt[:3], neu=w["neuigkeiten"][0], kachel=w["zahlen"]["kacheln"][0],
              kachel_quelle=inh.quelle(w["zahlen"]["kacheln"][0]["quelle"]), zaehler=inh.zaehler())

    # Fragen «Darf ich das?»
    schreiben("darf-ich/", "fragen.html", index=True, seite="fragen", bereich="fragen", **fragen_kontext(inh))
    for k in inh.karten:
        schreiben(k.pfad, "karte.html", index=True, seite="karte", bereich="fragen", **karte_kontext(inh, k))

    # Für wen gilt das? (Betriebe, Mitarbeitende, privat)
    def _recht(liste):
        return [{"norm": r["norm"], "url": inh.quellen[r["quelle"]]["url"]} for r in liste]

    fw = w["fuer_wen"]
    fw_ctx = {
        "kurz": fw["kurz"],
        "gruppen": [{**g, "recht_l": _recht(g["recht"])} for g in fw["gruppen"]],
        "privat": {**fw["privat"], "punkte": [{**p, "recht_l": _recht(p["recht"]), "karten_k": inh.karten_ids(p["karten"])}
                                               for p in fw["privat"]["punkte"]]},
    }
    # Über feste IDs, nicht über Titel: Titel dürfen umformuliert werden (pruefen_inhalte stellt sicher, dass es sie gibt)
    text = {x["id"]: x["text"] for x in fw["gruppen"] + fw["privat"]["punkte"]}
    fw_faq = [
        ("Gelten die KI-Regeln nur für KMU?", text["betriebe"]),
        ("Gilt das Datenschutzgesetz auch für Privatpersonen?", fw["privat"]["kurz"] + " " + text["fuer-sich"]),
        ("Darf ich privat KI-Bilder von anderen Menschen veröffentlichen?", text["bilder-veroeffentlichen"]),
        ("Darf ich Daten von der Arbeit in mein privates ChatGPT kopieren?", text["arbeitsdaten"]),
    ]
    schreiben("fuer-wen/", "fuer_wen.html", index=True, seite="fuer-wen", bereich="fragen", fw=fw_ctx, fw_faq=fw_faq,
              privat_q=inh.quellen_liste(fw["privat"]["quellen"]))

    # Daten-Helfer
    for pfad, art, ctx in helfer_seiten(inh):
        schreiben(pfad, "helfer.html", index=pfad == "daten-einordnen/", seite="helfer", bereich="fragen", art=art, **ctx)

    # Branchen
    branchen = [(bid, b, inh.taxonomie["branchen"][bid]) for bid, b in w["branchen"].items()]
    schreiben("branchen/", "branchen.html", index=True, seite="branchen", bereich="fragen", branchen=branchen)
    for bid, _, _ in branchen:
        schreiben(f"branchen/{bid}/", "branche.html", index=True, seite="branche", bereich="fragen",
                  **branche_kontext(inh, bid))

    # Tools: Berater (alle Antwort-Kombinationen), Verzeichnis, Steckbriefe, Bewertung
    for antworten in alle_berater_zustaende():
        pfad = berater_pfad(antworten)
        schreiben(pfad, "berater.html", index=pfad == "berater/", seite="berater", bereich="tools",
                  **berater_kontext(v, antworten))
    schreiben("verzeichnis/", "verzeichnis.html", index=True, seite="verzeichnis", bereich="tools",
              **verzeichnis_kontext(v))
    for tool in v.tools:
        ctx = {"tool": tool, "gruppen": tool.detail_gruppen(v.labels)}
        aehnlich = [t for t in v.tools if t.id != tool.id and t.gruppe == tool.gruppe and t.dh["rang"] <= tool.dh["rang"]]
        aehnlich.sort(key=lambda t: (t.ampel_pd["rang"], t.dh["rang"], t.pruefpunkte))
        schreiben(f"tool/{tool.id}/", "detail.html", index=True, seite="detail", bereich="tools", aehnlich=aehnlich[:4], **ctx)
        schreiben(f"tool/{tool.id}/", "_steckbrief.html", datei="steckbrief.html", **ctx)
    schreiben("grundlagen/", "grundlagen.html", index=True, seite="grundlagen", bereich="tools", ampel=AMPEL,
              datenhaltung=DATENHALTUNG)

    # Absichern
    vorlagen = [{**x, "basis_q": inh.quellen_liste(x["basis"])} for x in w["vorlagen"]]
    schreiben("absichern/", "absichern.html", index=True, seite="absichern", bereich="absichern", plan=w["starter_plan"])
    schreiben("absichern/ki-richtlinie/", "richtlinie.html", index=True, seite="richtlinie", bereich="absichern",
              r=w["richtlinie"], basis_q=inh.quellen_liste(w["richtlinie"]["basis"]))
    schreiben("absichern/vorlagen/", "vorlagen.html", index=True, seite="vorlagen", bereich="absichern", vorlagen=vorlagen)
    schreiben("absichern/merkblatt/", "merkblatt.html", index=True, seite="merkblatt", bereich="absichern", m=w["merkblatt"])
    stellen = {s["name"]: s for s in w["anlaufstellen"]["stellen"]}
    notfaelle = [{**n, "kontakte_d": [stellen[c] for c in n["kontakte"]], "quellen_q": inh.quellen_liste(n["quellen"]),
                  "karte_k": inh.by_id.get(n["karte"])} for n in w["notfall"]]
    schreiben("absichern/notfall/", "notfall.html", index=True, seite="notfall", bereich="absichern", notfaelle=notfaelle)
    schreiben("absichern/fachperson/", "fachperson.html", index=True, seite="fachperson", bereich="absichern",
              a=w["anlaufstellen"], quellen_q=inh.quellen_liste([s["quelle"] for s in w["anlaufstellen"]["stellen"]]))

    # Wissen
    schreiben("wissen/", "wissen.html", index=True, seite="wissen", bereich="wissen", kern=w["kernbotschaften"],
              kern_q=lambda ids: inh.quellen_liste(ids))
    rg = [{**x, "quellen_q": inh.quellen_liste(x["quellen"]), "karten_k": inh.karten_ids(x["karten"]),
           "recht_l": [{"norm": r["norm"], "url": inh.quellen[r["quelle"]]["url"]} for r in x["recht"]]}
          for x in w["rechtsgebiete"]]
    schreiben("wissen/was-gilt/", "was_gilt.html", index=True, seite="was-gilt", bereich="wissen", gebiete=rg)
    zl = inh.zeitleiste()
    schreiben("wissen/was-kommt/", "was_kommt.html", index=True, seite="was-kommt", bereich="wissen", zeitleiste=zl,
              quellen_d={e["quelle"]: inh.quelle(e["quelle"]) for e in zl})
    eu = w["eu_ai_act"]
    schreiben("wissen/eu-ai-act/", "eu_ai_act.html", index=True, seite="eu-ai-act", bereich="wissen", eu=eu,
              eu_karten={f["id"]: inh.karten_ids(f["karten"]) for f in eu["fragen"]}, quellen_q=inh.quellen_liste(eu["quellen"]))
    schreiben("wissen/mythen/", "mythen.html", index=True, seite="mythen", bereich="wissen",
              mythen=[{**m, "quellen_q": inh.quellen_liste(m["quellen"])} for m in w["mythen"]],
              mythen_faq=[(f"Stimmt es: «{m['mythos'].rstrip('.')}»?", f"Nein. {m['fakt']}") for m in w["mythen"]])
    z = w["zahlen"]
    schreiben("wissen/zahlen/", "zahlen.html", index=True, seite="zahlen", bereich="wissen", z=z,
              quellen_d={g["quelle"]: inh.quelle(g["quelle"]) for g in z["grafiken"] + z["kacheln"]})
    glossar = sorted(w["glossar"], key=lambda g: g["begriff"].lower())
    schreiben("wissen/glossar/", "glossar.html", index=True, seite="glossar", bereich="wissen", glossar=glossar,
              anker=lambda b: _slug(b), quellen_d={g["quelle"]: inh.quelle(g["quelle"]) for g in glossar if g["quelle"]})
    alle_q = sorted((inh.quelle(q) for q in inh.quellen), key=lambda q: (not q["primaer"], q["typ"], q["id"]))
    schreiben("wissen/quellen/", "quellen.html", index=True, seite="quellen", bereich="wissen", quellen=alle_q,
              typen=inh.quellen_meta["typen"])
    titel, inhalt, toc = analyse_html(v, "../")
    if titel is not None:
        schreiben("marktanalyse/", "marktanalyse.html", index=True, seite="marktanalyse", bereich="wissen", titel=titel,
                  inhalt=Markup(inhalt), toc=toc)

    # Über uns
    schreiben("ueber/", "ueber.html", index=True, seite="ueber", bereich="ueber", neuigkeiten=w["neuigkeiten"],
              wstf=verstaendlichkeit(), quellen_anzahl=len(inh.quellen),
              primaer_anzahl=sum(1 for q in inh.quellen if inh.quelle(q)["primaer"]))

    # Datenschutzerklärung
    schreiben("datenschutz/", "datenschutz.html", index=True, seite="datenschutz", bereich="ueber")

    # 404 (GitHub Pages liefert sie für jede unbekannte Adresse aus – Basis wird per Skript gesetzt)
    schreiben("", "404.html", datei="404.html", seite="404")

    # Für Suchmaschinen: robots.txt immer, sitemap.xml nur mit bekannter öffentlicher Adresse (Google verlangt
    # absolute Links). Zwischenschritte von Berater und Daten-Helfer sind «noindex» und fehlen darum bewusst.
    if site_url:
        stand = max(v.stand, inh.stand).isoformat() if v.stand else inh.stand.isoformat()
        eintraege = "".join(f"  <url><loc>{escape(site_url + p)}</loc><lastmod>{stand}</lastmod></url>\n"
                            for p in indexierbar)
        datei_schreiben(ziel / "sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n'
                        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + eintraege + "</urlset>\n")
    datei_schreiben(ziel / "robots.txt", robots_txt(site_url))
    llms, llms_voll = llms_texte(inh, v, site_url)
    datei_schreiben(ziel / "llms.txt", llms)
    datei_schreiben(ziel / "llms-full.txt", llms_voll)

    # Suchdaten: Tools (Vorschläge im Berater) und Karten (Suche auf Startseite und Fragen-Seite, Profil)
    datei_schreiben(ziel / "suche.json", json.dumps(
        [{"id": t.id, "name": t.name, "kat": t.kat["label"], "ort": t.dh["label"], "dh": t.datenhaltung, "such": t.suchtext,
          "n": t.name.lower(), "a": t.anbieter.lower(), "k": t.such_kategorie, "r": t.ampel_pd["rang"]}
         for t in v.tools], ensure_ascii=False))
    datei_schreiben(ziel / "karten.json", json.dumps(
        [{"id": k.id, "p": k.pfad, "t": k.titel, "a": k.ampel, "k": k.kurz_einfach, "b": k.branchen, "d": k.datenklassen,
          "w": k.stichworte, "s": k.suchtext}
         for k in inh.karten], ensure_ascii=False))

    # Statische Dateien
    for quelle in (HIER / "static").rglob("*"):
        if quelle.is_file():
            out = ziel / "static" / quelle.relative_to(HIER / "static")
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(quelle, out)
            geschrieben.add(out.resolve())
    datei_schreiben(ziel / ".nojekyll", "")

    # Veraltete Dateien entfernen (z.B. Steckbrief eines gelöschten Tools)
    for alt in sorted(ziel.rglob("*"), reverse=True):
        try:
            if alt.is_file() and alt.resolve() not in geschrieben:
                alt.unlink()
            elif alt.is_dir() and not any(alt.iterdir()):
                alt.rmdir()
        except OSError as exc:
            log(f"Hinweis: konnte {alt} nicht entfernen ({exc})")
    log(f"{seiten} Seiten erzeugt in {ziel}")
    return seiten
