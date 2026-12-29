// Ortofoto pagal metus: NŽT ORT10LT epochos (1944, 1995–2001 … 2024–2026, CC BY 4.0) – laiko juosta apačioje
// ir palyginimas „užuolaida“ (antras, sinchronizuotas žemėlapis dešinėje, apkarpytas per CSS clip-path).
(function () {
  const N = 'https://www.geoportal.lt/arcgis/rest/services/NZT/';
  const EPOCHS = [
    { k: '1944', t: '1944', srv: 'https://www.geoportal.lt/mapproxy/rest/services/gisc_ort_1944', bw: true },
    { k: '1995', t: '1995–2001', srv: N + 'ORT10LT_1995_2001', bw: true },
    { k: '2005', t: '2005–06', srv: N + 'ORT10LT_2005_2006' },
    { k: '2009', t: '2009–10', srv: N + 'ORT10LT_2009_2010' },
    { k: '2012', t: '2012–13', srv: N + 'ORT10LT_2012_2013' },
    { k: '2015', t: '2015', srv: N + 'ORT10LT_2015' },
    { k: '2018', t: '2018–20', srv: N + 'ORT10LT_2018_2020' },
    { k: '2021', t: '2021–23', srv: N + 'ORT10LT_2021_2023' },
    { k: '2024', t: '2024–26', srv: N + 'ORT10LT_2024_2026' }
  ];
  const tiles = e => [`${e.srv}/MapServer/export?bbox={bbox-epsg-3857}&bboxSR=3857&imageSR=3857&size=512,512&format=jpg&f=image`];
  const ATTR = 'Ortofoto pagal metus: ORT10LT © <a href="https://www.geoportal.lt" target="_blank">Nacionalinė žemės tarnyba</a> (CC BY 4.0)';
  let map, on = false, cur = '2005', cmpOn = false, cmpK = '2024', cmp = null, split = 0.5;
  const ep = k => EPOCHS.find(e => e.k === k);

  function beforeId() {
    const L = map.getStyle().layers; const i = L.findIndex(l => !['raster', 'background', 'hillshade', 'color-relief'].includes(l.type));
    return i >= 0 ? L[i].id : undefined;
  }
  function setMain() {
    if (map.getLayer('ortm')) map.removeLayer('ortm');
    if (map.getSource('ortm')) map.removeSource('ortm');
    if (!on) return;
    map.addSource('ortm', { type: 'raster', tiles: tiles(ep(cur)), tileSize: 512, minzoom: 7, maxzoom: 19, attribution: ATTR });
    map.addLayer({ id: 'ortm', type: 'raster', source: 'ortm', minzoom: 7, paint: { 'raster-fade-duration': 0 } }, beforeId());
  }
  // sinchroniškai tame pačiame kadre – kitaip dešinė pusė atsilieka per kadrą ir „dreba“
  function sync() { if (!cmp) return; cmp.jumpTo({ center: map.getCenter(), zoom: map.getZoom(), bearing: map.getBearing(), pitch: map.getPitch() }); try { cmp.redraw(); } catch {} }
  function clip() {
    const box = document.getElementById('ortCmp'), w = map.getContainer().clientWidth, x = Math.round(w * split);
    if (box) box.style.clipPath = `inset(0 0 0 ${x}px)`;
    const h = document.getElementById('ortDiv'); if (h) h.style.left = x + 'px';
    const host = map.getContainer(), L = host.querySelector('.ort-lab-l'), R = host.querySelector('.ort-lab-r');
    if (L) L.style.right = (w - x + 10) + 'px'; if (R) R.style.left = (x + 10) + 'px';
  }
  function setCmp() {
    const host = map.getContainer();
    if (!on || !cmpOn) {
      cmp?.remove(); cmp = null; document.getElementById('ortCmp')?.remove(); document.getElementById('ortDiv')?.remove();
      host.querySelector('.ort-lab-l')?.remove(); host.querySelector('.ort-lab-r')?.remove(); return;
    }
    if (!cmp) {
      const box = document.createElement('div'); box.id = 'ortCmp'; host.append(box);
      cmp = new maplibregl.Map({ container: box, interactive: false, attributionControl: false, fadeDuration: 0,
        style: { version: 8, sources: { o: { type: 'raster', tiles: tiles(ep(cmpK)), tileSize: 512, minzoom: 7, maxzoom: 19 } },
          layers: [{ id: 'bg', type: 'background', paint: { 'background-color': '#2b2d33' } }, { id: 'o', type: 'raster', source: 'o', paint: { 'raster-fade-duration': 0 } }] } });
      sync();
      const d = document.createElement('div'); d.id = 'ortDiv'; d.innerHTML = '<span class="ort-grip" aria-label="Tempkite, kad palygintumėte">‹ ›</span>'; host.append(d);
      const move = ev => { const r = host.getBoundingClientRect(); split = Math.min(0.97, Math.max(0.03, (ev.clientX - r.left) / r.width)); clip(); };
      d.addEventListener('pointerdown', ev => { ev.preventDefault(); ev.stopPropagation(); d.setPointerCapture(ev.pointerId);
        const up = () => { d.removeEventListener('pointermove', move); d.removeEventListener('pointerup', up); };
        d.addEventListener('pointermove', move); d.addEventListener('pointerup', up); });
      for (const s of ['l', 'r']) { const t = document.createElement('div'); t.className = 'ort-lab ort-lab-' + s; host.append(t); }
    } else {
      cmp.getSource('o').setTiles(tiles(ep(cmpK)));
    }
    host.querySelector('.ort-lab-l').textContent = ep(cur).t;
    host.querySelector('.ort-lab-r').textContent = ep(cmpK).t;
    clip();
  }
  function bar() {
    let b = document.getElementById('ortBar');
    if (!on) { b?.remove(); return; }
    if (!b) { b = document.createElement('div'); b.id = 'ortBar'; map.getContainer().append(b); }
    const chips = (sel, attr) => EPOCHS.map(e => `<button type="button" data-${attr}="${e.k}" class="${e.k === sel ? 'on' : ''}">${e.t}</button>`).join('');
    b.innerHTML = `<div class="ort-row"><b>${cmpOn ? 'Kairėje' : 'Ortofoto'}</b><div class="ort-chips">${chips(cur, 'k')}</div>
        <button type="button" class="ort-x" title="Uždaryti" aria-label="Uždaryti">×</button></div>
      ${cmpOn ? `<div class="ort-row"><b>Dešinėje</b><div class="ort-chips">${chips(cmpK, 'r')}</div></div>` : ''}
      <div class="ort-row ort-foot"><label><input type="checkbox" id="ortCmpChk"${cmpOn ? ' checked' : ''}> Palyginti „užuolaida“</label>
        <span class="ort-note">${map.getZoom() < 7 ? 'Priartinkite – nuotraukos matomos nuo apskričių mastelio.' : ep(cur).bw ? 'Nespalvota nuotrauka.' : ''}</span></div>`;
    b.querySelectorAll('[data-k]').forEach(x => x.onclick = () => { cur = x.dataset.k; setMain(); bar(); if (cmpOn) setCmp(); });
    b.querySelectorAll('[data-r]').forEach(x => x.onclick = () => { cmpK = x.dataset.r; bar(); setCmp(); });
    b.querySelector('.ort-x').onclick = () => toggle(false);
    b.querySelector('#ortCmpChk').onchange = e => { cmpOn = e.target.checked; if (cmpOn && cmpK === cur) cmpK = cur === '2024' ? '1995' : '2024'; bar(); setCmp(); };
  }
  function toggle(v) {
    on = v; const chk = document.getElementById('lyr-ortm'); if (chk) chk.checked = v;
    if (!v) cmpOn = false;
    setMain(); bar(); setCmp();
  }
  window.OrtoMetai = {
    // dalinimuisi: „2005“ arba „1995-2024-50“ (kairė-dešinė-skirtuko vieta %)
    state() { return on ? cur + (cmpOn ? `-${cmpK}-${Math.round(split * 100)}` : '') : null; },
    setState(v) {
      const [a, b, c] = String(v || '').split('-');
      if (ep(a)) cur = a;
      if (b && ep(b)) { cmpOn = true; cmpK = b; split = Math.min(0.97, Math.max(0.03, (+c || 50) / 100)); } else cmpOn = false;
      on = true; const chk = document.getElementById('lyr-ortm'); if (chk) chk.checked = true;
      setMain(); bar(); setCmp();
    },
    init(m) {
      map = m;
      const host = document.getElementById('histDrop'); if (!host) return;
      const g = document.createElement('details'); g.className = 'geo-grp'; g.open = true;
      g.innerHTML = `<summary>Ortofoto pagal metus <span class="geo-n"></span></summary>
        <label class="row"><input type="checkbox" id="lyr-ortm"> <span>Aerofotonuotraukos 1944–2026 <small>laiko juosta ir palyginimas „užuolaida“ · 9 laikotarpiai</small></span></label>`;
      const first = host.querySelector('details.geo-grp'); first ? first.before(g) : host.append(g);
      g.querySelector('#lyr-ortm').onchange = e => { toggle(e.target.checked); if (e.target.checked && map.getZoom() < 12) map.easeTo({ zoom: 13 }); };
      map.on('move', sync);
      map.on('zoomend', () => { if (on) bar(); });
      map.on('resize', () => { cmp?.resize(); clip(); });
      map.on('style.load', () => { if (on) setMain(); });
      addEventListener('keydown', e => {
        if (!on || /input|textarea|select/i.test(e.target.tagName)) return;
        const i = EPOCHS.findIndex(x => x.k === cur);
        if (e.key === 'ArrowLeft' && e.altKey && i > 0) { cur = EPOCHS[i - 1].k; setMain(); bar(); setCmp(); }
        if (e.key === 'ArrowRight' && e.altKey && i < EPOCHS.length - 1) { cur = EPOCHS[i + 1].k; setMain(); bar(); setCmp(); }
      });
    }
  };
})();
