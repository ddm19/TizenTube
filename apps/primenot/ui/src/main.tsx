import { createRoot } from 'react-dom/client';
import { App } from './App';
import { startPlayer } from './lib/player';
import { loadDetail } from './lib/api';
import { daemonMode, goPlayer, saveStack } from './lib/nav';

declare global {
  interface Window {
    __primenot?: boolean;
  }
}

function blockPlayReady() {
  const original = navigator.requestMediaKeySystemAccess?.bind(navigator);
  if (!original) return;
  navigator.requestMediaKeySystemAccess = (keySystem: string, config: MediaKeySystemConfiguration[]) =>
    /playready/i.test(keySystem) ? Promise.reject(new DOMException('no', 'NotSupportedError')) : original(keySystem, config);
}

function mountUi() {
  daemonMode('ui');
  const style = document.createElement('style');
  style.textContent = 'html,body{background:#00050d!important;overflow:hidden!important} body>*:not(#primenot){visibility:hidden!important}';
  document.head.appendChild(style);
  const host = document.createElement('div');
  host.id = 'primenot';
  document.body.appendChild(host);
  createRoot(host).render(<App />);
}

async function resume(compact: string) {
  const link = `/detail/${compact}`;
  try {
    const d = await loadDetail(link);
    if (d.playUrl) {
      saveStack([{ name: 'home', path: '/' }, { name: 'detail', link }]);
      goPlayer(d.playUrl, true);
      return;
    }
  } catch {
    /* sigue a la interfaz */
  }
  saveStack([{ name: 'home', path: '/' }, { name: 'detail', link }]);
  mountUi();
}

function splash() {
  const s = document.createElement('style');
  s.textContent = 'html,body{background:#00050d!important} body>*{visibility:hidden!important} #pn-splash{visibility:visible!important;position:fixed;inset:0;z-index:2147483647;background:#00050d;display:grid;place-items:center;font:800 96px Arial,sans-serif;color:#fff;letter-spacing:-2px} #pn-splash b{color:#1a98ff}';
  document.head.appendChild(s);
  const d = document.createElement('div');
  d.id = 'pn-splash';
  d.innerHTML = 'primen<b>&rsquo;</b>t';
  document.body.appendChild(d);
}

if (!window.__primenot && location.hostname === 'www.primevideo.com') {
  window.__primenot = true;
  blockPlayReady();
  const isPlayer = /[?&]autoplay=1/.test(location.search);
  const pn = new URLSearchParams(location.search).get('pn') || '';
  const start = () => (isPlayer ? startPlayer() : pn.startsWith('reanudar:') ? (splash(), resume(pn.slice(9))) : mountUi());
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
  else start();
}
