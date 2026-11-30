// Zeigt, warum eine Suche so rangiert: welche Suchbegriffe erkannt wurden und wie viele Punkte jeder Begriff
// den ersten fünf Treffern bringt.   node tests/suchdiagnose.js "Darf ich …?" [_site/karten.json]
"use strict";
const path = require("path");
const fs = require("fs");
const Suche = require(path.join(__dirname, "..", "grenzgaenger", "static", "suche.js"));
const datei = process.argv[3] || path.join(__dirname, "..", "_site", "karten.json");
const karten = JSON.parse(fs.readFileSync(datei, "utf8")).map((k) => ({ id: k.id, titel: k.t, stichworte: k.w, text: k.s }));
const idx = Suche.index(karten);
const q = process.argv[2] || "";
const begriffe = Suche.begriffe(q, idx.bekannt);
console.log("Begriffe:", begriffe.map((b) => `${b.st}(${b.gew.toFixed(2)})`).join(" ") || "keine");
for (const e of Suche.suchen(idx, q).slice(0, 5)) {
  const teil = begriffe.map((b) => {
    const r = Suche.suchen(idx, b.roh).find((x) => x.karte.id === e.karte.id);
    return `${b.st}:${r ? r.punkte.toFixed(1) : "–"}`;
  });
  console.log(`${e.karte.id.padEnd(4)} ${e.punkte.toFixed(2).padStart(5)}  ${teil.join("  ")}  | ${e.karte.titel}`);
}
