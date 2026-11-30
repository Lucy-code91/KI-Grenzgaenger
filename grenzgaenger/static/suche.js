// Fragen-Suche: versteht auch ganze Fragen («Darf ich Bewerbungen mit ChatGPT sortieren?»).
// Läuft vollständig im Browser – die Eingabe verlässt das Gerät nicht. Ohne DOM, damit sie auch unter Node
// getestet werden kann (tests/suchtest.js, läuft bei jedem Build).
//
// Ablauf: Eingabe vereinheitlichen (Kleinschrift, Umlaute, Satzzeichen) → Füllwörter weglassen → Wortstamm
// bilden → zusammengesetzte Wörter zerlegen («Datenpanne» → Daten + Panne) → Synonyme ergänzen → jede Frage
// bekommt Punkte je Suchwort (Titel und Stichworte zählen mehr als der Fliesstext, seltene Wörter mehr als
// häufige, Produktnamen weniger). Es müssen nicht alle Wörter passen.
(function (root) {
  "use strict";

  // Wörter, die in fast jeder Frage stehen und nichts über das Thema sagen
  const FUELLWOERTER = new Set((
    "darf darfst duerfen durfen dürfen ich wir man du sie er es ihr mein meine meinen meinem meiner meines unser unsere " +
    "unseren unserem unserer dein deine kann kannst koennen konnen können muss musst muessen mussen müssen soll sollen " +
    "sollte sollten wuerde wurde würde ist sind war bin bist sein seine das der die den dem des dies diese dieser diesen " +
    "ein eine einen einem einer eines und oder aber mit ohne von vom zu zum zur in im ins an am auf aus fuer fur für bei " +
    "als wie was wer wo wann warum wieso weshalb welche welcher welches ob dass wenn auch noch so nicht kein keine nur " +
    "erlaubt erlauben erlaubnis okay ok lassen laesst lasst läßt gibt geht gehen mal bitte eigentlich einfach etwas " +
    "alles hier da dann schon ja nein jetzt sich leute inhalt inhalte sache sachen ding dinge frage fragen thema themen betrieb geschaeft firma unternehmen arbeit kmu mir mich uns euch ihm ihn ihnen ki ai kuenstliche kunstliche " +
    "künstliche intelligenz tool tools legal zulaessig zulassig zulässig rechtlich problem problematisch machen mache tun haben habe hat " +
    "werden wird stellen benutzen nutzen verwenden einsetzen anwenden brauchen the a is " +
    "can i my with to of for"
  ).split(" ").map(falten));

  // Begriffe, die dasselbe meinen. Ein Suchwort, das zu einem Eintrag passt, sucht auch nach allen anderen.
  // Die Fragen nennen «ChatGPT» stellvertretend für alle Assistenten: Produktnamen finden diese Fragen,
  // zählen aber nur halb – sonst stünde bei «Vertrag mit ChatGPT prüfen» jede ChatGPT-Frage vor der Vertragsfrage.
  const KI_PRODUKTE = ["chatgpt", "claude", "gemini", "copilot", "mistral", "perplexity", "deepseek", "grok", "llama",
    "openai", "anthropic", "sprachmodell", "llm"];
  const SYNONYME = [
    KI_PRODUKTE,
    ["foto", "bild", "fotografie", "grafik", "illustration"],

    ["meeting", "sitzung", "besprechung", "zoom", "videokonferenz", "webex"],
    // Aufnehmen und Mitschreiben gehören im KI-Alltag zusammen: Die Tools nehmen auf und schreiben mit
    ["aufnehmen", "aufnahme", "aufzeichnen", "aufzeichnung", "mitschneiden", "mitschnitt", "transkript",
      "transkribieren", "transkription", "protokoll", "protokollieren", "mitschreiben", "notizen"],
    ["sortieren", "vorsortieren", "aussortieren", "filtern", "auswaehlen", "selektieren", "auswahl", "triage"],
    ["bewerbung", "bewerber", "bewerberin", "kandidat", "kandidatin", "lebenslauf", "dossier", "recruiting",
      "rekrutierung", "rekrutieren"],
    ["uebersetzen", "uebersetzung", "deepl", "translate"],
    ["patient", "patientin", "gesundheit", "gesundheitsdaten", "medizinisch", "krank", "krankheit", "diagnose",
      "roentgen", "roentgenbild", "befund", "patientenakte", "krankengeschichte", "patientendossier"],
    ["kunde", "kundin", "kundendaten", "klient", "klientin", "kundschaft"],
    ["lohn", "gehalt", "salaer", "lohnabrechnung", "lohnbuchhaltung"],
    ["mitarbeitende", "mitarbeiter", "mitarbeiterin", "angestellte", "personal", "belegschaft", "lehrling",
      "lernende", "praktikant", "praktikantin"],
    ["ueberwachen", "ueberwachung", "kontrolle", "kontrollieren", "tracking", "monitoring"],
    ["offerte", "angebot", "kostenvoranschlag"],
    ["website", "webseite", "homepage", "internetseite", "onlineshop", "webshop", "shop", "eshop"],
    ["business", "enterprise", "firmenkonto", "firmenlizenz", "firmenversion", "geschaeftskonto"],
    ["ideen", "idee", "brainstorming", "slogan", "claim", "namensfindung", "kreativ"],
    ["person", "promi", "prominente", "beruehmtheit", "star", "influencer"],
    ["telefonassistent", "voicebot", "anrufbeantworter", "telefonbot", "sprachassistent"],
    ["mail", "email", "e-mail", "nachricht"],
    ["gratis", "kostenlos", "free", "gratisversion"],
    ["hochladen", "upload", "eingeben", "kopieren", "einfuegen", "reinkopieren"],
    ["telefon", "telefonat", "anruf", "anrufen", "telefonieren"],
    ["kamera", "videoueberwachung", "ueberwachungskamera"],
    ["buchhaltung", "treuhand", "beleg", "belege", "steuern", "steuererklaerung"],
    ["schreiben", "verfassen", "formulieren", "entwerfen", "texten"],
    ["zusammenfassen", "zusammenfassung", "kuerzen"],
    ["code", "programmieren", "programm", "skript", "excel", "makro"],
    ["deepfake", "faelschung", "klon", "klonen"],
    ["betrug", "phishing", "betrueger", "abzocke"],
    ["chatbot", "bot", "kundendienst", "kundenservice", "support", "service"],
    ["kredit", "kreditwuerdigkeit", "bonitaet", "scoring", "zahlungsfaehigkeit", "betreibung"],
    ["panne", "datenpanne", "datenleck", "leck", "vorfall", "versehen"],
    ["bewertung", "bewertungen", "rezension", "review", "testimonial"],
    ["newsletter", "werbemail", "massenmail", "sms"],
    ["training", "trainieren", "finetuning", "fine-tuning", "anlernen"],
    ["urheberrecht", "copyright", "lizenz"],
    ["kennzeichnen", "kennzeichnung", "deklarieren", "offenlegen", "angeben", "hinweisen", "vermerken"],
    ["vertrag", "vertraege", "vertragsentwurf"],
    ["anwalt", "anwaeltin", "kanzlei", "notar", "mandat", "mandant"],
    ["miete", "mieter", "wohnung", "vermietung", "immobilie"],
    ["schule", "pruefung", "noten", "kurs", "lehrperson"],
    ["arzt", "aerztin", "praxis", "spital", "klinik", "sprechstunde", "konsultation"],
    ["pflege", "heim", "spitex", "altersheim", "pflegeheim"],
  ];

  // Längere Endungen zuerst; der Stamm behält mindestens 4 Buchstaben
  const ENDUNGEN = ["ierungen", "ierung", "ungen", "innen", "ieren", "ung", "ern", "en", "er", "es", "em", "e", "n", "s"];
  const GEWICHT = { titel: 1, stich: 0.9, text: 0.45 };

  // Umlaute fallen auf den Grundvokal: so passen «Läufe»/«Lauf» und «Verträge»/«Vertrag», und wer «ue» tippt,
  // landet gleich wie mit «ü». Index und Eingabe werden identisch gefaltet.
  function falten(w) {
    return w.toLowerCase().replace(/ß/g, "ss").replace(/[éèê]/g, "e").replace(/[àâ]/g, "a")
      .replace(/ä|ae/g, "a").replace(/ö|oe/g, "o").replace(/ü|ue/g, "u");
  }
  function stamm(w) {
    if (w.endsWith("nis")) return w;                               // «Geheimnis» bleibt ganz
    if (w.endsWith("nisse") || w.endsWith("nissen")) return w.replace(/se(n)?$/, "");
    for (const e of ENDUNGEN) if (w.length - e.length >= 4 && w.endsWith(e)) return w.slice(0, -e.length);
    return w;
  }
  // Text → Liste von {roh, st}; Bindestriche trennen («E-Mail», «KI-Tool»), Füllwörter fallen weg
  function woerter(text) {
    const aus = [];
    for (const roh of falten(text || "").split(/[^a-z0-9]+/)) {
      if (roh.length < 2 || FUELLWOERTER.has(roh)) continue;
      aus.push({ roh, st: stamm(roh) });
    }
    return aus;
  }

  const normal = (w) => stamm(falten(w).replace(/-/g, ""));
  const SYN = SYNONYME.map((g) => [...new Set(g.map(normal))]);
  const PRODUKT_STAEMME = new Set(KI_PRODUKTE.map(normal));

  // Wie gut passt ein Suchwort q auf ein Wort t der Frage? 0 = gar nicht.
  // Tippfehler nur mit tolerant=true: sonst wäre «Bewerbung» auch «Bewertung».
  function passt(q, t, tolerant) {
    if (q.st === t.st || q.roh === t.roh) return 1;
    if (q.st.length >= 4 && t.st.startsWith(q.st)) return 0.8;      // «kunde» → «kundendaten»
    if (q.st.length >= 4 && t.roh.includes(q.st)) return 0.6;       // «sortieren» → «vorsortieren»
    if (t.st.length >= 4 && q.roh.startsWith(t.st)) return 0.5;     // «lohnabrechnung» → «lohn»
    if (t.st.length >= 5 && q.st.endsWith(t.st)) return 0.5;        // «teamsmeeting» → «meeting»
    if (tolerant && q.roh.length >= 5 && Math.abs(q.st.length - t.st.length) <= 1 && tippfehler(q.st, t.st)) return 0.6;
    return 0;
  }
  // Genau ein Buchstabe falsch, zu viel, zu wenig oder zwei vertauscht
  function tippfehler(a, b) {
    if (a.length === b.length) {
      let i = 0;
      while (i < a.length && a[i] === b[i]) i++;
      if (i === a.length) return true;
      if (a.slice(i + 1) === b.slice(i + 1)) return true;
      return a[i] === b[i + 1] && a[i + 1] === b[i] && a.slice(i + 2) === b.slice(i + 2);
    }
    const [k, l] = a.length < b.length ? [a, b] : [b, a];
    let i = 0;
    while (i < k.length && k[i] === l[i]) i++;
    return k.slice(i) === l.slice(i + 1);
  }
  // Genaue Treffer in der Synonymliste gehen vor: «angeben» gehört zu «kennzeichnen», nicht zu «Angebot»
  function synonyme(q) {
    let gruppen = SYN.filter((g) => g.includes(q.st));
    if (!gruppen.length) {
      gruppen = SYN.filter((g) => g.some((s) => (s.length >= 4 && q.st.startsWith(s) && q.st.length - s.length <= 4)
        || (q.st.length >= 5 && s.startsWith(q.st))));
    }
    const alle = new Set(gruppen.flat());
    alle.delete(q.st);
    return [...alle].map((s) => ({ roh: s, st: s }));
  }

  // Zusammengesetztes Wort in bekannte Teile zerlegen: «jobinserat» → job + inserat, «datenpanne» → daten + panne.
  // Klappt das nicht ganz, wenigstens den längsten bekannten Anfang und den bekannten Schluss (ganz: false).
  function zerlegen(roh, bekannt) {
    const kennt = (t) => t.length >= 3 && (bekannt.has(t) || bekannt.has(stamm(t)));
    const fugen = (l) => [l, l.replace(/s$/, ""), l.replace(/en$/, ""), l.replace(/n$/, "")];
    let anfang = "", schluss = "";
    for (let i = 3; i <= roh.length - 3; i++) {
      const links = fugen(roh.slice(0, i)).find(kennt);
      const rechts = roh.slice(i);
      if (links && rechts.length >= 4 && kennt(rechts)) return { teile: [links, rechts], ganz: true };
      if (links && links.length >= 5 && links.length > anfang.length) anfang = links;
      if (!schluss && rechts.length >= 5 && kennt(rechts)) schluss = rechts;
    }
    return { teile: [schluss, anfang].filter(Boolean), ganz: false };
  }

  // Eingabe → Suchbegriffe {roh, st, gew}
  function begriffe(eingabe, bekannt) {
    const aus = [];
    const dazu = (w, gew) => {
      const da = aus.find((b) => b.st === w.st);
      if (da) da.gew = Math.max(da.gew, gew); else aus.push({ ...w, gew });
    };
    for (const w of woerter(eingabe)) {
      const gew = PRODUKT_STAEMME.has(w.st) ? 0.5 : 1;
      if (bekannt.has(w.st) || w.roh.length < 7) { dazu(w, gew); continue; }
      const { teile, ganz } = zerlegen(w.roh, bekannt);
      if (!ganz) dazu(w, gew);
      for (const x of teile) dazu({ roh: x, st: stamm(x) }, gew * (ganz ? 0.9 : 0.8));
    }
    return aus;
  }

  // karten: [{id, titel, stichworte: [..], text}] → Index für suchen()
  function index(karten) {
    const vokabel = new Map();   // Wort → {wort, karten: Map(nr → bestes Feldgewicht)}
    karten.forEach((k, nr) => {
      const felder = { titel: k.titel, stich: (k.stichworte || []).join(" "), text: k.text };
      for (const [feld, inhalt] of Object.entries(felder)) {
        for (const w of woerter(inhalt)) {
          let v = vokabel.get(w.roh);
          if (!v) vokabel.set(w.roh, (v = { wort: w, karten: new Map() }));
          v.karten.set(nr, Math.max(v.karten.get(nr) || 0, GEWICHT[feld]));
        }
      }
    });
    const bekannt = new Set([...vokabel.values()].map((v) => v.wort.st).concat(SYN.flat()));
    return { karten, vokabel: [...vokabel.values()], bekannt };
  }

  // → [{karte, punkte}] absteigend; leer, wenn die Eingabe nur aus Füllwörtern besteht
  function suchen(idx, eingabe) {
    const liste = begriffe(eingabe, idx.bekannt);
    if (!liste.length) return [];
    const n = idx.karten.length;
    const punkte = new Float64Array(n);
    const gefunden = new Float64Array(n);
    const gesamt = liste.reduce((a, q) => a + q.gew, 0);
    for (const q of liste) {
      const varianten = [[q, 1], ...synonyme(q).map((s) => [s, 0.7])];
      const best = new Float64Array(n);
      // Erst genau suchen; nur wenn das Wort nirgends vorkommt, Tippfehler zulassen
      for (const tolerant of [false, true]) {
        for (const v of idx.vokabel) {
          let g = 0;
          for (const [s, faktor] of varianten) g = Math.max(g, passt(s, v.wort, tolerant) * faktor);
          if (!g) continue;
          for (const [nr, feld] of v.karten) best[nr] = Math.max(best[nr], g * feld);
        }
        if (best.some((x) => x)) break;
      }
      // Seltene Wörter zählen mehr. Schwache Teiltreffer zählen nur anteilig, sonst drückt ein Wort, das
      // zufällig in vielen langen Wörtern steckt, das Gewicht des genauen Treffers.
      let df = 0;
      for (let i = 0; i < n; i++) df += best[i];
      if (!df) continue;
      const idf = Math.log(1 + n / df);
      for (let i = 0; i < n; i++) if (best[i]) { punkte[i] += best[i] * idf * q.gew; gefunden[i] += q.gew; }
    }
    const erg = [];
    for (let i = 0; i < n; i++) {
      if (!punkte[i]) continue;
      const abdeckung = gefunden[i] / gesamt;
      erg.push({ karte: idx.karten[i], punkte: punkte[i] * (0.5 + 0.5 * abdeckung) });
    }
    erg.sort((a, b) => b.punkte - a.punkte);
    // Nur zeigen, was mit dem besten Treffer mithalten kann
    const schwelle = erg.length ? erg[0].punkte * 0.3 : 0;
    return erg.filter((e) => e.punkte >= schwelle);
  }

  const api = { index, suchen, woerter, falten, stamm, begriffe };
  root.Suche = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof window !== "undefined" ? window : globalThis);
