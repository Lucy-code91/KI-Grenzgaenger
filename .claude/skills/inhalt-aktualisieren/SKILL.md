---
name: inhalt-aktualisieren
description: Prüft den gesamten Inhalt der Website KI-Grenzgänger auf Aktualität und erweitert ihn wo nötig – Szenario-Karten «Darf ich das?», Quellen, Rechts-Radar, EU AI Act, Wissen/Absichern/Branchen, Zahlen und Studien, Glossar, Mythen, Tool-Verzeichnis, Leistungsstufen der Modelle, Marktanalyse und fest eingebaute Stand-Angaben. Verwenden, wenn der Nutzer «den Inhalt aktualisieren», «alles auf den neusten Stand bringen», «Aktualitätsprüfung» o. ä. verlangt. Für Änderungen nur an einzelnen Tools genügt der Skill ki-daten-aktualisieren.
---

# Gesamten Inhalt aktualisieren

Ziel: Jede Aussage der Website stimmt am heutigen Tag, ist mit einer aktuellen Quelle belegt und deckt die
Fragen ab, die Betriebe in der Schweiz heute zu KI stellen. **Prüfen und erweitern**: nicht nur Veraltetes korrigieren,
sondern auch Neues aufnehmen (neue Rechtslage, neue Tools, neue typische Fragen, neue Begriffe, neue Zahlen).

Die Seite ist statisch; alle Inhalte stehen in `docs/` (plus wenige fest eingebaute Angaben in Templates/Code).
Bauen und prüfen: `.venv\Scripts\python datencheck.py --fix` und `.venv\Scripts\python build.py`.

## Inhaltslandkarte

| Bereich auf der Website | Datei / Stelle | Worauf achten |
| --- | --- | --- |
| Fragen «Darf ich das?» (49+ Karten) | `docs/szenario-karten.json` → `karten` | Ampel, Antwort, Warum, So geht's / Finger weg, Gesetzesartikel (`recht`), Quellen, Beispiel |
| Quellenverzeichnis | `docs/quellen.json` | URL lebt, Fassung aktuell, `datum`, `status` |
| Rechts-Radar / Was kommt | `wissen.json` → `zeitleiste` | Status `kommt`→`gilt`, `in_arbeit`→`beschlossen`, verschobene Fristen, neue Ereignisse |
| Was gilt / Rechtsgebiete | `wissen.json` → `rechtsgebiete`, `kernbotschaften` | Gesetzesänderungen, neue Leitfäden von EDÖB, FINMA, Kantonen |
| EU AI Act (Fragebaum) | `wissen.json` → `eu_ai_act` | Fristen, Digital Omnibus, Leitlinien der Kommission |
| Mythen, Glossar | `wissen.json` → `mythen`, `glossar` | Fakten noch richtig? Neue Fachbegriffe in neuen Texten → Glossar |
| Zahlen | `wissen.json` → `zahlen` | Neue Ausgaben der Studien (AXA/Sotomo, EY, BFS, BACS, KMU-Monitor) |
| Absichern: Starter-Plan, Richtlinie, Vorlagen, Merkblatt, Notfall, Fachperson | `wissen.json` → `starter_plan`, `richtlinie`, `vorlagen`, `merkblatt`, `notfall`, `anlaufstellen` | Meldewege, Fristen, Behördenadressen, Musterklauseln |
| Branchen (14) | `wissen.json` → `branchen` | Branchenaufsicht, Standesregeln, passende Karten |
| Daten-Helfer | `wissen.json` → `daten_helfer` | nur bei Rechtsänderung zu Datenkategorien |
| Startseite, Leitsatz, fünf Fragen | `wissen.json` → `leitsatz`, `fuenf_fragen`, `daten_stufen` | selten; nur wenn sich Grundsätzliches ändert |
| Neuigkeiten (Über uns, Startseite) | `wissen.json` → `neuigkeiten` | **bei jedem Update** einen Eintrag oben einfügen |
| Tool-Verzeichnis (116+ Tools) | `docs/ki_tools_verzeichnis.json` | → Skill **ki-daten-aktualisieren** befolgen (Datenformat, Ampel- und Leistungs-Logik) |
| Marktanalyse | `docs/Marktanalyse*.md` | Marktbewegungen, Jahr im Titel/Dateinamen |
| Fest eingebaute Angaben | `grenzgaenger/templates/grundlagen.html`, `_steckbrief.html`, `grenzgaenger/data.py` (Leistung), `README.md` | «Stand …», VISCHER-Tabellen-Datum, Modellnamen, Mengenangaben |

## Ablauf

### 1. Inventar erstellen

```
.venv\Scripts\python .claude\skills\inhalt-aktualisieren\inventar.py
git status --short
```

Das Skript ändert nichts. Es listet: Stand-Daten und überfällige Prüftermine, fällige Tools (> 45 Tage),
nicht geprüfte und alte Quellen, ungenutzte Quellen, welche Karten an welcher Quelle hängen, Radar-Einträge
mit vorbeigegangenem Datum, alte Studienzahlen, fest eingebaute «Stand …»-Angaben und falsche Mengenangaben
in Fliesstexten. Gibt es uncommittete Änderungen, diese nicht überschreiben – nur gezielt editieren.

Sagt der Nutzer nichts anderes, wird **alles** geprüft. Nennt er einen Schwerpunkt (z. B. «nur Recht»),
nur die passenden Pakete aus Schritt 2 durchführen.

### 2. Recherche in Themenpaketen (parallel)

Für jedes Paket einen Subagenten (`general-purpose`) starten, alle in **einer** Nachricht, damit sie
parallel laufen. Jeder Agent bekommt: den Auftrag, die relevanten Auszüge aus dem Inventar und den heutigen
Stand der betroffenen Inhalte (Titel/Kurztexte, Quellen-IDs mit URL). Agenten **recherchieren nur und
ändern keine Dateien**. Sie liefern pro Befund:

> Befund · was sich geändert hat (alt → neu) · Quelle (URL, Herausgeber, Publikationsdatum, selbst gelesen ja/nein) ·
> betroffene Inhalte (Karten-IDs, Q-IDs, Abschnitt in wissen.json, Tool-IDs) · Vorschlag · Sicherheit (hoch/mittel/tief)

Und zusätzlich eine Liste **Erweiterungen**: Neues, das auf der Seite noch fehlt.

| Paket | Inhalt der Recherche |
| --- | --- |
| A – Recht Schweiz | Bundesrat/BJ KI-Regulierung (Vernehmlassung KI-Gesetz, KI-Konvention Ratifikation), EDÖB (Leitfäden, Entscheide, Tätigkeitsbericht), DSG/DSV-Änderungen (Fedlex), Staatenliste und Swiss-US DPF, URG und KI, UWG, Arbeitsrecht, FINMA, BACS-Meldepflicht, privatim/kantonale Stellen, Standesregeln (Anwälte, Ärzte, Treuhand). |
| B – EU | AI Act: geltende und kommende Pflichten, Digital Omnibus / Verschiebungen, Leitlinien und Verhaltenskodizes der Kommission, KI-Konvention des Europarats, DSGVO-Entscheide zu KI mit Wirkung für CH-Firmen. |
| C – Tools und Anbieter | Gemäss Skill **ki-daten-aktualisieren**. Fällige Einträge aus dem Inventar (bei vielen: in Paketen à ca. 20 Tools nach Kategorie auf mehrere Agenten verteilen), Einträge mit vielen offenen Prüfpunkten, Übernahmen, neue Datenregionen, AVV-/Trainingsänderungen, neue VISCHER-Tabelle, neue relevante Anbieter (CH/EU zuerst). |
| D – Modelle und Leistung | Artificial Analysis Intelligence Index: neue Modellgenerationen, Schwellen Spitze/Stark/Basis; welche Modelle bei CH-/EU-Hostern neu verfügbar sind. |
| E – Zahlen und Studien | Neue Ausgaben der Studien in `zahlen` (AXA/Sotomo, EY, BFS, BACS-Halbjahresbericht, KMU-Monitor) und neue repräsentative Schweizer Erhebungen. |
| F – Praxis und neue Fragen | Was KMU aktuell beschäftigt: neue KI-Funktionen in verbreiteten Tools (Agenten, Browser, Telefon-KI, Meeting-Bots), Betrugsmaschen/Deepfakes, Vorfälle, Medienberichte, Fragen bei Verbänden. Ergebnis: Kandidaten für neue Karten, Mythen, Glossarbegriffe, Vorlagen und Notfall-Fälle. Zuvor alle bestehenden Kartentitel mitgeben, damit keine Doppelungen entstehen. |

Quellenhierarchie (auch für Agenten): **Gesetz/Behörde > EU-Amtsblatt/Kommission > Vertrag/AVV des Anbieters >
Anbieterdoku > Kanzlei/Fachpublikation > Verband/Studie > Medien**. Medienberichte nur als Hinweis, dann
die Primärquelle suchen. Unbelegtes nie übernehmen – lieber als offene Frage melden.

### 3. Abgleich und Änderungsliste

Befunde zusammenführen und **jeden Befund auf alle betroffenen Stellen abbilden** – eine geänderte Rechtslage
steht oft an mehreren Orten (Karte, Rechtsgebiet, Mythos, Branche, Radar, Glossar, Merkblatt, Richtlinie,
Marktanalyse). Dazu die Zuordnung «Quelle → Karten» aus dem Inventar nutzen und zusätzlich nach Stichworten
suchen (Grep über `docs/` und `grenzgaenger/templates/`).

Daraus eine Änderungsliste machen: *Korrekturen* (veraltet/falsch), *Aktualisierungen* (neues Datum, neue Fassung),
*Erweiterungen* (neue Karten, Quellen, Radar-Einträge, Tools, Begriffe). Widersprechen sich Quellen oder ist eine
Änderung rechtlich heikel (Ampel einer Karte wechselt, Aussage wird vom «Ja» zum «Nein»), den Nutzer kurz fragen
oder die Aussage vorsichtig formulieren und in der Zusammenfassung hervorheben.

### 4. Änderungen umsetzen

Einzelne Stellen mit dem Edit-Tool ändern. Viele Änderungen per Python-Skript im Scratchpad
(`json.load` → ändern → `json.dump(..., ensure_ascii=False, indent=1)` – **Einrückung der Datei beibehalten**:
`szenario-karten.json`, `wissen.json`, `quellen.json` nutzen 1 Leerzeichen, `ki_tools_verzeichnis.json` 2; danach
mit `git diff --stat` prüfen, dass nur gewollte Zeilen geändert wurden).

**Szenario-Karten** (`szenario-karten.json`)
- `id` und `slug` bestehender Karten **nie ändern** (geteilte Links). Neue Karte: nächste freie ID in der passenden
  Buchstabenreihe, alle Pflichtfelder (siehe `PFLICHT` in `grenzgaenger/karten.py`), `kategorie`, `datenklassen`,
  `branchen` aus der `taxonomie`, `weiter` = `tool|richtlinie|notfall|fachperson|eu-ai-act|vorlage:<id>`.
- Zwei Fassungen pflegen: Fachfassung (`kurz`, `warum`, `recht`) und einfache Fassung (`kurz_einfach`,
  `warum_einfach`, `beispiel`). Einfache Sprache: höchstens 15 Wörter pro Satz, Alltagswort zuerst, «Sie»-Anrede,
  Wiener Sachtextformel ≤ 7 bzw. ≤ 9 (Build meldet Ausreisser). Beispiel mit Schweizer Alltagssituation.
- Keine Gedankenstriche ( – ) im Fliesstext (gilt für alle Texte der Website, auch Code und Vorlagen): Punkt,
  Komma oder Doppelpunkt verwenden. Nur bei Bereichen wie «2025–2026» erlaubt.
- Zielgruppe: Betriebe jeder Grösse, Selbständige, Vereine und Mitarbeitende. «KMU» nur, wo es sachlich stimmt
  (Studien, EU-Erleichterungen). Was für wen gilt, steht in `wissen.json` → `fuer_wen` (Seite `/fuer-wen/`);
  dort braucht jeder Eintrag eine eindeutige `id` (Sprungmarke, nie ändern).
- `stichworte` so wählen, wie Leute fragen (Produktnamen, Umgangssprache). Für neue Karten 1–2 Fälle in
  `tests/suchtest.js` ergänzen, damit die Suche sie findet.
- Ändert sich eine Ampel: Branchen-, Fünf-Fragen-, Top- und EU-AI-Act-Verweise auf die Karte gegenlesen.

**Quellen** (`quellen.json`)
- Felder: `titel`, `herausgeber`, `datum` (Publikationsdatum der Quelle, nicht Abrufdatum), `typ` (aus `meta.typen`),
  `status` (`geprueft` = heute aufgerufen und gelesen; `index` = nur im Suchindex gesehen; `js` = Adresse stimmt,
  Inhalt lädt nur mit JavaScript), `url`.
- Q-IDs **nie umnummerieren oder neu vergeben**; neue Quelle = nächste freie Nummer. Neue Fassung derselben Quelle
  (z. B. aktualisierter EDÖB-Leitfaden) → bestehenden Eintrag nachführen. Ungenutzte Quellen melden, nicht löschen,
  ausser der Nutzer will es.
- Tote Links ersetzen (Archiv/neue Adresse der Behörde suchen), nie einfach entfernen.

**Wissen** (`wissen.json`)
- Zeitleiste: Felder `datum`, `titel`, `text`, `spur` (`ch|eu|int`), `status` (`gilt|beschlossen|in_arbeit|kommt`),
  `quelle`. Eingetretene Ereignisse auf `gilt`/`beschlossen` setzen, verschobene Fristen umdatieren (Text anpassen),
  neue Ereignisse einfügen. Kurz und in einfacher Sprache.
- Zahlen: Wert, `basis` (Herausgeber, Stichprobe, Erhebungszeitpunkt) und Quelle immer zusammen ändern.
- Glossar: Neue Fachbegriffe, die in neuen Texten vorkommen, aufnehmen (`muster` = Schreibweisen, die im Text
  als Tooltip markiert werden).
- `neuigkeiten`: oben einen Eintrag mit heutigem Datum einfügen, der in einem Satz sagt, was neu ist
  (für Leser, nicht technisch). Die Liste kurz halten (die letzten ~5).

**Tool-Verzeichnis** → Skill `.claude/skills/ki-daten-aktualisieren/SKILL.md` lesen und befolgen.
Neue Modellgenerationen → Leistungs-Logik dort, `grenzgaenger/data.py` (Kommentar «Stand …») und Abschnitt
«Wie wir die Leistung einschätzen» in `grenzgaenger/templates/grundlagen.html` nachführen.

**Marktanalyse**: Aussagen zu Marktbewegungen und «Stand …» aktualisieren; neue Tools mit `[Name](tool:<id>)`
verlinken. Im neuen Jahr eine neue Datei mit neuem Jahr im Namen anlegen (alphabetisch neuste gewinnt) und die
alte entfernen.

**Fest eingebaute Angaben**: die Fundstellen aus Inventar-Abschnitt 7 und 8 nachführen (z. B. Datum der
VISCHER-Tabelle in `grundlagen.html` und `_steckbrief.html`, «über 100 KI-Tools» im README).

### 5. Stand-Daten setzen

Nur setzen, was tatsächlich geprüft wurde:
- `meta.stand` in `szenario-karten.json`, `wissen.json`, `quellen.json` = heute; `meta.naechste_pruefung` in
  Karten und Wissen = heute + ca. 6 Wochen. `meta.hinweis` der Karten («Alle Quellen am … aufgerufen») nur
  anpassen, wenn wirklich alle Quellen aufgerufen wurden.
- Tool-Einträge: `stand` je geprüftem Eintrag, `meta.stand` bei grösserem Update (siehe ki-daten-aktualisieren).

### 6. Prüfen

```
.venv\Scripts\python datencheck.py --fix
.venv\Scripts\python build.py
.venv\Scripts\python .claude\skills\inhalt-aktualisieren\inventar.py
```

`build.py` führt auch den Suchtest aus (wenn Node installiert ist). FEHLER beheben; Warnungen und
Verständlichkeits-Hinweise zu neuen oder geänderten Texten beheben, ältere melden. Das Inventar danach erneut
laufen lassen: Es sollten keine überfälligen Punkte mehr übrig sein, die bearbeitet wurden.
Bei grösseren Änderungen die betroffenen Seiten lokal ansehen (`build.py --serve`, http://127.0.0.1:8000).

### 7. Zusammenfassen

Kurz, gegliedert nach Bereich:
- **Geändert**: was, wo (Karten-IDs, Q-IDs, Abschnitte, Tool-IDs), alt → neu – Ampelwechsel immer ausdrücklich.
- **Neu**: neue Karten, Quellen, Radar-Einträge, Tools, Begriffe.
- **Offen**: Befunde mit tiefer Sicherheit, nicht erreichbare Quellen, Fragen an den Nutzer.
- Nächster Prüftermin.

Nicht committen oder pushen, ausser der Nutzer verlangt es (ein Push auf `main` veröffentlicht die Seite).
