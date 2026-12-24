(() => {
  const r = navigator.requestMediaKeySystemAccess && navigator.requestMediaKeySystemAccess.bind(navigator);
  if (r) navigator.requestMediaKeySystemAccess = (k, c) => /playready/i.test(k) ? Promise.reject(new DOMException('no', 'NotSupportedError')) : r(k, c);

  const info = (window.__pnsdk = { origen: 0, duplicados: 0, error: 0, nav: [], ev: [] });
  const t = () => Math.round(performance.now());
  ['pushState', 'replaceState'].forEach((m) => {
    const o = history[m];
    history[m] = function (st, ti, u) {
      try { info.nav.push([t(), m, String(u || '').slice(0, 90), (new Error().stack || '').split('\n').slice(2, 5).map((l) => l.trim().slice(-70)).join(' | ')]); } catch (e) {}
      return o.apply(this, arguments);
    };
  });
  addEventListener('popstate', () => info.nav.push([t(), 'popstate', location.href.slice(25, 115)]));
  ['loadstart', 'playing', 'emptied', 'waiting', 'seeking'].forEach((n) => document.addEventListener(n, (e) => info.ev.length < 60 && info.ev.push([t(), n, e.target && Math.round(e.target.currentTime)]), true));
  const fuentes = [];
  const fetchOriginal = window.fetch;
  window.fetch = function (entrada) {
    try {
      const u = typeof entrada === 'string' ? entrada : entrada && entrada.url;
      if (u && /ATVWebPlayerSDK\.js/.test(u) && !fuentes.includes(u)) fuentes.push(u);
    } catch (e) {}
    return fetchOriginal.apply(this, arguments);
  };
  const blobs = new Map();
  const crearUrl = URL.createObjectURL;
  URL.createObjectURL = function (b) {
    const u = crearUrl.apply(this, arguments);
    try { if (b && b.size > 4e6) blobs.set(u, b.size); } catch (e) {}
    return u;
  };
  const anadir = Node.prototype.appendChild;
  let guardado = null;
  try { guardado = localStorage.getItem('pn_sdk'); } catch (e) {}
  let pre = null;
  if (guardado && /[?&]autoplay=1/.test(location.search)) {
    const s = document.createElement('script');
    s.crossOrigin = 'anonymous';
    s.src = guardado;
    pre = { url: guardado, hecho: new Promise((res) => { s.onload = () => res(true); s.onerror = () => res(false); }) };
    const meter = () => { anadir.call(document.documentElement, s); info.pre = t(); };
    if (document.documentElement) meter();
    else new MutationObserver((m, o) => { if (document.documentElement) { o.disconnect(); meter(); } }).observe(document, { childList: true });
    pre.hecho.then((ok) => (info.preListo = [t(), ok]));
  }
  let primero = null;
  let listo = null;
  const envolver = (original) => function (nodo) {
    if (nodo && nodo.tagName === 'SCRIPT' && nodo.src && blobs.has(nodo.src) && fuentes.length) {
      const talla = blobs.get(nodo.src);
      const real = fuentes[0];
      if (real !== guardado) { try { localStorage.setItem('pn_sdk', real); } catch (e) {} }
      if (pre && pre.url === real && !primero) {
        const padre = this, args = arguments;
        primero = { talla, hecho: pre.hecho };
        info.duplicados++;
        pre.hecho.then((ok) => (ok ? setTimeout(() => nodo.dispatchEvent(new Event('load')), 0) : original.apply(padre, args)));
        return nodo;
      }
      if (primero && primero.talla === talla) {
        info.duplicados++;
        primero.hecho.then(() => setTimeout(() => nodo.dispatchEvent(new Event('load')), 0));
        return nodo;
      }
      const blob = nodo.src;
      primero = { talla, hecho: new Promise((res) => (listo = res)) };
      nodo.addEventListener('load', () => listo());
      window.addEventListener('error', function fallo(e) {
        if (e.target !== nodo) return;
        e.stopImmediatePropagation();
        window.removeEventListener('error', fallo, true);
        info.error++;
        const otro = document.createElement('script');
        otro.src = blob;
        otro.onload = () => { listo(); nodo.dispatchEvent(new Event('load')); };
        otro.onerror = () => nodo.dispatchEvent(new Event('error'));
        anadir.call(document.head || document.documentElement, otro);
      }, true);
      nodo.crossOrigin = 'anonymous';
      nodo.src = real;
      info.origen++;
    }
    return original.apply(this, arguments);
  };
  Node.prototype.appendChild = envolver(Node.prototype.appendChild);
  Node.prototype.insertBefore = envolver(Node.prototype.insertBefore);
})();
