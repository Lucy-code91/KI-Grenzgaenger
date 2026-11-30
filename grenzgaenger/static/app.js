// KI-Grenzgänger – statische Seite (GitHub Pages).
// Alle Seiten funktionieren ohne JavaScript. Das Skript ergänzt: Schublade, Filter (Verzeichnis und Fragen),
// Suchvorschläge, Glossar-Tooltips, das leichte Profil, den Starter-Plan-Fortschritt, den Richtlinien-Generator,
// den EU-Fragebaum sowie Drucken und Kopieren. Gespeichert wird nur im Browser (localStorage), nichts geht an Server.
document.documentElement.classList.add("js");

const ROOT = document.documentElement.dataset.root || "";
// Suche: Treffer im Produktnamen zählen am meisten, dann Anbieter, dann Kategorie, zuletzt der Rest
// (z.B. Modellliste). So stehen bei «claude» die Claude-Produkte vor Plattformen, die Claude nur anbieten.
const relevanz = (t, woerter) => {
  let p = 0;
  for (const w of woerter) {
    if (!t.such.includes(w) && !t.n.includes(w)) return -1;
    const wort = new RegExp("(^|[^a-z0-9äöüé])" + w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
    p += t.n.startsWith(w) ? 100 : wort.test(t.n) ? 80 : t.n.includes(w) ? 60
      : t.a.includes(w) ? 50 : t.k.includes(w) ? 20 : 5;
  }
  return p;
};
const suchwoerter = (q) => q.trim().toLowerCase().split(/\s+/).filter(Boolean);
// Fragen-Suche: die Engine steht in suche.js (ganze Fragen, Wortstämme, Synonyme, Tippfehler).
// Nennt jemand ein KI-Produkt, zeigt die Fragen-Seite zusätzlich den Weg ins Tool-Verzeichnis.
const PRODUKTE = ["chatgpt", "claude", "gemini", "copilot", "mistral", "perplexity", "deepseek", "grok", "llama",
  "openai", "anthropic"];
const istProduktname = (w) => PRODUKTE.some((s) => w.includes(s));
const AMPEL_MINI = { gruen: ["✓", "Ja"], gelb: ["!", "Ja, wenn …"], rot: ["✕", "Grundsätzlich nein"] };
const ampelMini = (a) => `<span class="ka ka-${a} ka-mini" title="${AMPEL_MINI[a][1]}"><i aria-hidden="true">${AMPEL_MINI[a][0]}</i><span class="sr">${AMPEL_MINI[a][1]}:</span></span>`;
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

document.addEventListener("DOMContentLoaded", () => {
  initSchublade();
  initDetails(document);
  initVerzeichnis();
  initSuche();
  initStartSuche();
  initZurueck();
  initMenu();
  initGlossar();
  initProfil();
  initFragen();
  initDrucken();
  initKopieren();
  initPlan();
  initGenerator();
  initEuBaum();
  initRadar();
  initBalken();
});

/* ---------- Speicher (nur im Browser) ---------- */
const speicher = {
  lesen(key, vorgabe) { try { return JSON.parse(localStorage.getItem(key)) ?? vorgabe; } catch (_) { return vorgabe; } },
  schreiben(key, wert) { try { localStorage.setItem(key, JSON.stringify(wert)); } catch (_) { /* privat-Modus */ } },
  loeschen(key) { try { localStorage.removeItem(key); } catch (_) { /* egal */ } },
};

/* ---------- Glossar-Tooltips ---------- */
function initGlossar() {
  let pop = null, aktiv = null;
  const zu = () => { if (pop) { pop.remove(); pop = null; } if (aktiv) { aktiv.setAttribute("aria-expanded", "false"); aktiv = null; } };
  document.querySelectorAll("button.gl").forEach((b) => { b.removeAttribute("title"); b.setAttribute("aria-expanded", "false"); });
  document.addEventListener("click", (e) => {
    const b = e.target.closest("button.gl");
    if (!b) { if (pop && !pop.contains(e.target)) zu(); return; }
    e.preventDefault();
    if (aktiv === b) { zu(); return; }
    zu();
    aktiv = b;
    b.setAttribute("aria-expanded", "true");
    pop = document.createElement("div");
    pop.className = "gl-pop";
    pop.setAttribute("role", "tooltip");
    pop.id = "gl-pop";
    pop.innerHTML = `<b>${esc(b.dataset.gl)}</b>${esc(b.dataset.erkl)}<br><a href="${ROOT}wissen/glossar/">Zum Glossar</a>`;
    b.setAttribute("aria-describedby", "gl-pop");
    document.body.appendChild(pop);
    const r = b.getBoundingClientRect();
    const breite = pop.offsetWidth;
    const links = Math.max(12, Math.min(window.scrollX + r.left, window.scrollX + document.documentElement.clientWidth - breite - 12));
    pop.style.left = links + "px";
    pop.style.top = (window.scrollY + r.bottom + 8) + "px";
  });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && aktiv) { const b = aktiv; zu(); b.focus(); } });
  window.addEventListener("resize", zu);
}

/* ---------- Leichtes Profil: Branche und Daten, nur im Browser ---------- */
const PROFIL_KEY = "kig-profil";
function profilLesen() { return speicher.lesen(PROFIL_KEY, {}); }
function initProfil() {
  const dialog = document.getElementById("profil-dialog");
  const band = document.querySelector("[data-profil-band]");
  const labels = (() => {
    const l = { branche: {}, daten: {} };
    if (dialog) {
      dialog.querySelectorAll('select[name="branche"] option').forEach((o) => (l.branche[o.value] = o.textContent));
      dialog.querySelectorAll('select[name="daten"] option').forEach((o) => (l.daten[o.value] = o.textContent));
    }
    return l;
  })();
  const text = (p) => [p.branche && labels.branche[p.branche], p.daten && labels.daten[p.daten]].filter(Boolean).join(" · ");

  const anzeigen = () => {
    const p = profilLesen();
    const t = text(p);
    if (band) {
      band.hidden = !t;
      band.querySelector("[data-profil-text]").textContent = t;
    }
    document.querySelectorAll("[data-profil-knopf]").forEach((el) => (el.textContent = t ? "Ihre Sicht ändern" : "Für meine Branche anpassen"));
    startListe(p, t);
  };
  const setzen = (p) => {
    const sauber = {};
    if (p.branche) sauber.branche = p.branche;
    if (p.daten) sauber.daten = p.daten;
    if (Object.keys(sauber).length) speicher.schreiben(PROFIL_KEY, sauber); else speicher.loeschen(PROFIL_KEY);
    anzeigen();
    document.dispatchEvent(new CustomEvent("profil"));
  };
  const oeffnen = () => {
    if (!dialog || typeof dialog.showModal !== "function") return;
    const p = profilLesen();
    dialog.querySelector('select[name="branche"]').value = p.branche || "";
    dialog.querySelector('select[name="daten"]').value = p.daten || "";
    dialog.showModal();
  };
  if (dialog) {
    dialog.addEventListener("close", () => {
      if (dialog.returnValue !== "speichern") return;
      setzen({ branche: dialog.querySelector('select[name="branche"]').value, daten: dialog.querySelector('select[name="daten"]').value });
    });
  }
  document.addEventListener("click", (e) => {
    const t = e.target.closest("[data-profil-oeffnen], [data-profil-aendern], [data-profil-loeschen], [data-profil-branche], [data-profil-daten]");
    if (!t) return;
    if (t.matches("[data-profil-loeschen]")) setzen({});
    else if (t.matches("[data-profil-branche]")) { setzen({ ...profilLesen(), branche: t.dataset.profilBranche }); bestaetigen(t); }
    else if (t.matches("[data-profil-daten]")) { setzen({ ...profilLesen(), daten: t.dataset.profilDaten }); bestaetigen(t); }
    else oeffnen();
  });
  const bestaetigen = (t) => { t.textContent = "✓ Gemerkt – oben können Sie es jederzeit ändern"; t.disabled = true; };
  anzeigen();
}

// Startseite: Fragen für die gewählte Branche/Daten zuerst
async function startListe(p, t) {
  const box = document.querySelector("[data-profil-liste]");
  if (!box) return;
  if (!t) { box.hidden = true; return; }
  let karten;
  try { karten = await (await fetch(ROOT + "karten.json")).json(); } catch (_) { return; }
  const rang = { rot: 0, gelb: 1, gruen: 2 };
  const passend = karten.filter((k) => (!p.branche || k.b.includes(p.branche)) && (!p.daten || k.d.includes(p.daten)));
  passend.sort((a, b) => (b.b.includes(p.branche) - a.b.includes(p.branche)) || (rang[a.a] - rang[b.a]));
  box.querySelector("[data-profil-liste-titel]").textContent = `Für Ihre Sicht: ${t}`;
  box.querySelector("[data-profil-ziel]").innerHTML = passend.slice(0, 5).map((k) =>
    `<li><a class="kzeile-link" href="${ROOT}${k.p}"><span class="ka ka-${k.a}"><i aria-hidden="true">${AMPEL_MINI[k.a][0]}</i>${AMPEL_MINI[k.a][1]}</span><span><span class="kt">${esc(k.t)}</span><span class="kk">${esc(k.k)}</span></span></a></li>`).join("");
  const q = new URLSearchParams();
  if (p.branche) q.set("branche", p.branche);
  if (p.daten) q.set("daten", p.daten);
  box.querySelector("[data-profil-link]").href = ROOT + "darf-ich/?" + q;
  box.hidden = !passend.length;
}

/* ---------- Fragen «Darf ich das?»: Suche und Filter im Browser ---------- */
function initFragen() {
  const form = document.getElementById("kfilter");
  if (!form) return;
  const zeilen = [...document.querySelectorAll("[data-gruppen] li.kz")];
  const gruppen = [...document.querySelectorAll("[data-gruppe]")];
  const top = document.querySelector("[data-top]");
  const kopf = document.querySelector("[data-treffer-kopf]");
  const keine = document.querySelector("[data-keine]");
  const profilHinweis = document.querySelector("[data-profil-filter]");
  const toolHinweis = document.querySelector("[data-tool-hinweis]");
  const gruppenBox = document.querySelector("[data-gruppen]");
  const rangliste = document.querySelector("[data-rangliste]");
  const beste = rangliste && rangliste.querySelector("[data-beste]");
  const weitere = rangliste && rangliste.querySelector("[data-weitere]");
  const weitereTitel = rangliste && rangliste.querySelector("[data-weitere-titel]");
  const AMPELN = ["gruen", "gelb", "rot"];
  // Jede Zeile merkt sich ihre Gruppe, damit sie nach einer Suche dorthin zurückkehrt
  zeilen.forEach((li, i) => { li._heim = li.parentElement; li._nr = i; });
  const idx = window.Suche && rangliste ? Suche.index(zeilen.map((li) => ({
    li, id: li.dataset.id, titel: li.querySelector(".kt").textContent, stichworte: (li.dataset.w || "").split("|"), text: li.dataset.s,
  }))) : null;
  let aufgeklappt = null;

  const ausParams = (p) => ({
    q: p.get("q") || "", branche: p.get("branche") || "", daten: p.get("daten") || "", kat: p.get("kat") || "",
    ampel: p.getAll("ampel").filter((a) => AMPELN.includes(a)), eu: p.get("eu") === "1",
  });
  const formular = (s) => {
    form.q.value = s.q; form.branche.value = s.branche; form.daten.value = s.daten; form.kat.value = s.kat;
    form.querySelectorAll('input[name="ampel"]').forEach((i) => (i.checked = s.ampel.includes(i.value)));
    form.eu.checked = s.eu;
  };
  const ausFormular = () => ausParams(new URLSearchParams(new FormData(form)));
  const aktiv = (s) => !!(s.q || s.branche || s.daten || s.kat || s.ampel.length || s.eu);

  let s = ausParams(new URLSearchParams(location.search));
  let ausProfil = false;
  if (!aktiv(s)) {
    const p = profilLesen();
    if (p.branche || p.daten) { s = { ...s, branche: p.branche || "", daten: p.daten || "" }; ausProfil = true; }
  }

  // aufklappen=true: beim Laden und nach Enter die beste Antwort gleich öffnen (beim Tippen nicht – das springt)
  const zeigen = (url = true, aufklappen = false) => {
    const woerter = suchwoerter(s.q);
    // Mit Engine: Rangliste nach Punkten; ohne (Skript fehlt): jedes Wort muss vorkommen
    // Nur Füllwörter («Darf ich?») sind keine Suche: dann bleibt alles sichtbar
    const treffer = idx && Suche.woerter(s.q).length ? Suche.suchen(idx, s.q) : null;
    const rang = treffer && treffer.length ? new Map(treffer.map((t, i) => [t.karte.li, i])) : null;
    const textOk = (li) => (treffer ? !!rang && rang.has(li) : idx || woerter.every((w) => li.dataset.s.includes(w)));
    let n = 0;
    zeilen.forEach((li) => {
      const d = li.dataset;
      const ok = (!s.branche || d.b.split(" ").some((b) => b === s.branche || b === "alle"))
        && (!s.daten || d.d.split(" ").includes(s.daten))
        && (!s.kat || d.kat === s.kat)
        && (!s.ampel.length || s.ampel.includes(d.a))
        && (!s.eu || d.eu === "1")
        && textOk(li);
      li.hidden = !ok;
      if (ok) n++;
    });
    if (rangliste) {
      const sichtbar = rang ? zeilen.filter((li) => !li.hidden).sort((a, b) => rang.get(a) - rang.get(b)) : [];
      if (sichtbar.length) {
        beste.replaceChildren(sichtbar[0]);
        weitere.replaceChildren(...sichtbar.slice(1));
        weitereTitel.hidden = sichtbar.length < 2;
      } else {
        // Zurück in die Gruppen, in der ursprünglichen Reihenfolge
        [...beste.children, ...weitere.children].sort((a, b) => a._nr - b._nr).forEach((li) => {
          const nach = [...li._heim.children].find((x) => x._nr > li._nr);
          li._heim.insertBefore(li, nach || null);
        });
      }
      rangliste.hidden = !sichtbar.length;
      gruppenBox.hidden = !!sichtbar.length;
      if (aufklappen || !sichtbar.length) {
        if (aufgeklappt) aufgeklappt.open = false;
        aufgeklappt = null;
        const d = sichtbar.length && sichtbar[0].querySelector("details");
        if (d && !d.open) { d.open = true; aufgeklappt = d; }
      }
    }
    // Branchenspezifische Fragen zuerst
    gruppen.forEach((g) => {
      const ul = g.querySelector("ul");
      const items = [...ul.children];
      items.sort((a, b) => {
        const sa = s.branche && a.dataset.b.split(" ").includes(s.branche) ? 0 : 1;
        const sb = s.branche && b.dataset.b.split(" ").includes(s.branche) ? 0 : 1;
        return sa - sb || items.indexOf(a) - items.indexOf(b);
      }).forEach((li) => ul.appendChild(li));
      const sichtbar = items.filter((li) => !li.hidden).length;
      g.hidden = !sichtbar;
      g.querySelector("[data-gruppe-n]").textContent = sichtbar;
    });
    const a = aktiv(s);
    if (top) top.hidden = a;
    kopf.hidden = !a;
    keine.hidden = n > 0;
    kopf.querySelector("[data-treffer]").textContent = `${n} ${n === 1 ? "Frage" : "Fragen"}`;
    profilHinweis.hidden = !ausProfil;
    if (toolHinweis) {
      const produkt = suchwoerter(s.q).find(istProduktname);
      toolHinweis.hidden = !produkt;
      if (produkt) {
        toolHinweis.querySelector("a").href = toolHinweis.dataset.ziel + "?q=" + encodeURIComponent(produkt);
        toolHinweis.querySelector("[data-produkt]").textContent = produkt.charAt(0).toUpperCase() + produkt.slice(1);
      }
    }
    if (url) {
      const p = new URLSearchParams();
      if (s.q) p.set("q", s.q);
      if (s.branche) p.set("branche", s.branche);
      if (s.daten) p.set("daten", s.daten);
      if (s.kat) p.set("kat", s.kat);
      s.ampel.forEach((x) => p.append("ampel", x));
      if (s.eu) p.set("eu", "1");
      history.replaceState(null, "", p.toString() ? "?" + p : location.pathname);
    }
  };

  formular(s);
  const mehr = form.querySelector("[data-mehr-filter]");
  if (mehr && (s.branche || s.daten || s.kat || s.eu)) mehr.open = true;
  zeigen(!ausProfil, true);
  form.addEventListener("change", (e) => { if (e.target === form.q) return; s = ausFormular(); ausProfil = false; zeigen(); });
  let timer;
  form.q.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(() => { s = ausFormular(); ausProfil = false; zeigen(); }, 120); });
  form.addEventListener("submit", (e) => { e.preventDefault(); s = ausFormular(); zeigen(true, true); });
  document.querySelectorAll("[data-zuruecksetzen]").forEach((a) => a.addEventListener("click", (e) => {
    e.preventDefault();
    s = ausParams(new URLSearchParams()); ausProfil = false; formular(s); zeigen();
  }));
  if (s.q || location.hash === "#suche") form.q.focus();
  // Eine einzelne Frage per Link aufklappen (#A1)
  const ziel = location.hash && document.querySelector(`li.kz[data-id="${CSS.escape(location.hash.slice(1))}"] details`);
  if (ziel) { ziel.open = true; ziel.scrollIntoView(); }
}

/* ---------- Drucken: vorher alles aufklappen ---------- */
function initDrucken() {
  let zu = [];
  window.addEventListener("beforeprint", () => {
    zu = [...document.querySelectorAll("details:not([open])")].filter((d) => !d.closest(".no-print"));
    zu.forEach((d) => (d.open = true));
  });
  window.addEventListener("afterprint", () => { zu.forEach((d) => (d.open = false)); zu = []; });
  document.addEventListener("click", (e) => { if (e.target.closest("[data-drucken]")) window.print(); });
}

/* ---------- Kopieren und Link teilen ---------- */
async function inZwischenablage(text) {
  try { await navigator.clipboard.writeText(text); return true; } catch (_) {
    const t = document.createElement("textarea");
    t.value = text; document.body.appendChild(t); t.select();
    const ok = document.execCommand("copy"); t.remove(); return ok;
  }
}
function quittieren(btn, text) {
  const alt = btn.innerHTML;
  btn.classList.add("ok");
  btn.textContent = text;
  setTimeout(() => { btn.innerHTML = alt; btn.classList.remove("ok"); }, 1800);
}
function initKopieren() {
  document.addEventListener("click", async (e) => {
    const k = e.target.closest("[data-kopieren]");
    if (k) {
      const quelle = document.querySelector(k.dataset.kopieren);
      if (quelle && await inZwischenablage(quelle.innerText)) quittieren(k, "✓ Kopiert");
      return;
    }
    const t = e.target.closest("[data-teilen]");
    if (t) {
      if (navigator.share && window.matchMedia("(max-width: 700px)").matches) {
        try { await navigator.share({ title: t.dataset.titel, url: location.href }); } catch (_) { /* abgebrochen */ }
      } else if (await inZwischenablage(location.href.split("#")[0])) quittieren(t, "✓ Link kopiert");
    }
    const alle = e.target.closest("[data-alle-auf]");
    if (alle) {
      const ds = [...document.querySelectorAll(alle.dataset.alleAuf)];
      const auf = !ds.every((d) => d.open);
      ds.forEach((d) => (d.open = auf));
      alle.textContent = auf ? "Alle zuklappen" : "Alle aufklappen";
    }
  });
}

/* ---------- Starter-Plan: Fortschritt im Browser ---------- */
function initPlan() {
  const plan = document.querySelector("[data-plan]");
  if (!plan) return;
  const KEY = "kig-plan";
  const status = document.querySelector("[data-plan-status]");
  const boxen = [...plan.querySelectorAll("[data-aufgabe]")];
  const erledigt = new Set(speicher.lesen(KEY, []));
  boxen.forEach((b) => (b.checked = erledigt.has(b.dataset.aufgabe)));
  const aktualisieren = () => {
    const schritte = [...plan.querySelectorAll("[data-schritt]")];
    let fertig = 0;
    schritte.forEach((li, i) => {
      const bs = [...li.querySelectorAll("[data-aufgabe]")];
      const ok = bs.length && bs.every((b) => b.checked);
      li.classList.toggle("erledigt", ok);
      if (ok) fertig++;
      const balken = status.querySelectorAll(".fortschritt i")[i];
      balken.className = ok ? (i === schritte.length - 1 ? "on letzt" : "on") : "";
    });
    const n = boxen.filter((b) => b.checked).length;
    status.querySelector("[data-plan-text]").textContent = fertig === schritte.length
      ? "Alle fünf Schritte erledigt. Prüfen Sie Ihre Regeln einmal im Jahr."
      : n ? `${fertig} von ${schritte.length} Schritten erledigt · ${n} von ${boxen.length} Aufgaben abgehakt (nur in diesem Browser gespeichert)`
        : "Noch nichts abgehakt. Ihr Fortschritt bleibt nur in diesem Browser.";
  };
  plan.addEventListener("change", (e) => {
    const b = e.target.closest("[data-aufgabe]");
    if (!b) return;
    if (b.checked) erledigt.add(b.dataset.aufgabe); else erledigt.delete(b.dataset.aufgabe);
    speicher.schreiben(KEY, [...erledigt]);
    aktualisieren();
  });
  aktualisieren();
}

/* ---------- KI-Richtlinie zusammenstellen ---------- */
function initGenerator() {
  const form = document.getElementById("gen-form");
  const datenEl = document.getElementById("richtlinie-daten");
  if (!form || !datenEl) return;
  const r = JSON.parse(datenEl.textContent);
  const ausgabe = document.getElementById("gen-text");
  const geheimFeld = document.querySelector("[data-geheimnis-feld]");
  const KEY = "kig-richtlinie";
  const gespeichert = speicher.lesen(KEY, null);
  if (gespeichert) {
    ["firma", "tools", "kontakt", "geheimnis_tool"].forEach((f) => { if (gespeichert[f]) form[f].value = gespeichert[f]; });
    form.querySelectorAll('input[name="modul"]').forEach((i) => (i.checked = (gespeichert.module || []).includes(i.value)));
  }
  const heute = new Date().toLocaleDateString("de-CH");
  let text = "";
  const bauen = () => {
    const f = (n, ersatz) => form[n].value.trim() || ersatz;
    const module = [...form.querySelectorAll('input[name="modul"]:checked')].map((i) => i.value);
    geheimFeld.hidden = !module.includes("geheimnis");
    const werte = { "{tools}": f("tools", "[Liste der Tools]"), "{kontakt}": f("kontakt", "[Ansprechperson]"),
      "{geheimnis_tool}": f("geheimnis_tool", "[Spezialtool]") };
    const abschnitte = r.abschnitte.filter((a) => (!a.modul || module.includes(a.modul)) && !(a.ohne && module.includes(a.ohne)));
    const kopf = `KI-Richtlinie der ${f("firma", "[Firma]")}  ·  Version 1 vom ${heute}`;
    const teile = abschnitte.map((a, i) => `${i + 1}. ${a.titel}\n${a.text.replace(/\{\w+\}/g, (m) => werte[m] ?? m)}`);
    text = [kopf, ...teile, "—\nErstellt mit dem KI-Grenzgänger (Muster ohne Gewähr, an den Betrieb anpassen)."].join("\n\n");
    ausgabe.textContent = text;
    speicher.schreiben(KEY, { firma: form.firma.value, tools: form.tools.value, kontakt: form.kontakt.value,
      geheimnis_tool: form.geheimnis_tool.value, module });
  };
  form.addEventListener("input", bauen);
  form.addEventListener("change", bauen);
  document.querySelector("[data-herunterladen]").addEventListener("click", () => {
    const blob = new Blob([text], { type: "text/plain;charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "KI-Richtlinie.txt";
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  });
  bauen();
}

/* ---------- Betrifft mich der EU AI Act? ---------- */
function initEuBaum() {
  const form = document.getElementById("eu-baum");
  if (!form) return;
  const ergebnis = form.querySelector("[data-eu-ergebnis]");
  const textEl = form.querySelector("[data-eu-text]");
  const neinText = form.querySelector("[data-eu-nein]").textContent;
  const fragen = [...form.querySelectorAll("[data-eu-ja]")];
  fragen.forEach((f) => (f.hidden = true));
  const auswerten = () => {
    const daten = new FormData(form);
    let beantwortet = 0;
    const ja = [], weiss = [];
    fragen.forEach((f) => {
      const id = f.dataset.euJa, v = daten.get(id);
      f.hidden = v !== "ja" && v !== "weiss";
      if (v) beantwortet++;
      if (v === "ja") ja.push(f); else if (v === "weiss") weiss.push(f);
    });
    if (beantwortet < fragen.length) { ergebnis.hidden = true; return; }
    ergebnis.hidden = false;
    if (!ja.length && !weiss.length) {
      textEl.innerHTML = `<p><span class="ka ka-gruen"><i aria-hidden="true">✓</i>Kaum betroffen</span></p><p>${esc(neinText)}</p>`;
    } else {
      const titel = ja.length ? `<span class="ka ka-gelb"><i aria-hidden="true">!</i>Sie sind betroffen</span>`
        : `<span class="ka ka-gelb"><i aria-hidden="true">?</i>Klären Sie das</span>`;
      textEl.innerHTML = `<p>${titel}</p><p>${ja.length ? `Bei ${ja.length} von ${fragen.length} Fragen gelten Pflichten. Die Hinweise stehen jeweils unter der Frage.` : ""}${weiss.length ? ` Bei ${weiss.length} ${weiss.length === 1 ? "Frage" : "Fragen"} sind Sie unsicher – klären Sie das mit Ihrem Team oder einer Fachperson.` : ""}</p><p><a href="${ROOT}absichern/fachperson/">Wann brauche ich eine Fachperson?</a></p>`;
    }
  };
  form.addEventListener("change", auswerten);
}

/* ---------- Rechts-Radar: nach Schweiz/EU filtern ---------- */
function initRadar() {
  const radar = document.querySelector("[data-radar]");
  if (!radar) return;
  document.querySelectorAll('input[name="spur"]').forEach((i) => i.addEventListener("change", () => {
    const v = i.value;
    radar.querySelectorAll("li").forEach((li) => {
      const s = li.dataset.spur;
      li.hidden = !(!v || s === "alle" || s === v || (v === "eu" && s === "int"));
    });
  }));
}

/* ---------- Balken füllen sich beim Scrollen ---------- */
function initBalken() {
  const listen = document.querySelectorAll("[data-balken]");
  if (!listen.length) return;
  if (!("IntersectionObserver" in window)) { listen.forEach((l) => l.classList.add("sichtbar")); return; }
  const io = new IntersectionObserver((eintraege) => eintraege.forEach((e) => {
    if (e.isIntersecting) { e.target.classList.add("sichtbar"); io.unobserve(e.target); }
  }), { threshold: 0.3 });
  listen.forEach((l) => io.observe(l));
}

/* ---------- Menü auf dem Handy ---------- */
function initMenu() {
  const btn = document.querySelector("[data-menu]");
  const nav = document.getElementById("hauptnav");
  if (!btn || !nav) return;
  const setzen = (auf) => {
    nav.classList.toggle("offen", auf);
    btn.setAttribute("aria-expanded", String(auf));
  };
  btn.addEventListener("click", (e) => { e.stopPropagation(); setzen(!nav.classList.contains("offen")); });

  // Unterseiten pro Kapitel: Pfeil-Knopf klappt das Panel auf (Desktop) bzw. das Akkordeon (Handy)
  const punkte = [...nav.querySelectorAll("[data-nav-punkt]")].filter((p) => p.querySelector("[data-nav-auf]"));
  const handy = window.matchMedia("(max-width: 860px)");
  const unter = (p, auf) => {
    p.classList.toggle("offen", auf);
    p.querySelector("[data-nav-auf]").setAttribute("aria-expanded", String(auf));
  };
  const alleZu = (ausser) => punkte.forEach((p) => { if (p !== ausser) unter(p, false); });
  punkte.forEach((p) => {
    const auf = p.querySelector("[data-nav-auf]");
    auf.addEventListener("click", (e) => {
      e.stopPropagation();
      const neu = !p.classList.contains("offen");
      if (!handy.matches) alleZu(p);
      unter(p, neu);
    });
    // Desktop: Panel schliesst, sobald der Fokus das Kapitel verlässt
    p.addEventListener("focusout", (e) => { if (!handy.matches && !p.contains(e.relatedTarget)) unter(p, false); });
    // … und sobald die Maus es verlässt (sonst bliebe ein angeklicktes Panel offen hängen)
    p.addEventListener("mouseleave", () => {
      if (handy.matches || !p.classList.contains("offen")) return;
      unter(p, false);
      if (p.contains(document.activeElement)) document.activeElement.blur();
    });
  });
  // Handy: das Kapitel der offenen Seite ist im Menü schon aufgeklappt
  const vorbereiten = () => {
    alleZu();
    if (handy.matches) { const hier = punkte.find((p) => p.classList.contains("ist-bereich")); if (hier) unter(hier, true); }
  };
  vorbereiten();
  handy.addEventListener("change", vorbereiten);

  document.addEventListener("click", (e) => {
    if (nav.contains(e.target)) return;
    setzen(false);
    if (!handy.matches) alleZu();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape") return;
    const offen = punkte.find((p) => p.classList.contains("offen"));
    if (offen && !handy.matches) { unter(offen, false); offen.querySelector("[data-nav-auf]").focus(); return; }
    if (nav.classList.contains("offen")) { setzen(false); btn.focus(); }
  });
}

/* ---------- Alle Details auf-/zuklappen ---------- */
function initDetails(root) {
  const btn = root.querySelector("[data-toggle-all]");
  if (!btn) return;
  const alle = [...root.querySelectorAll("details.acc")];
  btn.addEventListener("click", () => {
    const auf = !alle.every((d) => d.open);
    alle.forEach((d) => (d.open = auf));
    btn.textContent = auf ? "Alle zuklappen" : "Alle aufklappen";
  });
}

/* ---------- Steckbrief-Schublade ---------- */
function initSchublade() {
  const drawer = document.getElementById("drawer");
  if (!drawer) return;
  const scrim = document.getElementById("scrim");
  const body = document.getElementById("drawer-body");
  const link = document.getElementById("drawer-link");
  let zuletzt = null, aktiveZeile = null;

  const schliessen = () => {
    if (!drawer.classList.contains("on")) return;
    drawer.classList.remove("on");
    scrim.classList.remove("on");
    drawer.setAttribute("aria-hidden", "true");
    document.body.style.overflow = "";
    setTimeout(() => { scrim.hidden = true; }, 200);
    aktiveZeile && aktiveZeile.classList.remove("aktiv");
    zuletzt && zuletzt.focus();
  };

  const oeffnen = async (href, ausloeser) => {
    zuletzt = ausloeser;
    aktiveZeile && aktiveZeile.classList.remove("aktiv");
    aktiveZeile = ausloeser.classList.contains("vz-row") ? ausloeser : null;
    aktiveZeile && aktiveZeile.classList.add("aktiv");
    const seite = new URL(href, location.href);
    link.href = seite.href;
    body.innerHTML = '<p class="dr-laden">Steckbrief wird geladen …</p>';
    scrim.hidden = false;
    requestAnimationFrame(() => { scrim.classList.add("on"); drawer.classList.add("on"); });
    drawer.setAttribute("aria-hidden", "false");
    document.body.style.overflow = "hidden";
    try {
      // Zu jeder Steckbrief-Seite gibt es ein Fragment ohne Kopf und Fuss
      const r = await fetch(new URL("steckbrief.html", seite));
      if (!r.ok) throw new Error(r.status);
      body.innerHTML = await r.text();
      body.scrollTop = 0;
      initDetails(body);
      drawer.querySelector("[data-close]").focus();
    } catch (_) {
      location.href = seite.href; // Fallback: normale Seite
    }
  };

  document.addEventListener("click", (e) => {
    const a = e.target.closest("a[data-drawer]");
    if (!a || e.metaKey || e.ctrlKey || e.shiftKey || e.button !== 0) return;
    if (window.matchMedia("(max-width: 700px)").matches) return; // Handy: normale Seite
    e.preventDefault();
    oeffnen(a.getAttribute("href"), a);
  });
  drawer.querySelector("[data-close]").addEventListener("click", schliessen);
  scrim.addEventListener("click", schliessen);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") schliessen(); });
}

/* ---------- Verzeichnis: Filter, Zähler, Sortierung im Browser ---------- */
function initVerzeichnis() {
  const form = document.getElementById("filter");
  const tbl = document.getElementById("vz-tbl");
  const cfgEl = document.getElementById("vz-config");
  if (!form || !tbl || !cfgEl) return;
  const cfg = JSON.parse(cfgEl.textContent);
  const $ = (sel) => document.querySelector(sel);
  const $$ = (sel) => [...document.querySelectorAll(sel)];

  const tools = [...tbl.querySelectorAll(".vz-row")].map((el) => {
    const d = el.dataset;
    return {
      el, dh: d.dh, pd: d.pd, bg: d.bg, gruppe: d.gruppe, cloud: d.cloud, vischer: d.vischer === "1",
      rdh: +d.rDh, rpd: +d.rPd, rbg: +d.rBg, rgr: +d.rGr, pp: +d.pp, name: d.name, such: d.such, n: d.name, a: d.an, k: d.kt,
      funk: new Set(d.funk.split(" ").filter(Boolean)),
      l: { ch: d.lCh, eu: d.lEu, gl: d.lGl }, lCell: el.querySelector("[data-lst]"),
    };
  });
  const L = cfg.leistung;
  const lstIcon = (tbl.querySelector(".lst svg") || { outerHTML: "" }).outerHTML;
  // Leistung passend zum Datenort-Filter: nur Schweiz → CH-Variante, Schweiz/Europa → EU-Variante
  const variante = (s) => {
    if (!s.orte.length) return "gl";
    const keys = s.orte.flatMap((o) => cfg.orte[o]);
    if (keys.every((k) => k === "ch")) return "ch";
    if (keys.every((k) => k === "ch" || k === "eu")) return "eu";
    return "gl";
  };
  const total = tools.length;
  const FUNK = $$('input[name="funk"]').map((i) => i.value);
  const ARTEN = $$('input[name="art"]').map((i) => i.value);
  const GUT = new Set(["gruen", "gelb"]);
  const SORT_TEXT = { "": "Eignung (beste zuerst)", name: "Name", ort: "Datenort", leistung: "Leistung", pd: "Personendaten", bg: "Berufsgeheimnis" };

  const leer = () => ({ orte: [], sens: "", art: "", funk: [], cloud: false, vischer: false, q: "", sort: "" });

  const ausParams = (p) => ({
    orte: p.getAll("ort").filter((o) => o in cfg.orte),
    sens: ["pd", "bg"].includes(p.get("sens")) ? p.get("sens") : "",
    art: ARTEN.includes(p.get("art")) ? p.get("art") || "" : "",
    funk: p.getAll("funk").filter((f) => FUNK.includes(f)),
    cloud: p.get("cloud") === "1",
    vischer: p.get("vischer") === "1",
    q: p.get("q") || "",
    sort: p.get("sort") in SORT_TEXT ? p.get("sort") : "",
  });

  const passt = (t, s) => {
    if (s.orte.length && !s.orte.some((o) => cfg.orte[o].includes(t.dh))) return false;
    if (s.sens === "pd" && !GUT.has(t.pd)) return false;
    if (s.sens === "bg" && !GUT.has(t.bg)) return false;
    if (s.art && t.gruppe !== s.art) return false;
    if (s.funk.some((f) => !t.funk.has(f))) return false;
    if (s.cloud && t.cloud !== "nein") return false;
    if (s.vischer && !t.vischer) return false;
    const woerter = suchwoerter(s.q);
    if (woerter.length && relevanz(t, woerter) < 0) return false;
    return true;
  };
  const anzahl = (s, aenderung) => { const x = { ...s, ...aenderung }; return tools.filter((t) => passt(t, x)).length; };

  const vergleich = (a, b) => { for (let i = 0; i < a.length; i++) { if (a[i] < b[i]) return -1; if (a[i] > b[i]) return 1; } return 0; };
  const sortieren = (liste, s) => {
    const rel = s.sens === "bg" ? "rbg" : "rpd";
    liste.sort((a, b) => vergleich([a[rel], a.rdh, a.rgr, a.pp, a.name], [b[rel], b.rdh, b.rgr, b.pp, b.name]));
    const v = variante(s);
    const k = { name: (t) => [t.name], ort: (t) => [t.rdh, t.rpd], pd: (t) => [t.rpd, t.rdh], bg: (t) => [t.rbg, t.rdh],
      leistung: (t) => [L[t.l[v]].rang, t.rpd, t.rdh] }[s.sort];
    if (k) liste.sort((a, b) => vergleich(k(a), k(b)));
    else if (s.q.trim()) {
      const woerter = suchwoerter(s.q);
      liste.sort((a, b) => relevanz(b, woerter) - relevanz(a, woerter));
    }
    return liste;
  };

  const formular = (s) => {
    form.q.value = s.q;
    $$('input[name="sens"]').forEach((i) => (i.checked = i.value === s.sens));
    $$('input[name="art"]').forEach((i) => (i.checked = i.value === s.art));
    $$('input[name="ort"]').forEach((i) => (i.checked = s.orte.includes(i.value)));
    $$('input[name="funk"]').forEach((i) => (i.checked = s.funk.includes(i.value)));
    form.cloud.checked = s.cloud;
    form.vischer.checked = s.vischer;
    form.sort.value = s.sort;
  };
  const ausFormular = () => ausParams(new URLSearchParams(new FormData(form)));

  const query = (s) => {
    const p = new URLSearchParams();
    s.orte.forEach((o) => p.append("ort", o));
    if (s.sens) p.set("sens", s.sens);
    if (s.art) p.set("art", s.art);
    s.funk.forEach((f) => p.append("funk", f));
    if (s.cloud) p.set("cloud", "1");
    if (s.vischer) p.set("vischer", "1");
    if (s.q) p.set("q", s.q);
    if (s.sort) p.set("sort", s.sort);
    const str = p.toString();
    return str ? "?" + str : location.pathname;
  };

  let s = ausParams(new URLSearchParams(location.search));

  const zeigen = () => {
    const liste = sortieren(tools.filter((t) => passt(t, s)), s);
    const sichtbar = new Set(liste);
    tools.forEach((t) => (t.el.hidden = !sichtbar.has(t)));
    liste.forEach((t) => tbl.appendChild(t.el));
    const v = variante(s);
    liste.forEach((t) => {
      const key = t.l[v];
      if (t.lCell.dataset.k === key) return;
      t.lCell.dataset.k = key;
      t.lCell.innerHTML = key === "na" || key === "keine" ? ""
        : `<span class="lst lst-${key}" title="Leistung: ${esc(L[key].label)}">${lstIcon}${esc(L[key].kurz)}</span>`;
    });
    tbl.hidden = !liste.length;
    $("[data-leer]").hidden = !!liste.length;

    // Zähler neben den Optionen
    const setzeZahl = (key, n, aktiv) => {
      const em = document.querySelector(`[data-n="${key}"]`);
      if (!em) return;
      em.textContent = n;
      em.closest("label").classList.toggle("leer", !n && !aktiv);
    };
    ["", "pd", "bg"].forEach((w) => setzeZahl("sens:" + w, anzahl(s, { sens: w }), true));
    ARTEN.forEach((w) => setzeZahl("art:" + w, anzahl(s, { art: w }), s.art === w));
    FUNK.forEach((f) => {
      const an = s.funk.includes(f);
      setzeZahl("funk:" + f, an ? liste.length : anzahl(s, { funk: [...s.funk, f] }), an);
    });

    // Datenort-Leiste
    $("#vz-bar").classList.toggle("sel", s.orte.length > 0);
    $$("#vz-bar a").forEach((a) => a.setAttribute("aria-pressed", String(s.orte.includes(a.dataset.ort))));

    // Kopfzeile, Hinweise, Sortierung
    const aktiv = !!(s.orte.length || s.sens || s.art || s.funk.length || s.cloud || s.vischer || s.q);
    $("[data-aktiv]").hidden = !aktiv;
    $$("[data-reset]").forEach((a) => (a.hidden = !aktiv));
    $("[data-anzahl]").textContent = `${liste.length} ${liste.length === 1 ? "Tool" : "Tools"}`;
    $("[data-anzahl-info]").textContent = aktiv ? `von ${total}` : "– alle Einträge";
    $("[data-sort-info]").textContent = "Sortiert nach " + (!s.sort && s.q.trim() ? "Relevanz" : SORT_TEXT[s.sort]);
    $("[data-sort-select]").value = s.sort;
    $$("[data-sort]").forEach((a) => {
      const an = a.dataset.sort === s.sort;
      a.toggleAttribute("data-on", an);
      a.textContent = a.textContent.replace(/ ↓$/, "") + (an ? " ↓" : "");
    });
    $("[data-bg-hinweis]").hidden = s.sens !== "bg";
    $("[data-sens-hilfe]").hidden = !s.sens;
    history.replaceState(null, "", query(s));
  };

  formular(s);
  zeigen();

  form.addEventListener("change", (e) => { if (e.target.type !== "search") { s = ausFormular(); zeigen(); } });
  let timer;
  form.q.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(() => { s = ausFormular(); zeigen(); }, 120); });
  form.addEventListener("submit", (e) => { e.preventDefault(); s = ausFormular(); zeigen(); });
  $$("#vz-bar a").forEach((a) => a.addEventListener("click", (e) => {
    e.preventDefault();
    const o = a.dataset.ort;
    s = { ...s, orte: s.orte.includes(o) ? s.orte.filter((x) => x !== o) : [...s.orte, o] };
    formular(s); zeigen();
  }));
  $$("[data-sort]").forEach((a) => a.addEventListener("click", (e) => {
    e.preventDefault();
    s = { ...s, sort: s.sort === a.dataset.sort ? "" : a.dataset.sort };
    formular(s); zeigen();
  }));
  $("[data-sort-select]").addEventListener("change", (e) => { s = { ...s, sort: e.target.value }; formular(s); zeigen(); });
  $$("[data-reset], [data-leer] a").forEach((a) => a.addEventListener("click", (e) => {
    e.preventDefault();
    s = leer(); formular(s); zeigen();
  }));

  if (s.q) { form.q.focus(); form.q.setSelectionRange(s.q.length, s.q.length); }
  // Auf dem Handy Filter standardmässig einklappen
  const det = form.querySelector("details");
  if (det && window.matchMedia("(max-width: 1000px)").matches) det.open = false;
}

/* ---------- Berater: Vorschläge im Suchfeld ---------- */
function initSuche() {
  const eingabe = document.getElementById("vb-q");
  const sugg = document.getElementById("vb-sugg");
  if (!eingabe || !sugg) return;
  let tools = null, laden = null, treffer = [], sel = -1;
  const holen = () => laden || (laden = fetch(ROOT + "suche.json").then((r) => r.json()).then((d) => (tools = d)).catch(() => (tools = [])));

  const zeigen = async () => {
    await holen();
    const q = eingabe.value.trim().toLowerCase();
    const woerter = suchwoerter(q);
    treffer = woerter.length ? tools.map((t) => [relevanz(t, woerter), t]).filter(([p]) => p >= 0)
      .sort((x, y) => y[0] - x[0] || x[1].r - y[1].r || x[1].n.localeCompare(y[1].n)).slice(0, 8).map(([, t]) => t) : [];
    sel = -1;
    sugg.hidden = !treffer.length;
    sugg.innerHTML = treffer.map((t, i) =>
      `<a href="${ROOT}tool/${encodeURIComponent(t.id)}/" data-drawer data-i="${i}"><span>${esc(t.name)} <span class="muted klein">· ${esc(t.kat)}</span></span><span class="ort ort-${esc(t.dh)}">${esc(t.ort)}</span></a>`).join("");
  };
  eingabe.addEventListener("focus", holen, { once: true });
  eingabe.addEventListener("input", zeigen);
  eingabe.addEventListener("keydown", (e) => {
    if (!treffer.length) return;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      sel = (sel + (e.key === "ArrowDown" ? 1 : -1) + treffer.length) % treffer.length;
      [...sugg.children].forEach((a, i) => a.classList.toggle("sel", i === sel));
    } else if (e.key === "Enter" && sel >= 0) {
      e.preventDefault();
      sugg.children[sel].click();
    } else if (e.key === "Escape") {
      sugg.hidden = true;
    }
  });
  document.addEventListener("click", (e) => { if (!e.target.closest(".vb-comp")) sugg.hidden = true; });
}

/* ---------- Startseite: passende Fragen schon beim Tippen ---------- */
// Pfeiltasten wählen, Enter öffnet die gewählte Frage; ohne Auswahl geht Enter wie bisher zur Fragen-Seite.
function initStartSuche() {
  const eingabe = document.getElementById("start-q");
  const box = document.getElementById("start-sugg");
  if (!eingabe || !box || !window.Suche) return;
  const form = eingabe.form;
  let idx = null, laden = null, links = [], sel = -1, timer;
  const holen = () => laden || (laden = fetch(ROOT + "karten.json").then((r) => r.json())
    .then((d) => (idx = Suche.index(d.map((k) => ({ ...k, titel: k.t, stichworte: k.w, text: k.s })))))
    .catch(() => (idx = Suche.index([]))));

  const zu = () => { box.hidden = true; eingabe.setAttribute("aria-expanded", "false"); eingabe.removeAttribute("aria-activedescendant"); sel = -1; };
  const markieren = (i) => {
    sel = i;
    links.forEach((a, j) => { a.classList.toggle("sel", j === sel); a.setAttribute("aria-selected", j === sel ? "true" : "false"); });
    if (sel >= 0) eingabe.setAttribute("aria-activedescendant", links[sel].id); else eingabe.removeAttribute("aria-activedescendant");
  };
  const zeigen = async () => {
    await holen();
    const q = eingabe.value.trim();
    const treffer = q ? Suche.suchen(idx, q).slice(0, 5) : [];
    if (!treffer.length) { zu(); links = []; return; }
    const alle = `${ROOT}darf-ich/?q=${encodeURIComponent(q)}`;
    // Der beste Treffer zeigt gleich die Antwort in einem Satz
    box.innerHTML = treffer.map(({ karte: k }, i) =>
      `<a id="start-sugg-${i}" role="option" href="${ROOT}${k.p}"${i ? "" : ' class="s-sugg-erst"'}>${ampelMini(k.a)}<span><span class="s-sugg-t">${esc(k.titel)}</span>${i ? "" : `<span class="s-sugg-k">${esc(k.k)}</span>`}</span></a>`).join("")
      + `<a id="start-sugg-alle" role="option" class="s-sugg-alle" href="${alle}">Alle passenden Fragen zeigen →</a>`;
    links = [...box.querySelectorAll("a")];
    box.hidden = false;
    eingabe.setAttribute("aria-expanded", "true");
    markieren(-1);
  };
  eingabe.addEventListener("focus", () => { holen(); if (eingabe.value.trim()) zeigen(); });
  eingabe.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(zeigen, 60); });
  eingabe.addEventListener("keydown", (e) => {
    if (box.hidden || !links.length) return;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      const n = links.length;
      markieren(e.key === "ArrowDown" ? (sel + 1) % n : (sel - 1 + n) % n);
    } else if (e.key === "Enter" && sel >= 0) {
      e.preventDefault();
      location.href = links[sel].href;
    } else if (e.key === "Escape") {
      zu();
    }
  });
  document.addEventListener("click", (e) => { if (!form.contains(e.target)) zu(); });

  // Beispielfragen: sichtbar ins Feld tippen, dann gehen die Vorschläge auf (ohne Animation bei reduzierter Bewegung)
  const ruhig = matchMedia("(prefers-reduced-motion: reduce)").matches;
  let tippen;
  document.querySelectorAll("[data-beispiel]").forEach((a) => a.addEventListener("click", (e) => {
    e.preventDefault();
    e.stopPropagation();
    clearInterval(tippen);
    const text = a.textContent.replace(/[«»]/g, "").trim();
    eingabe.focus();
    if (ruhig) { eingabe.value = text; zeigen(); return; }
    let i = 0;
    eingabe.value = "";
    tippen = setInterval(() => {
      eingabe.value = text.slice(0, ++i);
      if (i % 4 === 0 || i === text.length) zeigen();
      if (i === text.length) clearInterval(tippen);
    }, 28);
  }));
}

/* ---------- Zurück-Link: Filter/Antworten beibehalten ---------- */
function initZurueck() {
  document.querySelectorAll("[data-back]").forEach((a) => {
    if (document.referrer && new URL(document.referrer).origin === location.origin && history.length > 1) {
      a.addEventListener("click", (e) => { e.preventDefault(); history.back(); });
    }
  });
}
