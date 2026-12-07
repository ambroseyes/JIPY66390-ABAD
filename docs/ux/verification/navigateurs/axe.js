// Usage: node audit.js <chromium|webkit> <base> <out.json>
const pw = require('playwright'); const fs = require('fs'); const axeSrc = fs.readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8');
const [,, navigateur, base, sortie] = process.argv;
const MOT = process.env.DEMO_PASSWORD, IGNORES = ['/logout', '/deconnexion', '/static/', '/media/', '/admin/', '.pdf', '/telecharger', '/export', '/supprimer', '/quittance', '/relance.pdf', '/email', '/envoyee', '/valider', '/faite', '/rouvrir', '/transforme'];
const motif = (u) => u.replace(/\/\d+(?=\/|$)/g, '/N').split('?')[0];
(async () => {
  const b = await pw[navigateur].launch(); const ctx = await b.newContext({ viewport: { width: 1280, height: 900 }, locale: 'fr-FR' });
  const page = await ctx.newPage();
  await page.goto(base + '/'); await page.fill('#id_email', 'gerant@demo.example'); await page.fill('#id_password', MOT);
  await Promise.all([page.waitForNavigation(), page.click('button[type=submit]')]);
  const vus = new Map(), file = ['/XXL-IMMO/accueil']; const pages = [];
  while (file.length && pages.length < 140) {
    const url = file.shift(); const m = motif(url); if (vus.has(m) || IGNORES.some((i) => url.includes(i))) continue; vus.set(m, url);
    const r = await page.goto(base + url, { waitUntil: 'load' }).catch(() => null); if (!r || r.status() !== 200 || !(r.headers()['content-type'] || '').includes('text/html')) continue;
    pages.push(url);
    const liens = await page.$$eval('a[href^="/"]', (as) => as.map((a) => a.getAttribute('href')));
    for (const l of liens) if (!vus.has(motif(l))) file.push(l);
  }
  const resultats = [];
  for (const url of pages) {
    for (const theme of ['light', 'dark']) {
      await page.emulateMedia({ colorScheme: theme }); await page.goto(base + url, { waitUntil: 'load' });
      await page.waitForTimeout(500); await page.addScriptTag({ content: axeSrc });
      const r = await page.evaluate(() => axe.run(document, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'] } }));
      resultats.push({ url, theme, violations: r.violations.map((v) => ({ id: v.id, impact: v.impact, tags: v.tags.filter((t) => t.startsWith('wcag') || t === 'best-practice'), n: v.nodes.length, exemple: v.nodes[0].target.join(' '), aide: v.help })) });
    }
    // défilement horizontal à 320 / 768
    for (const w of [320, 768]) { await page.setViewportSize({ width: w, height: 900 }); await page.goto(base + url); const d = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth); if (d) resultats.push({ url, theme: 'w' + w, debordement: true, violations: [] }); }
    await page.setViewportSize({ width: 1280, height: 900 });
  }
  fs.writeFileSync(sortie, JSON.stringify({ navigateur, version: b.version(), pages, resultats }, null, 1)); await b.close();
  console.log(navigateur, b.version ? '' : '', 'pages', pages.length);
})().catch((e) => { console.error('ERREUR', e.message); process.exit(2); });
