// Paveikslėlis dalinimuisi (kaip „Datawrapper“): statistikos žemėlapis su antrašte, legenda, užrašais ir prekės ženklu.
// Peržiūra – tikras žemėlapis rėmelyje pasirinktomis proporcijomis + perpiešiamas teksto sluoksnis (tas pats piešimas
// naudojamas ir galutiniam PNG). Kraunama tik prireikus (lazy.js).
(function () {
  const FORMATS = {
    sq: { l: 'Kvadratas 1:1', w: 1080, h: 1080, hint: 'Instagram, Facebook' },
    fb: { l: 'Platus 1,91:1', w: 1200, h: 630, hint: 'Facebook, LinkedIn, X nuoroda' },
    pt: { l: 'Vertikalus 4:5', w: 1080, h: 1350, hint: 'Instagram įrašas' },
    st: { l: 'Istorija 9:16', w: 1080, h: 1920, hint: 'Stories, Reels' }
  };
  const STYLES = {
    light: { l: 'Švarus šviesus', bg: '#f3f0ea', ink: '#14161a', sub: '#4a4f57', base: false },
    dark: { l: 'Švarus tamsus', bg: '#111318', ink: '#ffffff', sub: '#b9bec7', base: false },
    map: { l: 'Žemėlapis pilkas', bg: '#e9e7e2', ink: '#14161a', sub: '#3e434a', base: true, sat: -1, bmax: 1, bmin: 0.2, mask: 'rgba(255,255,255,0.62)' },
    mapdark: { l: 'Žemėlapis tamsintas', bg: '#0d0f13', ink: '#ffffff', sub: '#c9ced6', base: true, sat: -0.55, bmax: 0.5, bmin: 0, mask: 'rgba(0,0,0,0.55)' },
    vivid: { l: 'Žemėlapis spalvotas', bg: '#0d0f13', ink: '#ffffff', sub: '#d5d9df', base: true, sat: 0, bmax: 0.85, bmin: 0, mask: 'rgba(0,0,0,0.4)' }
  };
  const LT_BB = [[20.9, 53.86], [26.86, 56.46]];
  let A = null, st = null, saved = null, els = null, redrawT = 0;

  const fontOf = (sel, fb) => { const e = document.querySelector(sel); return e ? getComputedStyle(e).fontFamily : fb; };
  function wrap(g, text, maxW, maxLines = 3) {
    const words = String(text || '').split(/\s+/), lines = []; let cur = '';
    for (const w of words) { const t = cur ? cur + ' ' + w : w; if (g.measureText(t).width > maxW && cur) { lines.push(cur); cur = w; } else cur = t; }
    if (cur) lines.push(cur);
    if (lines.length > maxLines) { lines.length = maxLines; lines[maxLines - 1] = lines[maxLines - 1].replace(/\s*\S*$/, '') + '…'; }
    return lines;
  }

  // ---------- teksto sluoksnis (antraštė, legenda, šaltinis, prekės ženklas) ----------
  function drawOverlay(g, W, H, opts = {}) {
    const c = A.ctx(); if (!c) return;
    const S = STYLES[st.style], s = Math.min(W, H) / 1000, pad = 50 * s;
    const serif = fontOf('#topbar .brand, #topbar h1, h3', 'Georgia, serif'), sans = fontOf('body', 'system-ui, sans-serif');
    g.save(); g.textBaseline = 'top';
    // skaitomumui – švelnus fonas po antrašte ir apačia (žemėlapio stiliams)
    if (S.base) {
      const top = g.createLinearGradient(0, 0, 0, H * 0.3); top.addColorStop(0, S.bg + 'f2'); top.addColorStop(1, S.bg + '00');
      g.fillStyle = top; g.fillRect(0, 0, W, H * 0.3);
      const bot = g.createLinearGradient(0, H * 0.72, 0, H); bot.addColorStop(0, S.bg + '00'); bot.addColorStop(1, S.bg + 'f2');
      g.fillStyle = bot; g.fillRect(0, H * 0.72, W, H * 0.28);
    }
    let y = pad;
    if (st.title) {
      g.font = `700 ${62 * s}px ${serif}`; g.fillStyle = S.ink;
      // lietuviškos nosinės (ų, ą, ę, į) leidžiasi žemiau – daugiau vietos tarp eilučių ir iki paantraštės
      for (const ln of wrap(g, st.title, W - 2 * pad, 3)) { g.fillText(ln, pad, y); y += 80 * s; }
      y += 8 * s;
    }
    if (st.sub) { g.font = `400 ${30 * s}px ${sans}`; g.fillStyle = S.sub; for (const ln of wrap(g, st.sub, W - 2 * pad, 2)) { g.fillText(ln, pad, y); y += 42 * s; } }
    // apačia: šaltinis kairėje, prekės ženklas dešinėje
    const fy = H - pad - 22 * s;
    g.font = `700 ${30 * s}px ${serif}`; const brand = 'lt-zemelapis.lt', bw = g.measureText(brand).width;
    g.fillStyle = S.ink; g.textAlign = 'right'; g.fillText(brand, W - pad, fy - 10 * s);
    g.font = `400 ${17 * s}px ${sans}`; g.fillStyle = S.sub; g.fillText('Sukurta su „Lietuvos žemėlapiu“', W - pad, fy + 26 * s);
    g.textAlign = 'left';
    const credit = S.base ? (document.querySelector('.maplibregl-ctrl-attrib-inner')?.textContent || '').replace(/^.*?\|\s*/, '').replace(/MapLibre\s*\|?/g, '').trim() : '';
    if (st.source && (c.source || credit)) {
      g.font = `400 ${17 * s}px ${sans}`; g.fillStyle = S.sub;
      const ls = wrap(g, [c.source ? 'Šaltinis: ' + c.source : '', credit ? 'Pagrindas: ' + credit : ''].filter(Boolean).join(' · '), W - 3 * pad - Math.max(bw, 250 * s), 3);
      ls.forEach((ln, i) => g.fillText(ln, pad, fy + (i - ls.length + 1) * 25 * s + 26 * s));
    }
    // legenda
    if (st.legend && c.scale) {
      const sc = c.scale, lw = Math.min(520 * s, W - 2 * pad), lh = 18 * s, lx = pad, ly = fy - 96 * s;
      g.font = `600 ${20 * s}px ${sans}`; g.fillStyle = S.ink;
      const unit = c.unit && !/^\d/.test(c.unit) ? c.unit : '';
      if (unit) g.fillText(unit, lx, ly - 34 * s);
      const fv = v => A.fmtStatShort(v, { ...c.ind, unit: c.unit === '%' ? '%' : '' });
      g.font = `400 ${19 * s}px ${sans}`; g.fillStyle = S.sub;
      if (sc.mode === 'class' && sc.classes) {
        const cl = [...sc.classes].filter(q => q.n), bw2 = lw / cl.length;
        cl.forEach((q, i) => { g.fillStyle = q.color; g.fillRect(lx + i * bw2, ly, bw2 - 2 * s, lh); });
        g.fillStyle = S.sub; g.textAlign = 'left'; g.fillText(fv(cl[0].min), lx, ly + lh + 8 * s);
        g.textAlign = 'right'; g.fillText(fv(cl[cl.length - 1].max), lx + lw, ly + lh + 8 * s); g.textAlign = 'left';
      } else {
        const gr = g.createLinearGradient(lx, 0, lx + lw, 0);
        for (let i = 0; i <= 24; i++) gr.addColorStop(i / 24, sc.pal(sc.gAdj(i / 24)));
        g.fillStyle = gr; g.fillRect(lx, ly, lw, lh);
        g.fillStyle = S.sub; g.fillText(fv(sc.lo), lx, ly + lh + 8 * s);
        g.textAlign = 'right'; g.fillText(fv(sc.hi), lx + lw, ly + lh + 8 * s);
        if (sc.c != null && sc.lo < sc.c && sc.hi > sc.c) { g.textAlign = 'center'; const px = lx + sc.pos(sc.c) * lw; g.fillRect(px - s, ly - 4 * s, 2 * s, lh + 8 * s); g.fillText(fv(sc.c), px, ly + lh + 8 * s); }
        g.textAlign = 'left';
      }
    }
    g.restore();
  }

  // ---------- žemėlapio būsena ----------
  const baseIds = () => (A.map.getStyle().layers || []).filter(l => l.id.startsWith('base-')).map(l => l.id);
  function applyStyle() {
    const m = A.map, S = STYLES[st.style];
    for (const id of baseIds()) {
      const on = saved.base[id] === 'visible' && S.base;
      m.setLayoutProperty(id, 'visibility', on ? 'visible' : 'none');
      if (on) { m.setPaintProperty(id, 'raster-saturation', S.sat); m.setPaintProperty(id, 'raster-brightness-max', S.bmax); m.setPaintProperty(id, 'raster-brightness-min', S.bmin); }
    }
    // fonas – esamas apatinis „bg“ sluoksnis (savo fono sluoksnio nededame: svetainė perrikiuoja sluoksnius)
    if (m.getLayer('bg')) m.setPaintProperty('bg', 'background-color', S.bg);
    if (m.getLayer('si-mask')) m.setLayoutProperty('si-mask', 'visibility', S.mask && st.mask ? 'visible' : 'none');
    if (m.getLayer('si-mask') && S.mask) m.setPaintProperty('si-mask', 'fill-color', S.mask);
    const dark = S.ink === '#ffffff';
    if (m.getLayer('stat-lbl')) { m.setPaintProperty('stat-lbl', 'text-color', dark ? '#ffffff' : '#16181d'); m.setPaintProperty('stat-lbl', 'text-halo-color', dark ? 'rgba(0,0,0,.75)' : 'rgba(255,255,255,.92)'); }
    m.setLight({ anchor: 'map', color: '#ffffff', intensity: st.li, position: [1.3, st.az, st.polar] });
    redraw();
  }
  async function addMask() {
    const b = await A.border(); if (!b || !A.map) return;
    const lt = b.type === 'FeatureCollection' ? b.features[0] : b.type === 'Feature' ? b : { type: 'Feature', geometry: b };
    let mask = null;
    try { mask = turf.difference(turf.featureCollection([turf.bboxPolygon([-30, 30, 70, 75]), lt])); } catch { }
    if (!mask) return;
    if (!A.map.getSource('si-mask')) A.map.addSource('si-mask', { type: 'geojson', data: mask });
    const before = A.map.getLayer('stat-3d') ? 'stat-3d' : A.map.getLayer('stat-lbl') ? 'stat-lbl' : undefined;
    if (!A.map.getLayer('si-mask')) A.map.addLayer({ id: 'si-mask', type: 'fill', source: 'si-mask', paint: { 'fill-color': 'rgba(255,255,255,.6)' } }, before);
    applyStyle();
  }

  // ---------- rėmelis ----------
  function layout() {
    const F = FORMATS[st.fmt], panelW = window.innerWidth > 760 ? 340 : 0, margin = 24;
    const aw = window.innerWidth - panelW - margin * 2, ah = window.innerHeight - margin * 2 - (panelW ? 0 : 260);
    const k = Math.min(aw / F.w, ah / F.h), w = Math.floor(F.w * k), h = Math.floor(F.h * k);
    const x = margin + Math.floor((aw - w) / 2), y = margin + Math.floor((ah - h) / 2);
    // žemėlapis piešiamas „virtualiu“ dydžiu (paveikslėlio pikseliai / užrašų dydis) ir ekrane tik sumažinamas –
    // todėl telefone matyti tas pats kaip didelio ekrano vaizdas, o PNG išeina aukštos raiškos
    const dW = Math.round(F.w / st.ts), dH = Math.round(F.h / st.ts), sc = w / dW;
    const mc = A.map.getContainer();
    Object.assign(mc.style, { position: 'fixed', left: x + 'px', top: y + 'px', width: dW + 'px', height: dH + 'px', zIndex: 9001, transform: `scale(${sc})`, transformOrigin: '0 0' });
    Object.assign(els.frame.style, { left: x + 'px', top: y + 'px', width: w + 'px', height: h + 'px' });
    els.cv.width = Math.round(w * devicePixelRatio); els.cv.height = Math.round(h * devicePixelRatio);
    A.map.resize(); st.fw = dW; st.fh = dH; st.sc = sc;
    redraw();
  }
  function fit() {
    const s = Math.min(st.fw, st.fh) / 1000;
    A.map.fitBounds(LT_BB, { padding: { top: st.fh * 0.2 + 20 * s, bottom: st.fh * 0.2, left: 30 * s + 10, right: 30 * s + 10 }, pitch: st.pitch, bearing: st.bearing, duration: 0 });
  }
  function redraw() {
    cancelAnimationFrame(redrawT);
    redrawT = requestAnimationFrame(() => { const g = els.cv.getContext('2d'); g.clearRect(0, 0, els.cv.width, els.cv.height); drawOverlay(g, els.cv.width, els.cv.height); });
  }

  // ---------- eksportas ----------
  const waitIdle = m => new Promise(r => { let done = false; const fin = () => { if (!done) { done = true; r(); } }; m.once('idle', fin); setTimeout(fin, 6000); m.triggerRepaint(); });
  const grab = m => new Promise((res, rej) => { m.once('render', () => { try { res(m.getCanvas().toDataURL('image/png')); } catch (e) { rej(e); } }); m.triggerRepaint(); });
  async function render() {
    const F = FORMATS[st.fmt], m = A.map, pr0 = m.getPixelRatio();
    els.status.textContent = 'Ruošiamas paveikslėlis…';
    let url;
    try { m.setPixelRatio(F.w / st.fw); await waitIdle(m); url = await grab(m); }
    catch (e) { els.status.textContent = 'Šis pagrindo žemėlapis neleidžia išsaugoti vaizdo – pasirink švarų stilių.'; m.setPixelRatio(pr0); return null; }
    m.setPixelRatio(pr0);
    const img = await new Promise(r => { const i = new Image(); i.onload = () => r(i); i.onerror = () => r(null); i.src = url; });
    const cv = document.createElement('canvas'); cv.width = F.w; cv.height = F.h; const g = cv.getContext('2d');
    g.fillStyle = STYLES[st.style].bg; g.fillRect(0, 0, F.w, F.h);
    if (img) g.drawImage(img, 0, 0, F.w, F.h);
    drawOverlay(g, F.w, F.h);
    els.status.textContent = '';
    return new Promise(r => cv.toBlob(r, 'image/png'));
  }
  const slug = t => (String(t || 'zemelapis').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 60) || 'zemelapis') + '.png';
  async function download() {
    const b = await render(); if (!b) return;
    const a = document.createElement('a'); a.href = URL.createObjectURL(b); a.download = slug(st.title); document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  }
  async function share() {
    const b = await render(); if (!b) return;
    const file = new File([b], slug(st.title), { type: 'image/png' });
    if (navigator.canShare?.({ files: [file] })) { try { await navigator.share({ files: [file], title: st.title, text: (st.title || '') + ' – sukurta su lt-zemelapis.lt' }); } catch { } return; }
    try { await navigator.clipboard.write([new ClipboardItem({ 'image/png': b })]); els.status.textContent = 'Paveikslėlis nukopijuotas – įklijuok įraše (Ctrl+V).'; }
    catch { download(); }
  }

  // ---------- skydelis ----------
  function panelHtml() {
    const opt = (o, v) => Object.entries(o).map(([k, x]) => `<option value="${k}"${k === v ? ' selected' : ''}>${A.esc(x.l)}</option>`).join('');
    return `<header><b>Paveikslėlis dalinimuisi</b><button type="button" class="iconbtn" data-si="close" aria-label="Uždaryti">×</button></header>
      <label class="si-f"><span>Antraštė</span><input data-si-k="title" value="${A.esc(st.title)}"></label>
      <label class="si-f"><span>Paantraštė</span><input data-si-k="sub" value="${A.esc(st.sub)}"></label>
      <label class="si-f"><span>Formatas</span><select data-si-k="fmt">${opt(FORMATS, st.fmt)}</select></label>
      <label class="si-f"><span>Stilius</span><select data-si-k="style">${opt(STYLES, st.style)}</select></label>
      <label class="si-f"><span>Užrašai</span><select data-si-k="labels">
        <option value="">nerodyti</option><option value="v">reikšmės</option><option value="nv">pavadinimai ir reikšmės</option><option value="n">pavadinimai</option></select></label>
      <label class="si-r"><span>Užrašų dydis</span><input type="range" min="0.6" max="2.6" step="0.1" data-si-k="ts" value="${st.ts}"></label>
      <div class="si-checks"><label><input type="checkbox" data-si-k="legend"${st.legend ? ' checked' : ''}> Legenda</label><label><input type="checkbox" data-si-k="source"${st.source ? ' checked' : ''}> Šaltinis</label>
        <label><input type="checkbox" data-si-k="mask"${st.mask ? ' checked' : ''}> Užtamsinti aplink Lietuvą</label></div>
      <fieldset class="si-3d"><legend><label><input type="checkbox" data-si-k="d3"${st.d3 ? ' checked' : ''}> 3D stulpeliai</label></legend>
        <label class="si-r"><span>Aukštis</span><input type="range" min="0.2" max="4" step="0.1" data-si-k="k" value="${st.k}"></label>
        <label class="si-r"><span>Pokrypis</span><input type="range" min="0" max="70" step="1" data-si-k="pitch" value="${st.pitch}"></label>
        <label class="si-r"><span>Pasukimas</span><input type="range" min="-60" max="60" step="1" data-si-k="bearing" value="${st.bearing}"></label>
        <label class="si-r"><span>Šviesos kryptis</span><input type="range" min="0" max="360" step="5" data-si-k="az" value="${st.az}"></label>
        <label class="si-r"><span>Šviesos aukštis</span><input type="range" min="10" max="85" step="1" data-si-k="polar" value="${st.polar}"></label>
        <label class="si-r"><span>Šviesumas</span><input type="range" min="0" max="1" step="0.05" data-si-k="li" value="${st.li}"></label></fieldset>
      <p class="hint">Žemėlapį rėmelyje gali stumdyti ir priartinti pele. <button type="button" class="linkbtn" data-si="fit">Centruoti Lietuvą</button></p>
      <div class="btnrow si-go"><button type="button" class="primary" data-si="dl">Atsisiųsti PNG</button><button type="button" data-si="share">${navigator.share ? 'Dalintis…' : 'Kopijuoti'}</button></div>
      <p class="hint si-status" aria-live="polite"></p>`;
  }
  function onInput(e) {
    const k = e.target.dataset.siK; if (!k) return;
    const v = e.target.type === 'checkbox' ? e.target.checked : e.target.value;
    if (k === 'title' || k === 'sub') { st[k] = v; redraw(); return; }
    if (k === 'fmt') { st.fmt = v; layout(); fit(); return; }
    if (k === 'ts') { st.ts = +v; layout(); fit(); return; }
    if (k === 'style' || k === 'mask') { st[k] = v; applyStyle(); return; }
    if (k === 'legend' || k === 'source') { st[k] = v; redraw(); return; }
    if (k === 'labels') { A.labels.set(v); setTimeout(applyStyle, 60); return; }
    if (k === 'd3') { st.d3 = v; A.d3.set(v); st.pitch = v ? Math.max(st.pitch, 45) : 0; els.panel.querySelector('[data-si-k=pitch]').value = st.pitch; setTimeout(() => { A.map.easeTo({ pitch: st.pitch, duration: 300 }); applyStyle(); }, 50); return; }
    if (k === 'k') { st.k = +v; A.d3.k.set(+v); return; }
    if (k === 'pitch' || k === 'bearing') { st[k] = +v; A.map.jumpTo({ [k]: +v }); return; }
    if (k === 'az' || k === 'polar' || k === 'li') { st[k] = +v; A.map.setLight({ anchor: 'map', color: '#ffffff', intensity: st.li, position: [1.3, st.az, st.polar] }); return; }
  }

  const HANDLERS = ['dragPan', 'scrollZoom', 'touchZoomRotate', 'doubleClickZoom', 'dragRotate', 'keyboard'];
  function gestures(frame) {
    const m = A.map, pts = new Map(); let last = null, dist0 = 0, z0 = 0;
    frame.style.pointerEvents = 'auto'; frame.style.touchAction = 'none'; frame.style.cursor = 'grab';
    const two = () => { const [a, b] = [...pts.values()]; return Math.hypot(a.x - b.x, a.y - b.y); };
    frame.addEventListener('pointerdown', e => { frame.setPointerCapture(e.pointerId); pts.set(e.pointerId, { x: e.clientX, y: e.clientY }); last = { x: e.clientX, y: e.clientY }; if (pts.size === 2) { dist0 = two(); z0 = m.getZoom(); } });
    frame.addEventListener('pointermove', e => {
      if (!pts.has(e.pointerId)) return; pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
      if (pts.size === 2) { m.jumpTo({ zoom: z0 + Math.log2(two() / dist0) }); return; }
      m.panBy([-(e.clientX - last.x) / st.sc, -(e.clientY - last.y) / st.sc], { duration: 0 }); last = { x: e.clientX, y: e.clientY };
    });
    const up = e => { pts.delete(e.pointerId); const r = [...pts.values()][0]; if (r) last = { ...r }; };
    frame.addEventListener('pointerup', up); frame.addEventListener('pointercancel', up);
    frame.addEventListener('wheel', e => { e.preventDefault(); m.jumpTo({ zoom: m.getZoom() - e.deltaY / 400 }); }, { passive: false });
  }
  function open(api) {
    if (els) return;
    A = api; const c = A.ctx(); if (!c) return;
    const m = A.map;
    saved = { cam: { center: m.getCenter(), zoom: m.getZoom(), pitch: m.getPitch(), bearing: m.getBearing() }, style: m.getContainer().getAttribute('style') || '',
      base: Object.fromEntries(baseIds().map(id => [id, m.getLayoutProperty(id, 'visibility') || 'visible'])),
      paint: Object.fromEntries(baseIds().map(id => [id, ['raster-saturation', 'raster-brightness-max', 'raster-brightness-min'].map(p => m.getPaintProperty(id, p))])),
      light: m.getLight?.(), bg: m.getLayer('bg') ? m.getPaintProperty('bg', 'background-color') : null, d3: A.d3.get(), labels: A.labels.get(), k: A.d3.k.get() };
    st = { fmt: 'sq', style: 'light', title: c.title || '', sub: c.sub || '', legend: true, source: true, mask: true, d3: saved.d3, k: saved.k,
      pitch: saved.d3 ? 50 : 0, bearing: saved.d3 ? -12 : 0, az: 210, polar: 40, li: 0.45, fw: 0, fh: 0, ts: 1.4 };
    if (!saved.labels) A.labels.set('nv');
    document.body.classList.add('si-open');
    const back = document.createElement('div'); back.className = 'si-back';
    const frame = document.createElement('div'); frame.className = 'si-frame';
    const cv = document.createElement('canvas'); cv.className = 'si-over'; frame.append(cv);
    const panel = document.createElement('aside'); panel.className = 'si-panel'; panel.setAttribute('aria-label', 'Paveikslėlis dalinimuisi');
    document.body.append(back, frame, panel);
    els = { back, frame, cv, panel };
    panel.innerHTML = panelHtml(); els.status = panel.querySelector('.si-status');
    panel.querySelector('[data-si-k=labels]').value = A.labels.get();
    panel.addEventListener('input', onInput); panel.addEventListener('change', e => { if (e.target.tagName === 'SELECT' || e.target.type === 'checkbox') onInput(e); });
    panel.addEventListener('click', e => { const a = e.target.closest('[data-si]')?.dataset.si; if (a === 'close') close(); if (a === 'dl') download(); if (a === 'share') share(); if (a === 'fit') fit(); });
    els.key = e => { if (e.key === 'Escape') close(); }; document.addEventListener('keydown', els.key);
    els.rs = () => layout(); window.addEventListener('resize', els.rs);
    els.handlers = HANDLERS.filter(h => m[h]?.isEnabled?.()); els.handlers.forEach(h => m[h].disable()); gestures(frame);
    layout(); fit(); applyStyle(); addMask();
  }
  function close() {
    if (!els) return;
    const m = A.map;
    if (m.getLayer('si-mask')) m.removeLayer('si-mask');
    if (m.getLayer('bg')) m.setPaintProperty('bg', 'background-color', saved.bg ?? undefined);
    if (m.getSource('si-mask')) m.removeSource('si-mask');
    for (const [id, vis] of Object.entries(saved.base)) if (m.getLayer(id)) {
      m.setLayoutProperty(id, 'visibility', vis);
      ['raster-saturation', 'raster-brightness-max', 'raster-brightness-min'].forEach((p, i) => m.setPaintProperty(id, p, saved.paint[id][i] ?? undefined));
    }
    if (saved.light) m.setLight(saved.light);
    A.labels.set(saved.labels); if (A.d3.get() !== saved.d3) A.d3.set(saved.d3); if (A.d3.k.get() !== saved.k) A.d3.k.set(saved.k);
    m.getContainer().setAttribute('style', saved.style); els.handlers.forEach(h => m[h]?.enable());
    document.removeEventListener('keydown', els.key); window.removeEventListener('resize', els.rs);
    els.back.remove(); els.frame.remove(); els.panel.remove(); els = null;
    document.body.classList.remove('si-open');
    m.resize(); m.jumpTo(saved.cam);
  }
  window.ShareImage = { open, close, drawOverlay };
})();
