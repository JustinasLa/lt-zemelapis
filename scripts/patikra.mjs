// Automatinė išorinių sluoksnių patikra: ar valstybinės WMS / ArcGIS paslaugos, PMTiles, pagrindo žemėlapiai
// ir mūsų pačių duomenų saugykla dar atsako. Sluoksnių sąrašai imami tiesiai iš svetainės kodo
// (src/overlays.js, src/geo-layers.js, src/plans.js), todėl nauji sluoksniai tikrinami automatiškai.
// Paleidimas: node scripts/patikra.mjs [--json ataskaita.json] [--md ataskaita.md]
// Išeities kodas 1, jei bent vienas šaltinis neveikia (po pakartotinio bandymo).
import { readFileSync, writeFileSync } from 'node:fs';
import vm from 'node:vm';

const ROOT = new URL('..', import.meta.url).pathname;
const args = process.argv.slice(2);
const opt = k => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : null; };

// --- 1. Sluoksnių sąrašai iš svetainės kodo -------------------------------------------------
function groupsFrom(file) {
  const src = readFileSync(ROOT + 'src/' + file, 'utf8');
  const start = src.indexOf('(function () {') + '(function () {'.length;
  const g = src.indexOf('  const GROUPS = [', start);
  const end = src.indexOf('\n  ];', g) + '\n  ];'.length;
  const code = src.slice(start, end) + '\nGROUPS;';
  const stub = new Proxy(function () {}, { get: (t, k) => k === Symbol.toPrimitive ? () => '' : stub, apply: () => stub, construct: () => stub });
  return vm.runInNewContext(code, { window: stub, document: stub, localStorage: stub, maplibregl: stub, console });
}

const LT_BOX = [2340000, 7110000, 3010000, 7550000];             // visa Lietuva, EPSG:3857
const VLN = [2808000, 7300500, 2810400, 7302900];                 // Vilniaus centras (~2,4 km)
const checks = [];
const add = (group, name, url, kind, extra = {}) => checks.push({ group, name, url, kind, ...extra });

for (const g of groupsFrom('overlays.js')) for (const it of g.items) {
  const name = `${g.title} → ${it.t}`;
  const z = it.fixz || it.minz || 0, box = z >= 11 ? VLN : LT_BOX;
  if (it.wms) add('Valstybiniai sluoksniai', name,
    `${it.wms}?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=${encodeURIComponent(it.layers)}&STYLES=&CRS=EPSG:3857&BBOX=${box.join(',')}&WIDTH=256&HEIGHT=256&FORMAT=image/png&TRANSPARENT=true`, 'image');
  else if (it.arc) add('Valstybiniai sluoksniai', name,
    `${it.arc}/MapServer/export?bbox=${box.join(',')}&bboxSR=3857&imageSR=3857&size=256,256&format=png32&transparent=true&f=image${it.show ? '&layers=show:' + it.show : ''}`, 'image');
  else if (it.lks) add('Valstybiniai sluoksniai', name, `${it.lks}?f=json`, 'arcjson');
  else if (it.pm) add('Valstybiniai sluoksniai', name, it.pm, 'pmtiles');
}

const INSPIRE = 'https://www.inspire-geoportal.lt/geoserver/';
for (const g of groupsFrom('geo-layers.js')) for (const l of g.layers) {
  const name = `${g.title} → ${l.label}`;
  if (l.arc) add('Gamtos sluoksniai (INSPIRE)', name,
    `${l.arc}/export?bbox=${VLN.join(',')}&bboxSR=3857&imageSR=3857&size=256,256&format=png32&transparent=true&layers=show:${l.show}&f=image`, 'image');
  else if (l.ws) add('Gamtos sluoksniai (INSPIRE)', name,
    `${INSPIRE}${l.ws}/wms?service=WMS&version=1.1.1&request=GetMap&layers=${l.name}&styles=&srs=EPSG:3857&bbox=${VLN.join(',')}&width=256&height=256&format=image/png&transparent=true`, 'image');
}

const TPDR = 'https://tpdr.planuojustatau.lt/arcgis/rest/services/duomenu_viesinimas/';
add('Teritorijų planavimas', 'TPDR planų sprendiniai', TPDR + 'sprendiniai/MapServer?f=json', 'arcjson');
add('Teritorijų planavimas', 'TPDR planų ribos', TPDR + 'ribos/MapServer?f=json', 'arcjson');

// --- 2. Pagrindai, mūsų duomenys ir gyvi šaltiniai ---------------------------------------------
const cfg = readFileSync(ROOT + 'src/config.js', 'utf8');
const DATA = (cfg.match(/r2:\s*'([^']+)'/) || [])[1] || 'https://duomenys.lt-zemelapis.lt/';
add('Pagrindo žemėlapiai', 'Esri palydovinis', 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/10/325/585', 'image');
add('Pagrindo žemėlapiai', 'Esri šviesus', 'https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/10/325/585', 'image');
add('Pagrindo žemėlapiai', 'LT ortofoto (NŽT ORT10LT)',
  `https://www.geoportal.lt/arcgis/rest/services/NZT/ORT10LT_2024_2026/MapServer/export?bbox=${VLN.join(',')}&bboxSR=3857&imageSR=3857&size=256,256&format=png32&transparent=true&f=image`, 'image');
add('Pagrindo žemėlapiai', 'OpenFreeMap (keliai, gatvės)', 'https://tiles.openfreemap.org/planet', 'json');
add('Mūsų duomenys', 'Sklypai (duomenys.lt-zemelapis.lt)', DATA + 'sklypai/meta.json', 'json');
add('Mūsų duomenys', 'Pastatai (duomenys.lt-zemelapis.lt)', DATA + 'pastatai/meta.json', 'json');
add('Gyvi duomenys', 'Oro kokybė (Open-Meteo)', 'https://air-quality-api.open-meteo.com/v1/air-quality?latitude=54.69&longitude=25.28&current=european_aqi', 'json');
add('Gyvi duomenys', 'Orai (Open-Meteo)', 'https://api.open-meteo.com/v1/forecast?latitude=54.69&longitude=25.28&current=temperature_2m', 'json');
add('Gyvi duomenys', 'OpenStreetMap Overpass (pagrindinis)', 'https://overpass-api.de/api/status', 'reach', { optional: 1 });
add('Gyvi duomenys', 'OpenStreetMap Overpass (atsarginis)', 'https://overpass.kumi.systems/api/status', 'reach', { optional: 1 });

// --- 3. Tikrinimas ------------------------------------------------------------------------------
const UA = { 'User-Agent': 'lt-zemelapis.lt sluoksniu patikra (lt.zemelapis@gmail.com)', Referer: 'https://lt-zemelapis.lt/' };
async function once(c) {
  const ctl = new AbortController(); const t = setTimeout(() => ctl.abort(), 30000);
  try {
    const headers = { ...UA, ...(c.kind === 'pmtiles' ? { Range: 'bytes=0-15' } : {}) };
    const r = await fetch(c.url, { headers, signal: ctl.signal, redirect: 'follow' });
    const ct = r.headers.get('content-type') || '';
    if (c.kind === 'reach') return r.status < 500 ? null : `HTTP ${r.status}`;
    if (!r.ok) return `HTTP ${r.status}`;
    const buf = Buffer.from(await r.arrayBuffer());
    if (c.kind === 'image') {
      const png = buf[0] === 0x89 && buf[1] === 0x50, jpg = buf[0] === 0xff && buf[1] === 0xd8;
      if (png || jpg) return null;
      const txt = buf.toString('utf8', 0, 300).replace(/\s+/g, ' ');
      return `ne paveikslėlis (${ct || 'be tipo'}): ${txt.slice(0, 160)}`;
    }
    if (c.kind === 'pmtiles') return buf.toString('ascii', 0, 7) === 'PMTiles' ? null : 'ne PMTiles failas';
    let j; try { j = JSON.parse(buf.toString('utf8')); } catch { return `ne JSON (${ct})`; }
    if (j.error) return `klaida: ${j.error.message || JSON.stringify(j.error).slice(0, 120)}`;
    return null;
  } catch (e) { return e.name === 'AbortError' ? 'neatsakė per 30 s' : (e.cause?.code || e.message); }
  finally { clearTimeout(t); }
}

async function run(c) {
  let err = await once(c);
  for (let i = 0; err && i < 2; i++) { await new Promise(r => setTimeout(r, 5000 * (i + 1))); err = await once(c); }
  c.ok = !err; c.err = err;
}

// po 6 vienu metu, kad neapkrautume geoportalo
const queue = [...checks];
await Promise.all(Array.from({ length: 6 }, async () => { while (queue.length) await run(queue.shift()); }));

// atsarginiai šaltiniai: klaida tik tada, kai neveikia visi tos pačios paskirties
const optBad = checks.filter(c => c.optional && !c.ok), optAll = checks.filter(c => c.optional);
const bad = checks.filter(c => !c.ok && !c.optional).concat(optBad.length === optAll.length ? optBad : []);
const when = new Date().toLocaleString('lt-LT', { timeZone: 'Europe/Vilnius' });
const md = [`# Sluoksnių patikra – ${when}`, '',
  bad.length ? `**Neveikia ${bad.length} iš ${checks.length}.**` : `Visi ${checks.length} šaltiniai veikia.`, ''];
if (bad.length) {
  md.push('| Grupė | Sluoksnis | Klaida |', '|---|---|---|');
  for (const c of bad) md.push(`| ${c.group} | [${c.name}](${c.url}) | ${String(c.err).replace(/\|/g, '/')} |`);
  md.push('', 'Patikra kartojama 3 kartus su pertraukomis, todėl trumpi sutrikimai čia nepatenka. Jei sluoksnis neveikia kelias dienas iš eilės – greičiausiai tarnyba pakeitė adresą ar sluoksnio pavadinimą.');
}
const summary = Object.entries(Object.groupBy(checks, c => c.group)).map(([g, a]) => `- ${g}: ${a.filter(c => c.ok).length}/${a.length}`);
md.push('', '## Suvestinė', ...summary);
const out = md.join('\n');
console.log(out);
if (opt('--md')) writeFileSync(opt('--md'), out);
if (opt('--json')) writeFileSync(opt('--json'), JSON.stringify({ when: new Date().toISOString(), total: checks.length, bad: bad.map(({ group, name, url, err }) => ({ group, name, url, err })) }, null, 1));
process.exit(bad.length ? 1 : 0);
