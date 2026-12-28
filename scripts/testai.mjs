// Automatiniai svetainės testai tikroje naršyklėje (Playwright, Chromium): ar svetainė atsidaro, ar kiekvienas meniu
// sluoksnis įsijungia be klaidų, ar veikia adreso paieška, sklypo kortelė, istorinis režimas ir 3D senamiestis.
// Klaida – tai mūsų kodo ar MapLibre klaida (pvz. „unknown property“, „source not found“, TypeError), ne tinklo sutrikimai
// (juos tikrina scripts/patikra.mjs).
// Naudojimas: node scripts/testai.mjs <svetainės adresas, pvz. http://localhost:8080/> [--md ataskaita.md] [--greitai]
import { chromium } from 'playwright';
import { writeFileSync } from 'node:fs';

const args = process.argv.slice(2);
const BASE = (args.find(a => /^https?:/.test(a)) || 'http://localhost:8080/').replace(/\/?$/, '/');
const MD = args.includes('--md') ? args[args.indexOf('--md') + 1] : null;
const FAST = args.includes('--greitai');
const FILTER = args.includes('--tik') ? new RegExp(args[args.indexOf('--tik') + 1], 'i') : null;   // tik sluoksniai, kurių pavadinimas atitinka
const results = [];   // { grupe, testas, ok, klaida }
const rec = (grupe, testas, errs) => results.push({ grupe, testas, ok: !errs.length, klaida: errs.slice(0, 3).join(' | ') });

// tinklo triukšmas, kurio nelaikome mūsų klaida
const NOISE = /Failed to load resource|net::|AJAXError|NetworkError|Load failed|Failed to fetch|ERR_|status of 4\d\d|status of 5\d\d|CORS|aborted|AbortError|GL Driver|WebGL|GPU stall|ResizeObserver|favicon|Fetch API|tile/i;
const isBug = t => !NOISE.test(t) && /Error|error|unknown property|not found|undefined|is not a function|Cannot read/.test(t);

const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });

async function openPage(url, vp = { width: 1300, height: 850 }) {
  const page = await browser.newPage({ viewport: vp });
  const errs = [];
  page.on('pageerror', e => { if (isBug(e.message)) errs.push(e.message.split('\n')[0]); });
  page.on('console', m => { if (m.type() === 'error' && isBug(m.text())) errs.push(m.text().split('\n')[0]); });
  await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 90000 });
  return { page, errs };
}
const take = errs => errs.splice(0, errs.length);

// ---------- 1. Svetainė atsidaro ----------
const { page, errs } = await openPage(BASE + '#13/54.8975/23.8900');
try {
  await page.waitForFunction(() => window.ltMap && window.ltMap.isStyleLoaded(), null, { timeout: 60000 });
  await page.waitForTimeout(3000);
  await page.evaluate(() => { const w = document.querySelector('.wl-box'); (w?.parentElement && w.parentElement !== document.body ? w.parentElement : w)?.remove(); });
  rec('Pagrindas', 'Svetainė atsidaro, žemėlapis užsikrauna', take(errs));
} catch (e) { rec('Pagrindas', 'Svetainė atsidaro, žemėlapis užsikrauna', [String(e.message || e)]); }

// ---------- 2. Kiekvienas meniu sluoksnis ----------
const SKIP = new Set(['histPoi', 'histUnits', 'histNb']);
const boxes = await page.evaluate(() => [...document.querySelectorAll('.drop input[type=checkbox]')].map((c, i) => {
  c.dataset.testId = 't' + i;
  const lbl = (c.closest('label')?.textContent || c.parentElement?.textContent || c.id || '').replace(/\s+/g, ' ').trim();
  const grp = c.closest('details')?.querySelector('summary')?.textContent.replace(/\s+/g, ' ').replace(/\(\d+\)/, '').trim()
    || c.closest('.menu-item')?.querySelector('.menu-btn, button')?.textContent.trim() || '';
  return { tid: 't' + i, id: c.id, lbl: lbl.slice(0, 70), grp: grp.slice(0, 50), on: c.checked, cls: c.className };
}));
const layerBoxes = boxes.filter(b => !SKIP.has(b.id) && !/tarp-fill|ov-sub|plan-sheet/.test(b.cls) && b.lbl);
console.log('sluoksnių varnelių:', layerBoxes.length);
for (const b of FILTER ? layerBoxes.filter(b => FILTER.test(b.lbl)) : FAST ? layerBoxes.slice(0, 12) : layerBoxes) {
  take(errs);
  try {
    await page.evaluate(tid => document.querySelector(`[data-test-id="${tid}"]`)?.click(), b.tid);
    await page.waitForTimeout(2600);
    await page.evaluate(tid => { const c = document.querySelector(`[data-test-id="${tid}"]`); if (c?.checked) c.click(); }, b.tid);
    await page.waitForTimeout(400);
  } catch (e) { errs.push(String(e.message || e)); }
  rec('Sluoksniai: ' + (b.grp || 'kita'), b.lbl, take(errs));
}

// ---------- 3. Adreso paieška ----------
try {
  take(errs);
  await page.click('#addrBtn');
  await page.fill('#addrQ', 'Rotušės a. 1, Kaunas');
  await page.waitForSelector('#addrRes li', { timeout: 20000 });
  const before = await page.evaluate(() => window.ltMap.getCenter().toArray());
  await page.click('#addrRes li');
  await page.waitForTimeout(3000);
  const after = await page.evaluate(() => window.ltMap.getCenter().toArray());
  const moved = Math.hypot(after[0] - 23.8857, after[1] - 54.8973) < 0.01;
  rec('Paieška', 'Adresas „Rotušės a. 1, Kaunas“ randamas ir parodomas', moved ? take(errs) : [`žemėlapis nenuvažiavo (centras ${after.map(v => v.toFixed(4))})`, ...take(errs)]);
  await page.keyboard.press('Escape');
} catch (e) { rec('Paieška', 'Adresas „Rotušės a. 1, Kaunas“ randamas ir parodomas', [String(e.message || e).split('\n')[0]]); }

// ---------- 4. Sklypo kortelė ----------
try {
  take(errs);
  await page.evaluate(() => { window.ltMap.jumpTo({ center: [23.8872, 54.8968], zoom: 17.5, pitch: 0, bearing: 0 }); const c = document.getElementById('lyr-parcels'); if (!c.checked) c.click(); });
  await page.waitForTimeout(6000);
  const box = await page.evaluate(() => { const r = window.ltMap.getCanvas().getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; });
  await page.mouse.click(box[0], box[1]);
  await page.waitForTimeout(3000);
  const txt = await page.evaluate(() => document.getElementById('card')?.hidden ? '' : document.getElementById('cardBody')?.innerText || '');
  rec('Sklypai', 'Paspaudus sklypą atsidaro kortelė', /sklyp|kadastr|plotas/i.test(txt) ? take(errs) : ['kortelė neatsidarė arba be sklypo duomenų', ...take(errs)]);
  await page.evaluate(() => { const c = document.getElementById('lyr-parcels'); if (c.checked) c.click(); });
} catch (e) { rec('Sklypai', 'Paspaudus sklypą atsidaro kortelė', [String(e.message || e).split('\n')[0]]); }

// ---------- 5. Istorinis režimas ----------
try {
  take(errs);
  await page.evaluate(() => { window.ltMap.jumpTo({ center: [23.9, 55.2], zoom: 6.5 }); document.querySelector('#histMenu .menu-btn, #histMenu > button')?.click(); });
  await page.waitForTimeout(1500);
  const n = await page.evaluate(() => document.querySelectorAll('#histEras button').length);
  for (let i = 0; i < n; i++) {
    await page.evaluate(i => document.querySelectorAll('#histEras button')[i]?.click(), i);
    await page.waitForTimeout(2200);
    const name = await page.evaluate(i => document.querySelectorAll('#histEras button')[i]?.childNodes[0]?.textContent.trim(), i);
    rec('Istorija', 'Laikotarpis: ' + name, take(errs));
  }
  if (!n) rec('Istorija', 'Laikotarpių mygtukai', ['laikotarpių mygtukų nerasta']);
} catch (e) { rec('Istorija', 'Istorinis režimas', [String(e.message || e).split('\n')[0]]); }
await page.close();

// ---------- 6. Telefono vaizdas ----------
try {
  const m = await openPage(BASE + '#12/54.69/25.28', { width: 390, height: 844 });
  await m.page.waitForFunction(() => window.ltMap && window.ltMap.isStyleLoaded(), null, { timeout: 60000 });
  await m.page.waitForTimeout(2500);
  rec('Telefonas', 'Svetainė atsidaro telefono ekrane', take(m.errs));
  await m.page.close();
} catch (e) { rec('Telefonas', 'Svetainė atsidaro telefono ekrane', [String(e.message || e).split('\n')[0]]); }

// ---------- 7. 3D senamiestis (bandymas) ----------
try {
  const base3 = BASE.replace(/bandymas\/$/, '') + 'bandymas/3d-senamiestis/';
  const t = await openPage(base3);
  await t.page.waitForFunction(() => window.__s3d, null, { timeout: 120000 });
  await t.page.waitForTimeout(2000);
  rec('3D', 'Kauno senamiesčio 3D užsikrauna', take(t.errs));
  await t.page.close();
} catch (e) { rec('3D', 'Kauno senamiesčio 3D užsikrauna', [String(e.message || e).split('\n')[0]]); }

await browser.close();

// ---------- ataskaita ----------
const bad = results.filter(r => !r.ok);
const when = new Date().toLocaleString('lt-LT', { timeZone: 'Europe/Vilnius' });
const md = [`# Svetainės testai – ${when}`, '', `Tikrinta: ${BASE}`, '',
  bad.length ? `**Klaidų: ${bad.length} iš ${results.length} testų.**` : `Visi ${results.length} testai praėjo.`, ''];
if (bad.length) {
  md.push('| Grupė | Testas | Klaida |', '|---|---|---|');
  for (const r of bad) md.push(`| ${r.grupe} | ${r.testas} | ${String(r.klaida).replace(/\|/g, '/').slice(0, 300)} |`);
  md.push('');
}
const groups = Object.entries(Object.groupBy(results, r => r.grupe.split(':')[0]));
md.push('## Suvestinė', ...groups.map(([g, a]) => `- ${g}: ${a.filter(r => r.ok).length}/${a.length}`));
const out = md.join('\n');
console.log(out);
if (MD) writeFileSync(MD, out);
process.exit(bad.length ? 1 : 0);
