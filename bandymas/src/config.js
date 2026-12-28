// Visi išoriniai šaltiniai vienoje vietoje – keisk čia.
window.CONFIG = {
  center: [23.9, 55.25],
  zoom: 6.6,
  defaultBase: 'sat', // pradinis pagrindas

  basemaps: {
    // Esri plytelės veikia be API rakto. OSM – savanorių serveris, tinka tik nedideliam srautui.
    // „Topografinis“ pagrindas piešiamas iš aukščių duomenų (dem), todėl jo čia nėra.
    light: { tiles: ['https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}'], maxzoom: 16,
             attribution: 'Powered by Esri · © Esri, HERE, Garmin, © OpenStreetMap bendraautoriai' },
    dark:  { tiles: ['https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}'], maxzoom: 16,
             attribution: 'Powered by Esri · © Esri, HERE, Garmin, © OpenStreetMap bendraautoriai' },
    sat:   { tiles: ['https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}?blankTile=false'] /* be „Map data not yet available“: trūkstamos plytelės – 404, tada rodoma padidinta stambesnė */, maxzoom: 19,
             attribution: 'Powered by Esri · Vaizdai: Esri, Vantor, Earthstar Geographics ir GIS naudotojų bendruomenė' },
    // Lietuvos ortofoto (NŽT ORT10LT, CC BY 4.0) – raiška ~0,25 m, naujausios aerofotonuotraukos; geoportal.lt ArcGIS „export“ (plytelės LKS94, todėl prašoma kiekvienai plytelei)
    // toli atitolinus (iki z10) ir už Lietuvos ribų – po juo Esri palydovinis vaizdas (ORT10LT smulkiuose masteliuose blokuotas, užsienis – baltas)
    ltort: { tiles: ['https://www.geoportal.lt/arcgis/rest/services/NZT/ORT10LT_2024_2026/MapServer/export?bbox={bbox-epsg-3857}&bboxSR=3857&imageSR=3857&size=256,256&format=png32&transparent=true&f=image'], maxzoom: 19, minzoom: 10, under: 'sat',
             attribution: 'Ortofoto: ORT10LT © <a href="https://www.geoportal.lt" target="_blank">Nacionalinė žemės tarnyba</a> (CC BY 4.0)' },
    osm:   { tiles: ['https://tile.openstreetmap.org/{z}/{x}/{y}.png'], maxzoom: 19,
             attribution: '© <a href="https://www.openstreetmap.org/copyright" target="_blank">OpenStreetMap bendraautoriai</a>' }
  },

  // Aukščių plytelės (Terrarium formatas). Vėliau – Lietuvos LiDAR DEM.
  dem: { tiles: ['https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png'], maxzoom: 15, encoding: 'terrarium',
         attribution: 'Aukščiai: <a href="https://github.com/tilezen/joerd/blob/master/docs/attribution.md">Mapzen / AWS Terrain Tiles</a>' },

  // Oficialios Registrų centro ribos (govlt/national-boundaries, CC BY 4.0). Laikomos pas mus (data/rc/), nes
  // boundaries.startupgov.lt naršyklėje neatsakydavo; atnaujinti: GitHub releases/latest/download/<vardas>.pmtiles
  official: {
    counties: 'data/rc/counties.pmtiles',
    municipalities: 'data/rc/municipalities.pmtiles',
    elderships: 'data/rc/elderships.pmtiles'
  },
  // gyvenamosios vietovės ir gatvės (tas pats šaltinis)
  residential: 'data/rc/residential-areas.pmtiles',
  streets: 'data/rc/streets.pmtiles',

  // Sklypai: PMTiles dalys + meta.json (žr. scripts/sklypai-dalinti.py)
  // sklypai ir pastatai – Cloudflare R2 per savo domeną duomenys.lt-zemelapis.lt; jei nepasiekiamas – R2 laikinas adresas
  parcels: 'https://duomenys.lt-zemelapis.lt/sklypai/',
  parcelsLocal: 'https://pub-ec4e03d0d5b84dc0b9758cc9cd53d4d3.r2.dev/sklypai/',   // atsarginis – R2 laikinas adresas

  // 3D pastatai: PMTiles pagal apskritis + meta.json (žr. scripts/pastatai.py)
  buildings: 'https://duomenys.lt-zemelapis.lt/pastatai/',
  buildingsLocal: 'https://pub-ec4e03d0d5b84dc0b9758cc9cd53d4d3.r2.dev/pastatai/',

  // Dideli duomenys (LiDAR ir kt.) – Cloudflare R2 kibiras „lt-zemelapis“. Laikinas viešas adresas (r2.dev, ribotas srautas);
  // prijungus domeną bus https://duomenys.lt-zemelapis.lt
  r2: 'https://duomenys.lt-zemelapis.lt/',
  // LiDAR bandymas (scripts/lidar.py): Kauno 4 lapai (M1:10 000), 2021 m. skenavimas
  lidar: { base: 'data/lidar/kaunas/', dem: 'reljefas.pmtiles', bld: 'pastatai.pmtiles', med: 'medziai.pmtiles', obj: 'objektai.pmtiles', name: 'Kaunas', year: '2021', got: '2026-12' },

  // Statistikos duomenų aplankas (žr. scripts/stat-update.py). Pagrindinių rodiklių kategorijos – src/stat-presets.js.
  statBase: 'data/stat/'
};

// OpenStreetMap Overpass su atsarginiais serveriais: jei pagrindinis (overpass-api.de) neveikia, užklausa siunčiama kitam.
// Grąžina JSON su elements arba meta klaidą, jei nepavyko nė vienas.
window.ltOverpass = async function (q, timeoutMs = 45000) {
  const URLS = ['https://overpass-api.de/api/interpreter', 'https://overpass.kumi.systems/api/interpreter',
    'https://maps.mail.ru/osm/tools/overpass/api/interpreter', 'https://overpass.private.coffee/api/interpreter'];
  let last;
  for (const u of URLS) {
    const ctl = new AbortController(), t = setTimeout(() => ctl.abort(), timeoutMs);
    try {
      const r = await fetch(u, { method: 'POST', body: 'data=' + encodeURIComponent(q), headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, signal: ctl.signal });
      if (!r.ok) throw new Error('Overpass ' + r.status);
      const j = await r.json(); if (!Array.isArray(j.elements)) throw new Error('blogas atsakymas');
      return j;
    } catch (e) { last = e; } finally { clearTimeout(t); }
  }
  throw last || new Error('Overpass nepasiekiamas');
};
