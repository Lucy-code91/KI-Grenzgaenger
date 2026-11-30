"""Aktualitäts-Inventar für den Skill «inhalt-aktualisieren».

Liest alle Inhaltsquellen der Website und listet, was wahrscheinlich veraltet ist oder geprüft werden muss.
Ändert nichts.

    .venv\\Scripts\\python .claude\\skills\\inhalt-aktualisieren\\inventar.py
    .venv\\Scripts\\python .claude\\skills\\inhalt-aktualisieren\\inventar.py --tage 30 --heute 2027-01-15
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DOCS = ROOT / "docs"
MONATE = "Januar|Februar|März|April|Mai|Juni|Juli|August|September|Oktober|November|Dezember"
STAND_RX = re.compile(rf"(Stand[^<>\"\n]{{0,40}}?(\d{{1,2}}\.\s?\d{{1,2}}\.\s?20\d\d|({MONATE})\s20\d\d|20\d\d))")


def laden(name):
    return json.loads((DOCS / name).read_text(encoding="utf-8"))


def d(s):
    try:
        return date.fromisoformat(str(s)[:10])
    except ValueError:
        return None


def titel(t):
    print(f"\n## {t}")


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--tage", type=int, default=45, help="Tool-Einträge älter als so viele Tage gelten als fällig")
    ap.add_argument("--heute", default=date.today().isoformat())
    a = ap.parse_args()
    heute = date.fromisoformat(a.heute)

    v = laden("ki_tools_verzeichnis.json")
    k = laden("szenario-karten.json")
    q = laden("quellen.json")
    w = laden("wissen.json")
    quellen = q["quellen"]

    print(f"# Aktualitäts-Inventar (heute {heute})")

    # 1. Stand-Daten ---------------------------------------------------------
    titel("1. Stand-Daten der Inhaltsdateien")
    for name, meta in [("ki_tools_verzeichnis.json", v["meta"]), ("szenario-karten.json", k["meta"]),
                       ("quellen.json", q["meta"]), ("wissen.json", w["meta"])]:
        st = d(meta.get("stand"))
        np = d(meta.get("naechste_pruefung")) if meta.get("naechste_pruefung") else None
        zus = f", nächste Prüfung {np}" + (" ← ÜBERFÄLLIG" if np and np <= heute else "") if np else ""
        print(f"- {name}: Stand {st} ({(heute - st).days} Tage){zus}")
    ma = sorted(DOCS.glob("Marktanalyse*.md"))
    if ma:
        jahr = re.search(r"20\d\d", ma[-1].name)
        hinweis = " ← Jahr im Dateinamen ist nicht das aktuelle" if jahr and int(jahr.group()) != heute.year else ""
        print(f"- Marktanalyse: {ma[-1].name}{hinweis}")

    # 2. Tool-Verzeichnis -----------------------------------------------------
    titel(f"2. Tool-Verzeichnis ({len(v['eintraege'])} Einträge) – Stand älter als {a.tage} Tage")
    faellig = sorted((e for e in v["eintraege"] if (heute - d(e["stand"])).days > a.tage), key=lambda e: e["stand"])
    nach_kat = defaultdict(list)
    for e in faellig:
        nach_kat[e.get("kategorie", "?")].append(f"{e['id']} ({e['stand']}, {e.get('anzahl_pruefpunkte', 0)} offen)")
    print(f"{len(faellig)} fällig.")
    for kat, ids in sorted(nach_kat.items(), key=lambda x: -len(x[1])):
        print(f"- {kat} ({len(ids)}): " + "; ".join(ids))
    viel = sorted(v["eintraege"], key=lambda e: -e.get("anzahl_pruefpunkte", 0))[:10]
    print("Meiste offene Prüfpunkte: " + ", ".join(f"{e['id']} ({e['anzahl_pruefpunkte']})" for e in viel))

    # 3. Quellen --------------------------------------------------------------
    roh = json.dumps(k, ensure_ascii=False) + json.dumps(w, ensure_ascii=False)
    verwendet = defaultdict(list)
    for karte in k["karten"]:
        for qid in set(karte["quellen"] + [r["quelle"] for r in karte.get("recht", [])]):
            verwendet[qid].append(karte["id"])
    titel(f"3. Quellen ({len(quellen)})")
    unsicher = {qid: x for qid, x in quellen.items() if x.get("status") != "geprueft"}
    print(f"Nicht vollständig geprüft (status ≠ geprueft): {len(unsicher)}")
    for qid, x in unsicher.items():
        print(f"- {qid} [{x['status']}] {x['titel']} – {x['url']}")
    alt = [(qid, x) for qid, x in quellen.items() if d(x.get("datum")) and (heute - d(x["datum"])).days > 365]
    print(f"Publikationsdatum älter als 1 Jahr (neuere Fassung? Gesetzesänderung?): {len(alt)}")
    for qid, x in sorted(alt, key=lambda t: t[1]["datum"]):
        print(f"- {qid} ({x['datum']}, {x['typ']}) {x['titel']}")
    ungenutzt = [qid for qid in quellen if not re.search(rf'"{re.escape(qid)}"', roh)]
    if ungenutzt:
        print("Nirgends verwendet: " + ", ".join(ungenutzt))
    print("Quelle → Karten (für Folgeänderungen): " + "; ".join(
        f"{qid}: {','.join(sorted(ks))}" for qid, ks in sorted(verwendet.items())))

    # 4. Zeitleiste / Rechts-Radar -------------------------------------------
    titel("4. Rechts-Radar (wissen.json → zeitleiste)")
    for z in sorted(w["zeitleiste"], key=lambda z: z["datum"]):
        zd = d(z["datum"])
        marke = ""
        if zd <= heute and z["status"] in ("kommt", "in_arbeit"):
            marke = "← DATUM VORBEI, Status prüfen (eingetreten? verschoben?)"
        elif zd > heute and (zd - heute).days <= 120:
            marke = "← steht bald an – eingetreten, verschoben, geändert?"
        elif z["status"] in ("in_arbeit", "beschlossen"):
            marke = "← laufendes Geschäft, Stand prüfen"
        if marke:
            print(f"- {z['datum']} [{z['spur']}/{z['status']}] {z['titel']} {marke}")
    print(f"Jüngster Eintrag mit Status gilt/beschlossen: "
          f"{max(z['datum'] for z in w['zeitleiste'] if z['status'] in ('gilt', 'beschlossen'))}")

    # 5. Zahlen ---------------------------------------------------------------
    titel("5. Zahlen und Studien (wissen.json → zahlen)")
    for x in w["zahlen"]["kacheln"] + w["zahlen"]["grafiken"]:
        jahre = [int(j) for j in re.findall(r"20\d\d", x.get("basis", ""))]
        marke = " ← älter als Vorjahr, neue Ausgabe?" if jahre and max(jahre) < heute.year else ""
        print(f"- {x.get('wert') or x.get('titel')}: {x.get('basis')} ({x['quelle']}){marke}")

    # 6. Neuigkeiten ----------------------------------------------------------
    titel("6. Neuigkeiten (Über-uns-Seite, Startseite)")
    n = w["neuigkeiten"][0]
    print(f"Neuester Eintrag: {n['datum']} – {n['text'][:90]}…")

    # 7. Fest eingebaute Angaben ---------------------------------------------
    titel("7. Fest eingebaute Stand-Angaben in Templates, Code und Marktanalyse")
    dateien = list((ROOT / "grenzgaenger" / "templates").glob("*.html")) + list((ROOT / "grenzgaenger").glob("*.py")) + ma
    for f in dateien:
        for nr, zeile in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            for m in STAND_RX.finditer(zeile):
                print(f"- {f.relative_to(ROOT).as_posix()}:{nr}: …{m.group(1)}…")

    # 8. Zahlen in Fliesstexten ----------------------------------------------
    titel("8. Ausgeschriebene Zahlen in Fliesstexten (gegen echte Anzahl prüfen)")
    soll = {"Fragen": len(k["karten"]), "Alltagsfragen": len(k["karten"]), "Branchen": len(w["branchen"]),
            "Tools": len(v["eintraege"]), "KI-Tools": len(v["eintraege"]), "Begriffe": len(w["glossar"]),
            "Mythen": len(w["mythen"]), "Quellen": len(quellen)}
    texte = [("README.md", (ROOT / "README.md").read_text(encoding="utf-8"))]
    texte += [(f.relative_to(ROOT).as_posix(), f.read_text(encoding="utf-8"))
              for f in (ROOT / "grenzgaenger" / "templates").glob("*.html")]
    texte += [("grenzgaenger/site.py", (ROOT / "grenzgaenger" / "site.py").read_text(encoding="utf-8"))]
    texte += [("wissen.json", json.dumps({x: w[x] for x in w if x != "neuigkeiten"}, ensure_ascii=False))]
    rx = re.compile(r"(?<![\d.'])(\d{2,3})\s+(?:[A-Za-zÄÖÜäöü«»„“\"-]+\s+){0,2}?(" + "|".join(soll) + r")\b")
    gemeldet = 0
    for name, t in texte:
        for m in rx.finditer(t):
            zahl, wort = int(m.group(1)), m.group(2)
            ungefaehr = re.search(r"(über|mehr als|rund|fast|knapp|bis zu)\s*$", t[max(0, m.start() - 12):m.start()])
            if zahl != soll[wort] and not (ungefaehr and zahl <= soll[wort]):
                print(f"- {name}: «{m.group(0)}» – tatsächlich {soll[wort]} {wort}")
                gemeldet += 1
    if not gemeldet:
        print("Keine Abweichung gefunden (nur grobe Suche; «über 100» u. ä. von Auge prüfen).")
    print("\nTatsächlich: " + ", ".join(f"{v_} {k_}" for k_, v_ in soll.items() if k_ not in ("Alltagsfragen", "KI-Tools")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
