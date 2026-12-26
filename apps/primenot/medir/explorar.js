(async () => {
  const r = {};
  const srcs = [...new Set([...document.querySelectorAll('#primenot img')].map((i) => i.src))];
  r.total = srcs.length;
  r.formas = Object.entries(srcs.reduce((a, s) => { const k = s.replace(/[0-9a-f]{16,}/g, 'H').replace(/https:\/\/([^/]+)/, '$1').slice(0, 260); a[k] = (a[k] || 0) + 1; return a; }, {})).slice(0, 14);
  const el = document.getElementById('dv-web-page-hydration-data');
  r.hidratacion = el ? el.textContent.length : 0;
  const t0 = performance.now();
  const res = await fetch('/', { headers: { accept: 'application/json', 'x-requested-with': 'XMLHttpRequest' }, credentials: 'include' });
  const t1 = performance.now();
  const txt = await res.text();
  const t2 = performance.now();
  r.json = { estado: res.status, tipo: res.headers.get('content-type'), cache: res.headers.get('cache-control'), url: res.url, cabeceras: Math.round(t1 - t0), cuerpo: Math.round(t2 - t1), talla: txt.length };
  try {
    const j = JSON.parse(txt);
    r.json.parse = Math.round(performance.now() - t2);
    r.claves = Object.keys(j);
    const cs = (j.body && j.body.containers) || (j.page && j.page.containers) || [];
    r.contenedores = cs.map((c) => [c.containerType, (c.entities || []).length, JSON.stringify(c).length]);
    const e = cs[1] && cs[1].entities[0];
    r.entidad = e && Object.entries(e).map(([k, v]) => [k, JSON.stringify(v).length]).sort((a, b) => b[1] - a[1]).slice(0, 12);
    r.imagenes = e && e.images;
    const nombre = (document.querySelector('[data-testid^="active-profile-"]') || { dataset: { testid: '' } }).dataset.testid.replace('active-profile-', '');
    const rutas = [];
    const ir = (o, p, d) => { if (d > 9 || rutas.length > 6 || !nombre) return; if (o === nombre) return rutas.push(p); if (o && typeof o === 'object') for (const k in o) ir(o[k], p + '.' + k, d + 1); };
    ir(j, '', 0);
    r.perfil = { visto: !!nombre, rutas };
    if (el) { const h = JSON.parse(el.textContent); const c2 = h.init.preparations.body.containers; r.hidContenedores = c2.map((c) => [c.containerType, (c.entities || []).length]); const rt = []; const ir2 = (o, p, d) => { if (d > 9 || rt.length > 6 || !nombre) return; if (o === nombre) return rt.push(p); if (o && typeof o === 'object') for (const k in o) ir2(o[k], p + '.' + k, d + 1); }; ir2(h, '', 0); r.perfil.rutasHid = rt; }
  } catch (e) { r.fallo = String(e); r.inicio = txt.slice(0, 200); }
  return JSON.stringify(r);
})()
