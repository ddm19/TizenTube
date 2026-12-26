(() => {
  window.ue_ibe = 1;
  const r = navigator.requestMediaKeySystemAccess && navigator.requestMediaKeySystemAccess.bind(navigator);
  if (r) navigator.requestMediaKeySystemAccess = (k, c) => /playready/i.test(k) ? Promise.reject(new DOMException('no', 'NotSupportedError')) : r(k, c);

  const info = (window.__pnsdk = { origen: 0, duplicados: 0, error: 0 });
  if (/[?&]autoplay=1/.test(location.search)) {
    let motor = null;
    try { motor = localStorage.getItem('pn_sdk'); } catch (e) {}
    const precargar = () => {
      const l = document.createElement('link');
      Object.assign(l, { rel: 'preload', as: 'script', crossOrigin: 'anonymous', href: motor });
      document.documentElement.appendChild(l);
    };
    if (motor && document.documentElement) precargar();
    else if (motor) new MutationObserver((m, o) => { if (document.documentElement) { o.disconnect(); precargar(); } }).observe(document, { childList: true });
  }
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
  let primero = null;
  let listo = null;
  const envolver = (original) => function (nodo) {
    if (nodo && nodo.tagName === 'SCRIPT' && nodo.src && blobs.has(nodo.src) && fuentes.length) {
      const talla = blobs.get(nodo.src);
      const real = fuentes[0];
      if (primero && primero.talla === talla) {
        info.duplicados++;
        primero.hecho.then(() => setTimeout(() => nodo.dispatchEvent(new Event('load')), 0));
        return nodo;
      }
      const blob = nodo.src;
      try { localStorage.setItem('pn_sdk', new URL(real, location.href).href); } catch (e) {}
      primero = { talla, hecho: new Promise((res) => (listo = res)) };
      const limite = Error.stackTraceLimit;
      Error.stackTraceLimit = 1;
      primero.hecho.then(() => (Error.stackTraceLimit = limite));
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
