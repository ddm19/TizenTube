(async () => {
  const v = [...document.querySelectorAll('video')].find((x) => x.videoWidth);
  if (v) { v.currentTime = 0; await new Promise((r) => setTimeout(r, 4000)); v.pause(); }
  const u = location.href.includes('autoplay') ? location.href : location.pathname + '?autoplay=1&t=0';
  const t = await (await fetch(u, { credentials: 'include' })).text();
  const l = t.split('\n');
  const r = { talla: t.length, lineas: l.length, pos: v && Math.round(v.currentTime) };
  r.trozos = [331, 369, 392, 393, 394].map((n) => [n, (l[n] || '').length, (l[n] || '').slice(0, 700)]);
  const d = new DOMParser().parseFromString(t, 'text/html');
  r.scripts = [...d.scripts].map((s) => [s.type || '', s.src ? s.src.slice(-60) : 'inline', s.textContent.length, s.src ? '' : s.textContent.trim().slice(0, 110)]).filter((s) => s[1] !== 'inline' || s[2] > 400);
  setTimeout(() => { const e = new KeyboardEvent('keydown', { bubbles: true }); Object.defineProperty(e, 'keyCode', { value: 10009 }); window.dispatchEvent(e); }, 1500);
  return JSON.stringify(r);
})()
