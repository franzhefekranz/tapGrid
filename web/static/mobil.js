// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
//
// Mobil stempeln: Buchungen auf dem Handy speichern (ohne Netz) und im Firmen-WLAN übertragen.
// Jeder Eintrag: laufende Nummer, Fingerabdruck des vorigen, HMAC-Signatur mit dem Geräteschlüssel
// (nicht auslesbar im Browser gespeichert). Prüfung am Server: zeit/mobil.py.
"use strict";

const T = JSON.parse(document.getElementById("texte").textContent);
const $ = (id) => document.getElementById(id);
const SPERRE_MS = 60 * 1000;          // gleiche Buchung nicht doppelt (z. B. Tag zweimal gehalten)

// ------------------------------------------------------------------ Speicher (IndexedDB)
// Zwei Speicher in der IndexedDB „tapgrid-mobil“:
//   kv         Schlüssel/Wert: schluessel (CryptoKey, nicht exportierbar), geraet (ID), seq (letzte Nummer),
//              hash (Fingerabdruck der letzten Buchung), letzte {typ, ms}, status (Name, Heute, Saldo, Sync)
//   eintraege  noch nicht übertragene Buchungen, Schlüssel = laufende Nummer
// IndexedDB überlebt Neustarts des Handys; navigator.storage.persist() bittet den Browser, sie nicht
// bei Platzmangel zu löschen. Auf dem iPhone nur als Web-App auf dem Startbildschirm zuverlässig.
let dbp = null;
function db() {
  if (!dbp) {
    dbp = new Promise((ok, fehler) => {
      const r = indexedDB.open("tapgrid-mobil", 1);
      r.onupgradeneeded = () => {
        r.result.createObjectStore("kv");
        r.result.createObjectStore("eintraege", { keyPath: "seq" });
      };
      r.onsuccess = () => ok(r.result);
      r.onerror = () => fehler(r.error);
    });
  }
  return dbp;
}
// Eine Transaktion auf einem Speicher; fn bekommt den ObjectStore, das Ergebnis kommt nach Abschluss zurück.
async function tx(store, modus, fn) {
  const d = await db();
  return new Promise((ok, fehler) => {
    const t = d.transaction(store, modus);
    const s = t.objectStore(store);
    let ergebnis;
    Promise.resolve(fn(s)).then((r) => { ergebnis = r; });
    t.oncomplete = () => ok(ergebnis);
    t.onerror = () => fehler(t.error);
  });
}
const req = (r) => new Promise((ok, fehler) => { r.onsuccess = () => ok(r.result); r.onerror = () => fehler(r.error); });
const holen = (k) => tx("kv", "readonly", (s) => req(s.get(k)));
const setzen = (k, v) => tx("kv", "readwrite", (s) => { s.put(v, k); });
const offene = () => tx("eintraege", "readonly", (s) => req(s.getAll()));

// ------------------------------------------------------------------ Signatur
// Hex <-> Bytes; FELDER und kanonisch() müssen exakt zeit/mobil.py kanonisch() entsprechen,
// sonst stimmt keine Signatur mehr.
const hex = (buf) => Array.from(new Uint8Array(buf)).map((b) => b.toString(16).padStart(2, "0")).join("");
const bytes = (h) => new Uint8Array(h.match(/../g).map((x) => parseInt(x, 16)));
const FELDER = ["seq", "typ", "ms", "tz", "offset", "vorher", "quelle", "tag"];
const kanonisch = (e) => FELDER.map((k) => (e[k] === undefined || e[k] === null ? "" : String(e[k]))).join("|");

// HMAC-SHA256 über den kanonischen Text mit dem Geräteschlüssel aus der Kopplung.
async function signieren(e) {
  const key = await holen("schluessel");
  const sig = await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(kanonisch(e)));
  return hex(sig);
}
// SHA-256 aus kanonischem Text und Signatur; steht im nächsten Eintrag als „vorher“ (Kette).
async function fingerabdruck(e) {
  return hex(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(kanonisch(e) + "|" + e.mac)));
}

// ------------------------------------------------------------------ Stempeln
// Buchung auf dem Handy anlegen – funktioniert ohne Netz.
// typ: "in", "out" oder null (= Wechsel zur letzten Buchung); quelle: knopf, nfc oder link; tag: Seriennummer des NFC-Tags.
// Dieselbe Art innerhalb von 60 s wird nicht doppelt gebucht. Danach sofort ein Übertragungsversuch.
async function stempeln(typ, quelle, tag) {
  const geraet = await holen("geraet");
  if (!geraet) return;
  const letzte = await holen("letzte");
  const jetzt = Date.now();
  if (!typ) typ = letzte && letzte.typ === "in" ? "out" : "in";
  if (letzte && letzte.typ === typ && jetzt - letzte.ms < SPERRE_MS) {
    melden(T.schon_gebucht, "warn");
    return;
  }
  const seq = ((await holen("seq")) || 0) + 1;
  const e = {
    seq, typ, ms: jetzt,
    tz: Intl.DateTimeFormat().resolvedOptions().timeZone || "",
    offset: -new Date(jetzt).getTimezoneOffset(),
    vorher: (await holen("hash")) || "",
    quelle, tag: tag || "",
  };
  e.mac = await signieren(e);
  const fp = await fingerabdruck(e);
  await tx("eintraege", "readwrite", (s) => { s.put(e); });
  await setzen("seq", seq);
  await setzen("hash", fp);
  await setzen("letzte", { typ, ms: jetzt });
  if (navigator.vibrate) navigator.vibrate(typ === "in" ? 80 : [60, 60, 60]);
  melden((typ === "in" ? T.gebucht_kommen : T.gebucht_gehen).replace("{zeit}", zeit(jetzt)), "ok");
  await anzeigen();
  uebertragen();
}

// ------------------------------------------------------------------ Übertragen (nur im Firmen-WLAN erreichbar)
let laeuft = false;
async function mitTimeout(url, opt, ms) {
  const c = new AbortController();
  const t = setTimeout(() => c.abort(), ms);
  try { return await fetch(url, { ...opt, signal: c.signal, cache: "no-store" }); } finally { clearTimeout(t); }
}

// Offene Buchungen an den Server senden. Der Ping antwortet nur im Firmen-WLAN; scheitert er, bleibt alles
// gespeichert. Die Anfrage selbst ist signiert (seq = "sync"), damit niemand fremde Geräte-IDs benutzen kann.
// Nach der Antwort werden alle Einträge bis bis_seq gelöscht; Heute, Saldo und die letzte Buchung vom Server
// werden für die Anzeige gemerkt (die letzte Buchung kann auch von einem Terminal stammen).
async function uebertragen() {
  const geraet = await holen("geraet");
  if (!geraet || laeuft) return;
  laeuft = true;
  try {
    const ping = await mitTimeout("/api/mobil/ping", {}, 4000);
    if (!ping.ok) throw new Error("ping");
    const p = await ping.json();
    if (!p.aktiv) { verbindung(T.verbindung_aus, false); return; }
    const eintraege = (await offene()).sort((a, b) => a.seq - b.seq);
    const ms = Date.now();
    const key = await holen("schluessel");
    const mac = hex(await crypto.subtle.sign("HMAC", key,
      new TextEncoder().encode(kanonisch({ seq: "sync", typ: geraet, ms }))));
    const r = await mitTimeout("/api/mobil/sync", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ geraet, ms, mac, eintraege }),
    }, 20000);
    if (r.status === 403) { verbindung(T.verbindung_gesperrt, false); return; }
    if (r.status === 401) { verbindung(T.verbindung_unbekannt, false); return; }
    if (!r.ok) throw new Error("sync " + r.status);
    const a = await r.json();
    await tx("eintraege", "readwrite", (s) => {
      for (const e of eintraege) if (e.seq <= a.bis_seq) s.delete(e.seq);
    });
    await setzen("status", { name: a.name, heute: a.heute_min, saldo: a.saldo_min, sync: Date.now(), letzte: a.letzte });
    if (a.letzte && (await offene()).length === 0) {
      const l = await holen("letzte");
      if (!l || l.typ !== a.letzte.typ) await setzen("letzte", { typ: a.letzte.typ, ms: 0 });
    }
    if (a.neu) melden(T.uebertragen.replace("{n}", a.neu), "ok");
    verbindung(T.verbindung_ok, true);
  } catch (err) {
    verbindung(T.verbindung_nein, false);
  } finally {
    laeuft = false;
    anzeigen();
  }
}

// ------------------------------------------------------------------ Koppeln
// Kopplungscode einlösen: Der Server liefert den Schlüssel genau einmal. Er wird als nicht exportierbarer
// CryptoKey gespeichert – weder Skripte noch der Mitarbeiter können ihn danach auslesen oder kopieren.
// Eine neue Kopplung beginnt die Kette von vorn (seq 0, leerer Fingerabdruck).
async function koppeln(ev) {
  ev.preventDefault();
  const code = $("code").value.trim();
  if (!code) return;
  $("koppeln_knopf").disabled = true;
  try {
    const r = await mitTimeout("/api/mobil/koppeln", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ code, ms: Date.now() }),
    }, 10000);
    const a = await r.json();
    if (r.status === 403) { melden(T.verbindung_aus, "error"); return; }
    if (!r.ok) { melden(a.fehler || T.fehler_koppeln, "error"); return; }
    const key = await crypto.subtle.importKey("raw", bytes(a.schluessel), { name: "HMAC", hash: "SHA-256" },
      false, ["sign"]);            // nicht exportierbar: der Schlüssel lässt sich nicht mehr auslesen
    await tx("eintraege", "readwrite", (s) => { s.clear(); });
    await setzen("schluessel", key);
    await setzen("geraet", a.geraet);
    await setzen("seq", 0);
    await setzen("hash", "");
    await setzen("letzte", null);
    await setzen("status", { name: a.name, sync: Date.now() });
    melden(T.gekoppelt.replace("{name}", a.name), "ok");
    await anzeigen();
    uebertragen();
  } catch (err) {
    melden(T.fehler_netz, "error");
  } finally {
    $("koppeln_knopf").disabled = false;
  }
}

// ------------------------------------------------------------------ NFC (Android/Chrome)
// Web NFC (nur Chrome auf Android): jeder gelesene Tag bucht im Wechsel Kommen/Gehen.
async function nfcLesen() {
  try {
    const r = new NDEFReader();
    await r.scan();
    melden(T.nfc_bereit, "ok");
    $("nfc_lesen").disabled = true;
    r.onreading = (ev) => stempeln(null, "nfc", ev.serialNumber || "");
    r.onreadingerror = () => stempeln(null, "nfc", "");     // Karte ohne NDEF: trotzdem buchen
  } catch (err) {
    melden(T.nfc_fehler + " " + err.message, "error");
  }
}
// Beschreibbaren NFC-Aufkleber mit der Adresse /mobil/?stempeln=1 beschreiben (Antippen öffnet die App und bucht).
async function nfcSchreiben() {
  try {
    melden(T.nfc_schreiben_halten, "warn");
    await new NDEFReader().write({ records: [{ recordType: "url", data: location.origin + "/mobil/?stempeln=1" }] });
    melden(T.nfc_geschrieben, "ok");
  } catch (err) {
    melden(T.nfc_fehler + " " + err.message, "error");
  }
}

// ------------------------------------------------------------------ Anzeige
const zeit = (ms) => new Date(ms).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
const datumZeit = (ms) => new Date(ms).toLocaleString([], { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
// Stunden wie in der Weboberfläche: dezimal (7,75) oder h:mm (7:45), Einstellung „stundenformat“ am Server
function hm(min) {
  if (min === undefined || min === null) return "–";
  const v = min < 0 ? "−" : "";
  min = Math.round(Math.abs(min));
  if (T._stundenformat !== "hhmm") return v + (min / 60).toFixed(2).replace(".", T._dezimalzeichen || ",");
  return v + Math.floor(min / 60) + ":" + String(min % 60).padStart(2, "0");
}
let meldTimer = null;
function melden(text, art) {
  const m = $("meldung");
  m.textContent = text;
  m.className = "meldung " + art;
  clearTimeout(meldTimer);
  meldTimer = setTimeout(() => { m.className = "meldung"; }, 6000);
}
function verbindung(text, ok) {
  $("verbindung").textContent = text;
  $("verbindung").className = ok ? "ok" : "";
}

// Bildschirm aktualisieren: Kopplungsformular oder Stempelseite mit Name, nächster Buchungsart, Heute, Saldo und offenen Einträgen.
async function anzeigen() {
  const geraet = await holen("geraet");
  $("koppeln").hidden = !!geraet;
  $("stempeln").hidden = !geraet;
  if (!geraet) return;
  const st = (await holen("status")) || {};
  const letzte = await holen("letzte");
  const liste = (await offene()).sort((a, b) => b.seq - a.seq);
  $("name").textContent = st.name || "";
  $("naechste").textContent = letzte && letzte.typ === "in" ? T.naechste_gehen : T.naechste_kommen;
  $("heute").textContent = hm(st.heute);
  $("saldo").textContent = hm(st.saldo);
  $("sync").textContent = st.sync ? datumZeit(st.sync) : "–";
  $("offen_n").textContent = liste.length;
  $("offen_liste").innerHTML = "";
  for (const e of liste.slice(0, 50)) {
    const li = document.createElement("li");
    li.textContent = `${datumZeit(e.ms)} · ${e.typ === "in" ? T.kommen : T.gehen}` + (e.tz ? ` · ${e.tz}` : "");
    $("offen_liste").appendChild(li);
  }
}

// ------------------------------------------------------------------ Start
// Start: sichere Verbindung prüfen (WebCrypto gibt es nur unter https), Service Worker für den Offline-Betrieb
// registrieren, Knöpfe verbinden, ggf. sofort buchen (Aufruf über NFC-Link) und Übertragungen auslösen:
// beim Start, wenn das Netz zurückkommt, beim Zurückwechseln in die App und jede Minute.
async function start() {
  if (!window.isSecureContext || !crypto.subtle) {
    melden(T.fehler_https, "error");
    return;
  }
  if (navigator.storage && navigator.storage.persist) navigator.storage.persist();
  if ("serviceWorker" in navigator) navigator.serviceWorker.register("/mobil/sw.js", { scope: "/mobil/" }).catch(() => {});
  $("koppeln").addEventListener("submit", koppeln);
  $("kommen").addEventListener("click", () => stempeln("in", "knopf"));
  $("gehen").addEventListener("click", () => stempeln("out", "knopf"));
  $("jetzt_uebertragen").addEventListener("click", uebertragen);
  if ("NDEFReader" in window) {
    $("nfc").hidden = false;
    $("nfc_lesen").addEventListener("click", nfcLesen);
    $("nfc_schreiben").addEventListener("click", nfcSchreiben);
  }
  await anzeigen();
  // Aufruf über NFC-Tag oder Kurzbefehl: /mobil/?stempeln=1 -> sofort buchen (Kommen/Gehen im Wechsel)
  const p = new URLSearchParams(location.search);
  if (p.has("stempeln")) {
    history.replaceState(null, "", "/mobil/");       // beim Neuladen nicht noch einmal buchen
    const typ = { kommen: "in", gehen: "out", in: "in", out: "out" }[p.get("stempeln")] || null;
    await stempeln(typ, "link");
  }
  uebertragen();
  window.addEventListener("online", uebertragen);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) uebertragen(); });
  setInterval(() => { if (!document.hidden) uebertragen(); }, 60000);
}
start();
