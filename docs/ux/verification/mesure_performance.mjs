// Sonde de performance (Chromium via puppeteer-core) : appelée par mesure_performance.py, qui prépare les pages.
// Usage : NODE_PATH=<dossier node_modules contenant puppeteer-core> CHROME_BIN=<chrome> node mesure_performance.mjs pages.json sortie.json
// `--allow-file-access-from-files` : sans lui, Chromium refuse les polices de pages `file://` et mesurerait la police de repli, pas Inter.
// Pour chaque page : REPETITIONS ouvertures à 1 024 px, médiane de FCP, LCP, CLS, DOMContentLoaded et load (ms ; CLS sans unité).
import { createRequire } from "node:module";
import { readFileSync, writeFileSync } from "node:fs";

const require = createRequire(import.meta.url);
const puppeteer = require("puppeteer-core");
const [, , entree, sortie] = process.argv;
const REPETITIONS = 5;
const mediane = (valeurs) => {
  const v = valeurs.filter((x) => x !== null && x !== undefined).sort((a, b) => a - b);
  if (!v.length) return null;
  const m = Math.floor(v.length / 2);
  return Math.round((v.length % 2 ? v[m] : (v[m - 1] + v[m]) / 2) * 1000) / 1000;
};

const SONDE = () => {
  window.__sonde = { fcp: null, lcp: null, cls: 0 };
  new PerformanceObserver((l) => l.getEntries().forEach((e) => { if (e.name === "first-contentful-paint") window.__sonde.fcp = e.startTime; }))
    .observe({ type: "paint", buffered: true });
  new PerformanceObserver((l) => l.getEntries().forEach((e) => { window.__sonde.lcp = e.startTime; }))
    .observe({ type: "largest-contentful-paint", buffered: true });
  new PerformanceObserver((l) => l.getEntries().forEach((e) => { if (!e.hadRecentInput) window.__sonde.cls += e.value; }))
    .observe({ type: "layout-shift", buffered: true });
};

const pages = JSON.parse(readFileSync(entree, "utf8"));
const navigateur = await puppeteer.launch({ executablePath: process.env.CHROME_BIN, headless: true, args: ["--disable-gpu", "--no-sandbox", "--allow-file-access-from-files"] });
const resultats = [];
try {
  for (const { libelle, fichier } of pages) {
    const essais = [];
    for (let i = 0; i < REPETITIONS; i++) {
      const page = await navigateur.newPage();
      await page.setViewport({ width: 1024, height: 800 });
      await page.evaluateOnNewDocument(SONDE);
      await page.goto(`file://${fichier}`, { waitUntil: "load" });
      await new Promise((r) => setTimeout(r, 1500));
      const mesure = await page.evaluate(() => {
        const n = performance.getEntriesByType("navigation")[0] || {};
        return { ...window.__sonde, dcl: n.domContentLoadedEventEnd, load: n.loadEventEnd };
      });
      essais.push(mesure);
      await page.close();
    }
    resultats.push({ libelle, essais: essais.length, fcp_ms: mediane(essais.map((e) => e.fcp)), lcp_ms: mediane(essais.map((e) => e.lcp)),
                     cls: mediane(essais.map((e) => e.cls)), dcl_ms: mediane(essais.map((e) => e.dcl)), load_ms: mediane(essais.map((e) => e.load)) });
  }
} finally {
  await navigateur.close();
}
writeFileSync(sortie, JSON.stringify(resultats, null, 1));
