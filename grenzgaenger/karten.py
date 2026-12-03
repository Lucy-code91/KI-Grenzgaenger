"""Szenario-Karten «Darf ich das?», Quellenverzeichnis und Wissensseiten.

Lädt docs/szenario-karten.json, docs/quellen.json und docs/wissen.json, prüft sie und stellt
Hilfsfunktionen für die Website bereit (Ampeln, nächster Schritt, Glossar-Tooltips, Verständlichkeit).
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date
from functools import lru_cache

from markupsafe import Markup, escape

from .data import DOCS_DIR

KARTEN_DATEI = DOCS_DIR / "szenario-karten.json"
QUELLEN_DATEI = DOCS_DIR / "quellen.json"
WISSEN_DATEI = DOCS_DIR / "wissen.json"

# Ampel der Karten: immer mit Text und Symbol, nie nur Farbe.
# Die Bezeichnung sagt, wie heikel die Lage ist, nicht «Ja» oder «Nein»: Die eigentliche Antwort steht
# gleich daneben (kurz_einfach). So passt sie auch zu Fragen wie «Was tun?» oder «Muss ich …?».
AMPEL_KARTE = {
    "gruen": {"key": "gruen", "label": "Kein Problem", "lang": "Kein Problem: erlaubt, mit gesundem Menschenverstand",
              "zeichen": "✓", "rang": 0},
    "gelb": {"key": "gelb", "label": "Achtung", "lang": "Achtung: geht nur, wenn die Bedingungen stimmen",
             "zeichen": "!", "rang": 1},
    "rot": {"key": "rot", "label": "Stopp", "lang": "Stopp: verboten, riskant oder nur in engen Ausnahmen",
            "zeichen": "✕", "rang": 2},
}

KATEGORIE_ICON = {
    "daten_tools": "doc", "personal": "users", "organisation": "brief", "kommunikation": "chat",
    "meetings_telefon": "mic", "entscheide": "check", "ueberwachung": "scan", "gesundheit": "lock",
    "produkte_eu": "eu", "sicherheit": "lock",
}
# Reihenfolge der Kategorien in der Übersicht
KATEGORIE_REIHE = ["daten_tools", "organisation", "personal", "kommunikation", "meetings_telefon", "entscheide",
                   "ueberwachung", "gesundheit", "produkte_eu", "sicherheit"]

DATEN_ICON = {
    "allgemein": "doc", "geschaeftsgeheimnis": "brief", "personendaten": "users", "mitarbeitende": "users",
    "besonders_schuetzenswert": "lock", "bild_stimme": "mic", "berufsgeheimnis": "lock", "bankgeheimnis": "lock",
}
# Datenklasse -> Berater-Stufe (Pfad /berater/<stufe>/)
BERATER_STUFE = {"allgemein": "allgemein", "personendaten": "personendaten", "berufsgeheimnis": "berufsgeheimnis"}
BERATER_LABEL = {"allgemein": "allgemeine Infos", "personendaten": "Kunden- und Personendaten",
                 "berufsgeheimnis": "Berufs- und Bankgeheimnisse"}

WEITER_ARTEN = {"tool", "richtlinie", "notfall", "fachperson", "eu-ai-act"}

STATUS_TEXT = {"gilt": "gilt", "beschlossen": "beschlossen", "in_arbeit": "in Arbeit", "kommt": "kommt"}
SPUR_TEXT = {"ch": "Schweiz", "eu": "EU", "int": "International"}

# Zielwerte der 1. Wiener Sachtextformel (4 = sehr leicht, 15 = sehr schwer)
WSTF_ZIEL = {"kurz_einfach": 7.0, "warum_einfach": 9.0}


class InhaltsFehler(Exception):
    pass


# ---------------------------------------------------------------------------
# Verständlichkeit: 1. Wiener Sachtextformel
# ---------------------------------------------------------------------------

_WORT = re.compile(r"[A-Za-zÄÖÜäöüßéèàç0-9]+(?:[-'][A-Za-zÄÖÜäöüßéèàç0-9]+)*")
_DIPHTHONG = re.compile(r"(?:ei|ai|au|äu|eu|ie|ee|aa|oo|ey|ay)")


def silben(wort: str) -> int:
    w = wort.lower()
    if w.isdigit():
        return 1
    n = 0
    for gruppe in re.findall(r"[aeiouyäöü]+", w):
        n += max(1, len(gruppe) - len(_DIPHTHONG.findall(gruppe)))
    return max(1, n)


def wstf(text: str) -> float:
    """1. Wiener Sachtextformel nach Bamberger/Vanecek."""
    saetze = [s for s in re.split(r"[.!?:]+(?:\s|$)|\s–\s", text) if _WORT.search(s)]
    woerter = _WORT.findall(text)
    if not woerter or not saetze:
        return 0.0
    n = len(woerter)
    ms = 100 * sum(silben(w) >= 3 for w in woerter) / n
    sl = n / len(saetze)
    iw = 100 * sum(len(w) > 6 for w in woerter) / n
    es = 100 * sum(silben(w) == 1 for w in woerter) / n
    return round(0.1935 * ms + 0.1672 * sl + 0.1297 * iw - 0.0327 * es - 0.875, 1)


# ---------------------------------------------------------------------------
# Daten
# ---------------------------------------------------------------------------


@dataclass
class Karte:
    raw: dict

    def __getattr__(self, item):
        try:
            return self.raw[item]
        except KeyError as exc:
            raise AttributeError(item) from exc

    @property
    def ampel_info(self) -> dict:
        return AMPEL_KARTE[self.raw["ampel"]]

    @property
    def pfad(self) -> str:
        return f"darf-ich/{self.raw['slug']}/"

    @property
    def nummer(self) -> str:
        return self.raw["id"]

    @property
    def suchtext(self) -> str:
        teile = [self.titel, self.kurz_einfach, self.beispiel, " ".join(self.stichworte), self.kurz]
        return " ".join(teile).lower()


@dataclass
class Inhalte:
    meta: dict
    taxonomie: dict
    karten: list
    quellen: dict
    quellen_meta: dict
    wissen: dict

    def __post_init__(self):
        self.by_id = {k.id: k for k in self.karten}
        self.by_slug = {k.slug: k for k in self.karten}
        self.glossar = self.wissen.get("glossar", [])
        muster = []
        for i, g in enumerate(self.glossar):
            for m in g.get("muster", []):
                muster.append((m, i))
        muster.sort(key=lambda x: -len(x[0]))
        self._gl_muster = dict(muster)
        self._gl_rx = (re.compile(r"(?<![\wÄÖÜäöü-])(" + "|".join(re.escape(m) for m, _ in muster) + r")(?![\wÄÖÜäöü])")
                       if muster else None)

    # --- Karten ---------------------------------------------------------
    @property
    def stand(self) -> date:
        return date.fromisoformat(self.meta["stand"])

    @property
    def naechste_pruefung(self) -> date:
        return date.fromisoformat(self.meta["naechste_pruefung"])

    def karten_ids(self, ids) -> list:
        return [self.by_id[i] for i in ids if i in self.by_id]

    def nach_kategorie(self, karten=None):
        karten = karten if karten is not None else self.karten
        gruppen = []
        for kat in KATEGORIE_REIHE:
            liste = [k for k in karten if k.kategorie == kat]
            if liste:
                liste.sort(key=lambda k: (k.ampel_info["rang"], k.id))
                gruppen.append({"id": kat, "label": self.taxonomie["kategorien"][kat], "icon": KATEGORIE_ICON[kat],
                                "karten": liste})
        return gruppen

    def fuer_branche(self, branche: str):
        spezifisch = [k for k in self.karten if branche in k.branchen]
        allgemein = [k for k in self.karten if "alle" in k.branchen and branche not in k.branchen]
        return spezifisch, allgemein

    def zaehler(self) -> dict:
        z = {a: 0 for a in AMPEL_KARTE}
        for k in self.karten:
            z[k.ampel] += 1
        return z

    def weiter(self, karte: Karte) -> dict:
        art = karte.weiter
        if art == "tool":
            stufe = karte.berater_klasse
            return {"art": art, "text": "Passendes Tool finden", "ziel": f"berater/{stufe}/",
                    "hilfe": f"Tools mit Ampel für {BERATER_LABEL[stufe]}", "icon": "search"}
        if art == "richtlinie":
            return {"art": art, "text": "KI-Richtlinie zusammenstellen", "ziel": "absichern/ki-richtlinie/",
                    "hilfe": "Eine Seite mit klaren Regeln für Ihr Team, in fünf Minuten.", "icon": "doc"}
        if art == "notfall":
            return {"art": art, "text": "Notfall-Ablauf öffnen", "ziel": "absichern/notfall/",
                    "hilfe": "Schritt für Schritt, mit Telefonnummern. Auch zum Ausdrucken.", "icon": "lock"}
        if art == "fachperson":
            return {"art": art, "text": "Wann brauche ich eine Fachperson?", "ziel": "absichern/fachperson/",
                    "hilfe": "Faustregeln und Anlaufstellen, ohne Werbung für einzelne Kanzleien.", "icon": "users"}
        if art == "eu-ai-act":
            return {"art": art, "text": "Betrifft mich der EU AI Act?", "ziel": "wissen/eu-ai-act/",
                    "hilfe": "Vier Fragen, eine klare Einschätzung.", "icon": "eu"}
        if art.startswith("vorlage:"):
            vid = art.split(":", 1)[1]
            v = next(v for v in self.wissen["vorlagen"] if v["id"] == vid)
            return {"art": "vorlage", "text": "Vorlage: " + v["titel"], "ziel": f"absichern/vorlagen/#{vid}",
                    "hilfe": v["wozu"], "icon": "doc"}
        raise InhaltsFehler(f"Karte {karte.id}: unbekannter nächster Schritt «{art}»")

    # --- Quellen --------------------------------------------------------
    def quelle(self, qid: str) -> dict:
        q = self.quellen[qid]
        typen = self.quellen_meta["typen"]
        return {"id": qid, **q, "typ_label": typen.get(q["typ"], q["typ"]),
                "primaer": q["typ"] in self.quellen_meta["primaer"]}

    def quellen_liste(self, ids) -> list:
        """Quellen sortiert: Behörden und Gesetze zuerst (Quellenhierarchie)."""
        qs = [self.quelle(i) for i in dict.fromkeys(ids) if i in self.quellen]
        return sorted(qs, key=lambda q: (not q["primaer"], q["id"]))

    # --- Zeitleiste ------------------------------------------------------
    def zeitleiste(self):
        eintraege = []
        for e in self.wissen["zeitleiste"]:
            d = date.fromisoformat(e["datum"])
            eintraege.append({**e, "d": d, "vergangen": d <= self.stand,
                              "status_text": STATUS_TEXT[e["status"]], "spur_text": SPUR_TEXT[e["spur"]]})
        return sorted(eintraege, key=lambda e: e["d"])

    # --- Glossar --------------------------------------------------------
    def glossar_markup(self, text: str, gesehen: set) -> Markup:
        """Fachbegriffe beim ersten Vorkommen auf der Seite als Tooltip auszeichnen."""
        html = str(escape(text))
        if not self._gl_rx:
            return Markup(html)

        def ersetzen(m):
            i = self._gl_muster[m.group(1)]
            if i in gesehen:
                return m.group(0)
            gesehen.add(i)
            g = self.glossar[i]
            return (f'<button type="button" class="gl" data-gl="{escape(g["begriff"])}" '
                    f'data-erkl="{escape(g["kurz"])}" title="{escape(g["kurz"])}">{m.group(1)}</button>')

        return Markup(self._gl_rx.sub(ersetzen, html))


def _laden(datei):
    try:
        return json.loads(datei.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise InhaltsFehler(f"{datei.name}: ungültiges JSON ({exc})") from exc


@lru_cache(maxsize=1)
def get_inhalte() -> Inhalte:
    k = _laden(KARTEN_DATEI)
    q = _laden(QUELLEN_DATEI)
    w = _laden(WISSEN_DATEI)
    return Inhalte(meta=k["meta"], taxonomie=k["taxonomie"], karten=[Karte(x) for x in k["karten"]],
                   quellen=q["quellen"], quellen_meta=q["meta"], wissen=w)


# ---------------------------------------------------------------------------
# Prüfung (wird von datencheck.py und build.py aufgerufen)
# ---------------------------------------------------------------------------

PFLICHT = ["id", "slug", "titel", "kategorie", "ampel", "kurz", "warum", "so_gehts", "finger_weg", "recht", "quellen",
           "datenklassen", "berater_klasse", "branchen", "eu_relevant", "kurz_einfach", "warum_einfach", "beispiel",
           "stichworte", "weiter"]


def pruefen_inhalte(ausgabe=print) -> bool:
    """Prüft Karten, Quellen und Wissensdaten. Fehler brechen den Build ab, WSTF-Werte sind nur Hinweise."""
    fehler, hinweise = [], []
    try:
        k = _laden(KARTEN_DATEI)
        q = _laden(QUELLEN_DATEI)
        w = _laden(WISSEN_DATEI)
    except (InhaltsFehler, OSError) as exc:
        ausgabe(f"FEHLER: {exc}")
        return False
    quellen = q["quellen"]
    tax = k["taxonomie"]
    ids, slugs = set(), set()
    vorlagen = {v["id"] for v in w.get("vorlagen", [])}

    def q_pruefen(wo, liste):
        for qid in liste:
            if qid and qid not in quellen:
                fehler.append(f"{wo}: unbekannte Quelle {qid}")

    for karte in k["karten"]:
        kid = karte.get("id", "?")
        for feld in PFLICHT:
            if feld not in karte:
                fehler.append(f"Karte {kid}: Feld «{feld}» fehlt")
        if kid in ids:
            fehler.append(f"Karte {kid}: ID doppelt")
        ids.add(kid)
        if karte.get("slug") in slugs:
            fehler.append(f"Karte {kid}: Adresse «{karte.get('slug')}» doppelt")
        slugs.add(karte.get("slug"))
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", karte.get("slug", "")):
            fehler.append(f"Karte {kid}: Adresse «{karte.get('slug')}» darf nur a–z, 0–9 und Bindestriche enthalten")
        if karte.get("ampel") not in AMPEL_KARTE:
            fehler.append(f"Karte {kid}: Ampel «{karte.get('ampel')}» unbekannt")
        if karte.get("kategorie") not in tax["kategorien"]:
            fehler.append(f"Karte {kid}: Kategorie «{karte.get('kategorie')}» unbekannt")
        for d in karte.get("datenklassen", []):
            if d not in tax["datenklassen"]:
                fehler.append(f"Karte {kid}: Datenklasse «{d}» unbekannt")
        for b in karte.get("branchen", []):
            if b not in tax["branchen"]:
                fehler.append(f"Karte {kid}: Branche «{b}» unbekannt")
        if karte.get("berater_klasse") not in BERATER_STUFE:
            fehler.append(f"Karte {kid}: Berater-Klasse «{karte.get('berater_klasse')}» unbekannt")
        weiter = karte.get("weiter", "")
        if weiter not in WEITER_ARTEN and not (weiter.startswith("vorlage:") and weiter[8:] in vorlagen):
            fehler.append(f"Karte {kid}: nächster Schritt «{weiter}» unbekannt")
        q_pruefen(f"Karte {kid}", karte.get("quellen", []))
        q_pruefen(f"Karte {kid} (Recht)", [r.get("quelle", "") for r in karte.get("recht", [])])
        if not karte.get("quellen"):
            fehler.append(f"Karte {kid}: mindestens eine Quelle nötig")
        for feld, ziel in WSTF_ZIEL.items():
            wert = wstf(karte.get(feld, ""))
            if wert > ziel:
                hinweise.append((feld, kid, wert, ziel))

    for kid in k["meta"].get("top", []):
        if kid not in ids:
            fehler.append(f"Top-Liste: unbekannte Karte {kid}")

    # Wissensdaten: Querverweise auf Karten und Quellen
    def karten_pruefen(wo, liste):
        for kid in liste:
            if kid and kid not in ids:
                fehler.append(f"{wo}: unbekannte Karte {kid}")

    for i, x in enumerate(w.get("kernbotschaften", [])):
        q_pruefen(f"Kernbotschaft {i + 1}", x["quellen"])
    for x in w.get("fuenf_fragen", []):
        karten_pruefen(f"Fünf Fragen «{x['frage']}»", x["karten"])
    for x in w.get("zeitleiste", []):
        q_pruefen(f"Zeitleiste «{x['titel']}»", [x["quelle"]])
        try:
            date.fromisoformat(x["datum"])
        except ValueError:
            fehler.append(f"Zeitleiste «{x['titel']}»: Datum «{x['datum']}» ungültig")
        if x["status"] not in STATUS_TEXT or x["spur"] not in SPUR_TEXT:
            fehler.append(f"Zeitleiste «{x['titel']}»: Status oder Spur unbekannt")
    for x in w.get("rechtsgebiete", []):
        q_pruefen(f"Rechtsgebiet «{x['titel']}»", x["quellen"] + [r["quelle"] for r in x["recht"]])
        karten_pruefen(f"Rechtsgebiet «{x['titel']}»", x["karten"])
    fw = w.get("fuer_wen", {})
    gruppen, punkte = fw.get("gruppen", []), fw.get("privat", {}).get("punkte", [])
    # IDs werden zu Sprungmarken auf /fuer-wen/ und tragen die FAQ (site.py): eindeutig, nicht «arbeit»/«privat»
    fw_ids = {"arbeit", "privat"}
    for x in gruppen + punkte:
        wo = f"Für wen «{x['titel']}»"
        q_pruefen(wo, [r["quelle"] for r in x["recht"]])
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", x.get("id", "")):
            fehler.append(f"{wo}: «id» fehlt oder enthält mehr als a–z, 0–9 und Bindestriche")
        elif x["id"] in fw_ids:
            fehler.append(f"{wo}: «id» «{x['id']}» doppelt oder reserviert")
        fw_ids.add(x.get("id", ""))
    from .ui import ICONS
    for x in gruppen:
        if x.get("gilt") not in ("ja", "teils", "nein"):
            fehler.append(f"Für wen «{x['titel']}»: «gilt» muss ja, teils oder nein sein")
        if x.get("icon") not in ICONS:
            fehler.append(f"Für wen «{x['titel']}»: Symbol «{x.get('icon')}» unbekannt")
        if "karten" in x or "ampel" in x:
            fehler.append(f"Für wen «{x['titel']}»: «karten» und «ampel» werden bei Gruppen nicht angezeigt")
    for x in punkte:
        karten_pruefen(f"Für wen «{x['titel']}»", x.get("karten", []))
        if x.get("ampel") not in AMPEL_KARTE:
            fehler.append(f"Für wen «{x['titel']}»: Ampel «{x.get('ampel')}» unbekannt")
    for i in ("betriebe", "fuer-sich", "bilder-veroeffentlichen", "arbeitsdaten"):  # für die FAQ in site.py
        if i not in fw_ids:
            fehler.append(f"Für wen: Eintrag mit «id» «{i}» fehlt (wird für die FAQ gebraucht)")
    q_pruefen("Für wen (privat)", fw.get("privat", {}).get("quellen", []))
    for x in w.get("mythen", []):
        q_pruefen(f"Mythos «{x['mythos'][:30]}…»", x["quellen"])
    for x in w.get("glossar", []):
        q_pruefen(f"Glossar «{x['begriff']}»", [x.get("quelle", "")])
    for x in w.get("vorlagen", []):
        q_pruefen(f"Vorlage «{x['titel']}»", x["basis"])
    for x in w.get("notfall", []):
        q_pruefen(f"Notfall «{x['titel']}»", x["quellen"])
        karten_pruefen(f"Notfall «{x['titel']}»", [x.get("karte", "")])
    for bid, x in w.get("branchen", {}).items():
        if bid not in tax["branchen"]:
            fehler.append(f"Branche «{bid}» fehlt in der Taxonomie der Karten")
        karten_pruefen(f"Branche «{bid}»", x["karten"])
        for h in x["hinweise"]:
            q_pruefen(f"Branche «{bid}»", h["quellen"])
    for b in tax["branchen"]:
        if b != "alle" and b not in w.get("branchen", {}):
            fehler.append(f"Branche «{b}»: Einstiegsseite fehlt in wissen.json")
    eu = w.get("eu_ai_act", {})
    q_pruefen("EU AI Act", eu.get("quellen", []))
    for x in eu.get("fragen", []):
        karten_pruefen(f"EU AI Act «{x['id']}»", x["karten"])
    for g in w.get("zahlen", {}).get("grafiken", []) + w.get("zahlen", {}).get("kacheln", []):
        q_pruefen("Zahlen", [g["quelle"]])
    helfer = w.get("daten_helfer", {})
    for nid, frage in helfer.get("fragen", {}).items():
        for a in frage["antworten"]:
            ziel = a["ziel"]
            if ziel.startswith("="):
                if ziel[1:] not in tax["datenklassen"] or ziel[1:] not in helfer.get("ergebnisse", {}):
                    fehler.append(f"Daten-Helfer «{nid}»: Ergebnis «{ziel[1:]}» unbekannt")
            elif ziel not in helfer["fragen"]:
                fehler.append(f"Daten-Helfer «{nid}»: Frage «{ziel}» unbekannt")

    for f in fehler:
        ausgabe(f"FEHLER: {f}")
    if hinweise:
        ausgabe(f"Hinweis Verständlichkeit: {len(hinweise)} Texte über dem Ziel der Wiener Sachtextformel:")
        for feld, kid, wert, ziel in sorted(hinweise, key=lambda h: -h[2])[:12]:
            ausgabe(f"  {kid} {feld}: {wert} (Ziel ≤ {ziel})")
    if not fehler:
        werte = {f: [wstf(x.get(f, "")) for x in k["karten"]] for f in WSTF_ZIEL}
        mittel = ", ".join(f"{f} Ø {sum(v) / len(v):.1f}" for f, v in werte.items())
        ausgabe(f"Szenario-Karten OK: {len(k['karten'])} Karten, {len(quellen)} Quellen ({mittel}).")
    return not fehler


def verstaendlichkeit() -> dict:
    """Mittelwerte für die Über-Seite."""
    inh = get_inhalte()
    return {f: round(sum(wstf(getattr(k, f)) for k in inh.karten) / len(inh.karten), 1) for f in WSTF_ZIEL}
